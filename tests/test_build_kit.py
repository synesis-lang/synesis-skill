"""The kit, the Windows installer and version.json built for each release."""
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PS1 = ROOT / "opencode" / "install" / "install-windows.ps1"
TEMPLATE = ROOT / "opencode" / "opencode.jsonc"


def _build():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_kit.py")], check=True, cwd=ROOT,
                   capture_output=True)
    return ROOT / "dist"


def test_installer_marker_matches_the_template_line():
    # The installer replaces this exact line with the chosen model; a change in one breaks both.
    ps1 = PS1.read_text(encoding="utf-8")
    m = re.search(r'\$marker = "(  // SYNESIS-MODEL:[^"`]*)`n"', ps1)
    assert m, "installer marker not found"
    assert m.group(1) in TEMPLATE.read_text(encoding="utf-8").splitlines()


def test_installer_is_ascii():
    assert PS1.read_text(encoding="utf-8").isascii()


def test_kit_zip_has_the_skill_the_kit_and_the_version():
    dist = _build()
    names = set(zipfile.ZipFile(dist / "synesis-kit-opencode.zip").namelist())
    for need in ("skills/synesis/SKILL.md", "skills/synesis/scripts/install.ps1",
                 "opencode/agents/synesis.md", "opencode/commands/synesis.md",
                 "opencode/opencode.jsonc", "version.json"):
        assert need in names, need
    assert not any("__pycache__" in n for n in names)
    info = json.loads((dist / "version.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "plugin/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
    assert info["version"] == manifest["version"]
    assert set(info) == {"version", "synesis", "synesis_coder", "synesis_help"}


def test_cmd_wraps_the_whole_installer():
    dist = _build()
    raw = (dist / "instalar-synesis-windows.cmd").read_bytes()
    assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")  # batch files need CRLF
    text = raw.decode("ascii")
    head, _, body = text.partition("#POWERSHELL\r\n")
    assert "IndexOf('#' + 'POWERSHELL')" in head  # the marker is not found inside the head itself
    assert body.replace("\r\n", "\n") == PS1.read_text(encoding="utf-8").replace("\r\n", "\n")
