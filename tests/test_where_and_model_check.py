"""Where the texts go (`sk.py where`), the project .env over inherited variables, and the model check."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "skills" / "synesis" / "scripts"))

from sklib import model_check, runs, where  # noqa: E402

FAKE_KEY = "sk-fake-key-never-printed-0123456789"


def _project(tmp_path: Path) -> Path:
    synp = tmp_path / "p.synp"
    synp.write_text("PROJECT p\nEND PROJECT\n", encoding="utf-8")
    (tmp_path / ".env").write_text(
        "SYNESIS_CODER_BACKEND=openai\nSYNESIS_CODER_API_URL=http://192.168.0.10:8080\n"
        "SYNESIS_CODER_MODEL=local-model\n", encoding="utf-8")
    return synp


def test_place_of_an_address():
    assert where.place("http://localhost:11434") == "this computer"
    assert where.place("http://127.0.0.1:8080/v1") == "this computer"
    assert where.place("http://192.168.0.10:8080") == "local network"
    assert where.place("http://10.1.2.3") == "local network"
    assert where.place("https://openrouter.ai/api/v1") == "internet"
    assert where.place("") == "unknown"


def test_where_shows_both_destinations_and_never_a_key(tmp_path, monkeypatch):
    synp = _project(tmp_path)
    monkeypatch.delenv("CLAUDECODE", raising=False)
    monkeypatch.setenv("OPENCODE_CONFIG_DIR", str(tmp_path / "oc"))
    (tmp_path / "oc").mkdir()
    (tmp_path / "oc" / "opencode.jsonc").write_text(
        '{\n  // comment\n  "provider": {"lab": {"options": {"baseURL": "http://192.168.0.10:8080/v1"}}},\n'
        '  "model": "lab/local-model"\n}\n', encoding="utf-8")
    monkeypatch.setenv("SYNESIS_CODER_BACKEND", "anthropic")      # inherited, replaced by the .env
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    text = where.report(synp)
    assert FAKE_KEY not in text and "ANTHROPIC_API_KEY set" in text
    assert "lab/local-model" in text and "local network (192.168.0.10)" in text
    assert "an inherited value was replaced" in text
    coder = where.coder(synp)
    assert coder["settings"]["SYNESIS_CODER_BACKEND"][0] == "openai"
    assert coder["place"] == "local network"


def test_project_env_wins_over_inherited_variables(tmp_path, monkeypatch, capsys):
    synp = _project(tmp_path)
    monkeypatch.setenv("SYNESIS_CODER_BACKEND", "anthropic")
    monkeypatch.setenv("SYNESIS_CODER_API_KEY", FAKE_KEY)   # not in the .env: stays
    try:
        assert runs._load_env(synp, None) == ".env (project)"
        assert os.environ["SYNESIS_CODER_BACKEND"] == "openai"
        assert os.environ["SYNESIS_CODER_API_KEY"] == FAKE_KEY
        err = capsys.readouterr().err
        assert "SYNESIS_CODER_BACKEND" in err and "anthropic" not in err and "openai" not in err
    finally:
        for k in ("SYNESIS_CODER_API_URL", "SYNESIS_CODER_MODEL"):
            os.environ.pop(k, None)


class _FakeServer(BaseHTTPRequestHandler):
    tool_calls = True
    tool_path = "notas_ficticias.txt"
    extraction = {"trecho": "Sem água encanada", "codigos": ["sem_agua"]}

    def log_message(self, *args):
        pass

    def _send(self, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send({"data": [{"id": "local-model"}]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "tools" in req:
            msg = {"content": "", "tool_calls": [{"type": "function", "function": {
                "name": "read_file", "arguments": json.dumps({"path": self.tool_path})}}]} \
                if self.tool_calls else {"content": "I would read it."}
        elif "response_format" in req:
            msg = {"content": json.dumps(self.extraction)}
        else:
            msg = {"content": "ready"}
        self._send({"choices": [{"message": msg}]})


@pytest.fixture
def fake_server():
    srv = HTTPServer(("127.0.0.1", 0), _FakeServer)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_model_check_passes_on_a_capable_server(fake_server):
    results = model_check.run(fake_server + "/v1", "local-model", timeout=10)
    assert [n for n, _, _ in results] == ["models", "chat", "tools", "json"]
    assert model_check.summary(results)["ok"]


def test_model_check_catches_a_server_without_tool_calls(fake_server, monkeypatch):
    monkeypatch.setattr(_FakeServer, "tool_calls", False)
    s = model_check.summary(model_check.run(fake_server, None, timeout=10))
    assert not s["ok"] and s["failed"] == ["tools"]


def test_model_check_stops_when_the_model_is_not_listed(fake_server):
    results = model_check.run(fake_server, "another-model", timeout=10)
    assert len(results) == 1 and not results[0][1]


def test_model_check_rejects_json_that_breaks_its_schema(fake_server, monkeypatch):
    monkeypatch.setattr(_FakeServer, "extraction", {"trecho": "x", "codigos": [123]})
    s = model_check.summary(model_check.run(fake_server, None, timeout=10))
    assert s["failed"] == ["json"]


def test_model_check_wants_the_exact_tool_argument(fake_server, monkeypatch):
    monkeypatch.setattr(_FakeServer, "tool_path", "/etc/notas_ficticias.txt.bak")
    s = model_check.summary(model_check.run(fake_server, None, timeout=10))
    assert s["failed"] == ["tools"]


def test_follows_small_schemas():
    schema = {"type": "object", "additionalProperties": False, "required": ["a"],
              "properties": {"a": {"type": "array", "items": {"type": "string"}}}}
    assert model_check.follows({"a": ["x"]}, schema)
    assert not model_check.follows({"a": ["x"], "b": 1}, schema)
    assert not model_check.follows({}, schema)
    assert not model_check.follows({"a": "x"}, schema)


# -- where: the backend decides the coder's destination; addresses never carry credentials --------

def _env_project(tmp_path: Path, env: str) -> Path:
    synp = tmp_path / "p.synp"
    synp.write_text("PROJECT p\nEND PROJECT\n", encoding="utf-8")
    (tmp_path / ".env").write_text(env, encoding="utf-8")
    return synp


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    for k in list(os.environ):
        if k.startswith(("SYNESIS_CODER_", "ANTHROPIC_", "OPENCODE_")) or k == "CLAUDECODE":
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("OPENCODE_CONFIG_DIR", str(tmp_path / "oc"))
    (tmp_path / "oc").mkdir()
    return monkeypatch


def test_anthropic_backend_ignores_a_local_api_url(tmp_path, clean_env):
    synp = _env_project(tmp_path, "SYNESIS_CODER_BACKEND=anthropic\nSYNESIS_CODER_API_URL=http://localhost:8080\n")
    c = where.coder(synp)
    assert c["place"] == "internet" and c["ignored"] == ["SYNESIS_CODER_API_URL"]
    text = where.report(synp)
    assert "api.anthropic.com" in text and "does not use it" in text


def test_no_backend_means_anthropic_and_unknown_backend_too(tmp_path, clean_env):
    synp = _env_project(tmp_path, "SYNESIS_CODER_API_URL=http://127.0.0.1:8080\n")
    assert where.coder(synp)["place"] == "internet"
    synp = _env_project(tmp_path, "SYNESIS_CODER_BACKEND=ollama\nSYNESIS_CODER_API_URL=http://127.0.0.1:8080\n")
    assert where.coder(synp)["place"] == "internet"


def test_openai_backend_without_url_is_local_ollama(tmp_path, clean_env):
    synp = _env_project(tmp_path, "SYNESIS_CODER_BACKEND=openai\n")
    assert where.coder(synp)["place"] == "this computer"


def test_a_password_in_the_address_is_never_printed(tmp_path, clean_env):
    synp = _env_project(tmp_path, "SYNESIS_CODER_BACKEND=openai\n"
                                  "SYNESIS_CODER_API_URL=http://usuario:senha-ficticia@192.168.0.10:8080/v1?token=abc#x\n")
    text = where.report(synp)
    assert "senha-ficticia" not in text and "usuario" not in text and "token" not in text
    assert "http://192.168.0.10:8080" in text
    assert where.safe_url("http://u:p@[::1]:9/x") == "http://[::1]:9"


def test_env_file_is_the_one_used(tmp_path, clean_env):
    synp = _env_project(tmp_path, "SYNESIS_CODER_BACKEND=anthropic\n")
    other = tmp_path / "lab.env"
    other.write_text("SYNESIS_CODER_BACKEND=openai\nSYNESIS_CODER_API_URL=http://10.0.0.5:8080\n", encoding="utf-8")
    c = where.coder(synp, other)
    assert c["place"] == "local network"
    assert "--env-file" in c["settings"]["SYNESIS_CODER_BACKEND"][1]


def test_other_routes_are_named_not_shown(tmp_path, clean_env):
    synp = _env_project(tmp_path, "SYNESIS_CODER_BACKEND=openai\nSYNESIS_CODER_CRITIQUE_MODEL=cloud-model\n")
    text = where.report(synp)
    assert "SYNESIS_CODER_CRITIQUE_MODEL" in text and "cloud-model" not in text


def test_opencode_native_providers_shape_and_project_settings(tmp_path, clean_env):
    synp = _env_project(tmp_path, "SYNESIS_CODER_BACKEND=openai\n")
    (tmp_path / "oc" / "opencode.json").write_text(json.dumps({
        "providers": {"mine": {"settings": {"baseURL": "http://localhost:8080/v1"}}},
        "model": "mine/m"}), encoding="utf-8")
    assert where.agent(tmp_path)[2].startswith("this computer")
    # project settings win over the global ones
    (tmp_path / "opencode.jsonc").write_text('{ "model": "anthropic/claude", } // project\n', encoding="utf-8")
    who, model, where_, files = where.agent(tmp_path)
    assert model == "anthropic/claude" and where_.startswith("internet") and len(files) == 2


def test_opencode_unknown_provider_is_not_confirmed(tmp_path, clean_env):
    (tmp_path / "oc" / "opencode.jsonc").write_text('{"model": "somewhere/m"}', encoding="utf-8")
    assert where.agent(None)[2].startswith("not confirmed")
    (tmp_path / "oc" / "opencode.jsonc").write_text('{}', encoding="utf-8")
    assert where.agent(None)[2] == "not confirmed"
