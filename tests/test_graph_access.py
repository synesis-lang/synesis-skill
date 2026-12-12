"""Graph access (MCP) in OpenCode from a project's .mcpb: secrets never reach a file."""
import json
import sys
import uuid
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "skills" / "synesis" / "scripts"))

from sklib import graph  # noqa: E402

SECRET = "s3cret-value-never-in-files"


class MemoryStore(graph.Store):
    def __init__(self):
        self.d = {}

    def set(self, key, secret):
        self.d[key] = secret

    def get(self, key):
        return self.d.get(key)

    def delete(self, key):
        self.d.pop(key, None)


def _mcpb(tmp_path: Path) -> Path:
    """Shaped like the face85 bundle: a node bridge, a user, a secret password and an address."""
    manifest = {
        "manifest_version": "0.3", "name": "face85-arcadedb", "display_name": "FACE85",
        "server": {"type": "node", "entry_point": "server/index.js", "mcp_config": {
            "command": "node", "args": ["${__dirname}/server/index.js"],
            "env": {"FACE85_USUARIO": "${user_config.usuario}", "FACE85_SENHA": "${user_config.senha}",
                    "FACE85_URL": "${user_config.endereco}"}}},
        "user_config": {
            "usuario": {"type": "string", "title": "User", "default": "face85", "required": True},
            "senha": {"type": "string", "title": "Password", "sensitive": True, "required": True},
            "endereco": {"type": "string", "title": "Address", "default": "https://example.org/mcp"}},
    }
    p = tmp_path / "face85.mcpb"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("manifest.json", json.dumps(manifest))
        z.writestr("server/index.js", "// bridge\n")
    return p


def _answers(title, fields):
    assert "FACE85" in title
    vals = {f["key"]: f["default"] for f in fields}
    vals["senha"] = SECRET
    return vals


def test_add_writes_settings_without_the_secret(tmp_path):
    cfg, store = tmp_path / "cfg", MemoryStore()
    cfg.mkdir()
    (cfg / "opencode.json").write_text(json.dumps({"share": "disabled"}), encoding="utf-8")
    r = graph.add(_mcpb(tmp_path), cfg, store=store, ask=_answers)
    assert r["name"] == "face85-arcadedb" and r["secrets"] == "1"

    text = (cfg / "opencode.json").read_text(encoding="utf-8")
    assert SECRET not in text
    assert not any(SECRET in f.read_text(encoding="utf-8", errors="ignore")
                   for f in cfg.rglob("*") if f.is_file())
    data = json.loads(text)
    assert data["share"] == "disabled"  # what was there stays
    entry = data["mcp"]["face85-arcadedb"]
    assert entry["type"] == "local" and entry["enabled"] is True
    assert entry["command"][0] == "node"
    assert entry["command"][1] == (cfg / "mcp" / "face85-arcadedb" / "server" / "index.js").as_posix()
    assert entry["environment"]["FACE85_USUARIO"] == "face85"
    assert entry["environment"]["FACE85_URL"] == "https://example.org/mcp"
    var = "SYNESIS_MCP_FACE85_ARCADEDB_SENHA"
    assert entry["environment"]["FACE85_SENHA"] == "{env:" + var + "}"
    assert store.d == {var: SECRET}
    assert graph.secrets_env(cfg, store) == {var: SECRET}
    assert graph.listing(cfg, store) == [{"name": "face85-arcadedb", "secrets": "1", "state": "ready"}]


def test_cancel_or_missing_required_field_changes_nothing(tmp_path):
    cfg = tmp_path / "cfg"
    with pytest.raises(SystemExit, match="cancelled"):
        graph.add(_mcpb(tmp_path), cfg, store=MemoryStore(), ask=lambda t, f: None)
    with pytest.raises(SystemExit, match="required"):
        graph.add(_mcpb(tmp_path), cfg, store=MemoryStore(), ask=lambda t, f: {"usuario": "x", "senha": ""})
    assert not (cfg / "opencode.json").exists()


def test_remove_deletes_entry_files_and_secrets(tmp_path):
    cfg, store = tmp_path / "cfg", MemoryStore()
    graph.add(_mcpb(tmp_path), cfg, store=store, ask=_answers)
    assert graph.remove("face85-arcadedb", cfg, store)
    assert store.d == {}
    assert "mcp" not in json.loads((cfg / "opencode.json").read_text(encoding="utf-8"))
    assert not (cfg / "mcp" / "face85-arcadedb").exists()
    assert not graph.remove("face85-arcadedb", cfg, store)


def test_listing_flags_a_missing_secret(tmp_path):
    cfg, store = tmp_path / "cfg", MemoryStore()
    graph.add(_mcpb(tmp_path), cfg, store=store, ask=_answers)
    store.d.clear()
    assert graph.listing(cfg, store)[0]["state"] == "secret missing"


def test_settings_with_comments_are_refused_not_rewritten(tmp_path):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "opencode.json").write_text('{ // mine\n "share": "disabled" }', encoding="utf-8")
    with pytest.raises(SystemExit, match="not plain JSON"):
        graph.add(_mcpb(tmp_path), cfg, store=MemoryStore(), ask=_answers)
    assert "// mine" in (cfg / "opencode.json").read_text(encoding="utf-8")


@pytest.mark.skipif(sys.platform != "win32", reason="Windows Credential Manager")
def test_windows_credential_store_round_trip():
    key = "SYNESIS_MCP_TEST_" + uuid.uuid4().hex[:8].upper()
    store = graph.Store()
    try:
        try:
            store.set(key, "ação-ü-" + SECRET)
        except OSError as exc:  # no credential store in this session (e.g. error 1312, restricted logon)
            pytest.skip(f"Windows Credential Manager unavailable here: {exc}")
        assert store.get(key) == "ação-ü-" + SECRET
    finally:
        store.delete(key)
    assert store.get(key) is None


# ---------------------------------------------------------------- the desktop shortcut (sk.py desktop)
def _launch(tmp_path, monkeypatch, *, secrets, running):
    cfg, store = tmp_path / "cfg", MemoryStore()
    if secrets:
        graph.add(_mcpb(tmp_path), cfg, store=store, ask=_answers)
    exe = tmp_path / "OpenCode.exe"
    exe.write_text("")
    monkeypatch.setattr(graph, "desktop_exe", lambda: exe)
    monkeypatch.setattr(graph, "tell", lambda m: calls.append(("tell", m)))
    calls = []
    try:
        graph.launch_desktop(cfg, store, running=lambda: running,
                             stop=lambda cli: calls.append(("stop", cli)),
                             start=lambda argv, env: calls.append(("start", env)))
    except SystemExit as e:
        calls.append(("exit", e.code))
    return calls


def test_shortcut_restarts_the_background_server_so_secrets_reach_it(tmp_path, monkeypatch):
    calls = _launch(tmp_path, monkeypatch, secrets=True, running=False)
    assert [c[0] for c in calls] == ["stop", "start"]
    env = calls[1][1]
    assert env["SYNESIS_MCP_FACE85_ARCADEDB_SENHA"] == SECRET


def test_shortcut_asks_to_close_an_open_desktop_instead_of_reusing_it(tmp_path, monkeypatch):
    calls = _launch(tmp_path, monkeypatch, secrets=True, running=True)
    assert calls[0][0] == "tell" and "close every OpenCode window" in calls[0][1]
    assert calls[1] == ("exit", 1)
    assert not any(c[0] in ("stop", "start") for c in calls)
