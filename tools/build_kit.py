"""Build the OpenCode kit and the Windows installer into dist/.

    python tools/build_kit.py

Writes, with fixed names (the site links to releases/latest/download/<name>):
- dist/synesis-kit-opencode.zip: skills/synesis/ (the skill), opencode/ (agent, command,
  settings template) and version.json;
- dist/instalar-synesis-windows.cmd: opencode/install/install-windows.ps1 inside a .cmd, so a
  double-click runs it;
- dist/version.json: the assistant's version and the tool versions the installers pin
  (`sk.py doctor` reads it from the latest release to tell the researcher about updates);
- dist/synesis-plugin.zip: a copy of synesis-plugin-<version>.zip, when tools/build_dist.py ran first.
"""
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugin" / "skills" / "synesis"
KIT = ROOT / "opencode"
DIST = ROOT / "dist"
KIT_FILES = ["agents/synesis.md", "commands/synesis.md", "opencode.jsonc", "README.md"]

CMD_HEAD = """@echo off
rem Synesis assistant for OpenCode - installer and updater for Windows.
rem Double-click to install or update. The PowerShell code below is the whole installer.
setlocal
set "SYNESIS_INSTALLER=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s = Get-Content -LiteralPath $env:SYNESIS_INSTALLER -Raw; $code = $s.Substring($s.IndexOf('#' + 'POWERSHELL')); & ([scriptblock]::Create($code)) %*"
echo.
pause
exit /b
"""


def version_info() -> dict:
    manifest = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    ps1 = (SKILL / "scripts" / "install.ps1").read_text(encoding="utf-8")

    def pin(name: str) -> str:
        m = re.search(rf'\${name}\s*=\s*"([^"]+)"', ps1)
        if not m:
            raise SystemExit(f"install.ps1 does not pin ${name}")
        return m.group(1)

    return {"version": manifest["version"], "synesis": pin("SynesisVersion"),
            "synesis_coder": pin("CoderVersion"), "synesis_help": pin("HelpVersion")}


def build_zip(info: dict) -> Path:
    out = DIST / "synesis-kit-opencode.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(SKILL.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                z.write(f, "skills/synesis/" + f.relative_to(SKILL).as_posix())
        for rel in KIT_FILES:
            z.write(KIT / rel, "opencode/" + rel)
        z.writestr("version.json", json.dumps(info, indent=2) + "\n")
    return out


def build_cmd() -> Path:
    ps1 = (KIT / "install" / "install-windows.ps1").read_text(encoding="utf-8")
    if not ps1.isascii():
        raise SystemExit("install-windows.ps1 must be ASCII: cmd and Windows PowerShell read it as ANSI")
    out = DIST / "instalar-synesis-windows.cmd"
    text = CMD_HEAD + "#POWERSHELL\n" + ps1
    out.write_bytes(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("ascii"))
    return out


def copy_plugin(info: dict) -> list:
    """synesis-plugin.zip: fixed-name copy of the versioned plugin zip, if build_dist made it."""
    src = DIST / f"synesis-plugin-{info['version']}.zip"
    if not src.exists():
        return []
    out = DIST / "synesis-plugin.zip"
    out.write_bytes(src.read_bytes())
    return [out]


def main() -> None:
    DIST.mkdir(exist_ok=True)
    info = version_info()
    (DIST / "version.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    for p in [build_zip(info), build_cmd(), DIST / "version.json", *copy_plugin(info)]:
        print(f"{p.relative_to(ROOT)}  {p.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
