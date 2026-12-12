"""The OpenCode files fit the skill into OpenCode without carrying the method or any secret."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "opencode"
SKILL = ROOT / "plugin" / "skills" / "synesis" / "SKILL.md"


def _frontmatter(path: Path) -> dict:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    assert m, f"{path.name} has no frontmatter"
    head, body = m.groups()
    data, section = {}, None
    for line in head.splitlines():
        if not line.strip():
            continue
        if line.startswith("  ") and section:
            k, v = line.strip().split(":", 1)
            data[section][k.strip()] = v.strip()
        else:
            k, v = line.split(":", 1)
            if v.strip():
                data[k.strip()] = v.strip()
            else:
                section = k.strip()
                data[section] = {}
    data["_body"] = body
    return data


def test_skill_name_is_the_one_the_kit_loads():
    head = SKILL.read_text(encoding="utf-8").split("---")[1]
    assert re.search(r"^name:\s*synesis\s*$", head, re.M)


def test_agent_asks_before_commands_edits_and_web():
    fm = _frontmatter(KIT / "agents" / "synesis.md")
    assert fm["mode"] == "primary"
    assert fm["permission"] == {"bash": "ask", "edit": "ask", "webfetch": "ask"}
    body = fm["_body"]
    assert "`synesis` skill" in body
    # The agent only points to the skill: the tone and the rules live in SKILL.md.
    assert len(body) < 600


def test_command_runs_in_the_synesis_agent():
    fm = _frontmatter(KIT / "commands" / "synesis.md")
    assert fm["agent"] == "synesis"
    assert "$ARGUMENTS" in fm["_body"]
    assert "section 0" in fm["_body"].lower()


def test_config_template_parses_and_holds_no_server_or_secret():
    text = (KIT / "opencode.jsonc").read_text(encoding="utf-8")
    data = json.loads(re.sub(r"^\s*//.*$", "", text, flags=re.M))
    assert data["default_agent"] == "synesis"
    assert text.count("// SYNESIS-MODEL:") == 1, "the installer needs exactly one marker"
    assert "mcp" not in data and "provider" not in data
    assert not re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", text), "no fixed address"
    assert not re.search(r"(?i)authorization|password|api[_-]?key\s*[:=]", text)


def test_installer_completes_only_its_own_settings_without_a_model():
    """A model set by hand next to the marker (or in opencode.json) keeps the file as it is."""
    ps1 = (KIT / "install" / "install-windows.ps1").read_text(encoding="utf-8")
    assert "function Test-HasModel" in ps1
    assert re.search(r"if \(\$ownIncomplete -and \(\(Test-HasModel \$configFile\)", ps1)
    # the template's commented example must not count as a model
    template = (KIT / "opencode.jsonc").read_text(encoding="utf-8")
    assert not re.search(r'(?m)^\s*"(model|provider)"\s*:', template)
