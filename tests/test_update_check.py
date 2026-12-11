"""`sk.py doctor` tells the researcher when a newer version exists, and stays quiet offline."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugin" / "skills" / "synesis" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sklib  # noqa: E402
from sklib import update  # noqa: E402


def test_skill_version_equals_the_plugin_manifest():
    manifest = json.loads((ROOT / "plugin/.claude-plugin/plugin.json").read_text(encoding="utf-8"))
    assert sklib.__version__ == manifest["version"]


def test_newer_older_and_equal_versions():
    assert update.status("0.5.0", {"version": "0.6.0"})["state"] == "update_available"
    assert update.status("0.5.0", {"version": "0.10.0"})["state"] == "update_available"  # not text order
    assert update.status("0.6.0", {"version": "0.5.0"})["state"] == "current"
    assert update.status("0.5.0", {"version": "0.5.0"}) == {"installed": "0.5.0", "latest": "0.5.0", "state": "current"}


def test_unknown_when_offline_or_turned_off(monkeypatch):
    # A closed local port: fails at once, without a network.
    assert update.latest("http://127.0.0.1:9/version.json", timeout=1) is None
    assert update.status("0.5.0", None, check=False)["state"] == "unknown"
    monkeypatch.setenv("SYNESIS_SKILL_NO_UPDATE_CHECK", "1")
    assert update.latest() is None


def test_doctor_runs_with_the_check_turned_off():
    env = {**__import__("os").environ, "SYNESIS_SKILL_NO_UPDATE_CHECK": "1"}
    out = subprocess.run([sys.executable, str(SCRIPTS / "sk.py"), "doctor"], capture_output=True,
                         text=True, env=env, check=True).stdout
    assert f"skill           {sklib.__version__}" in out
    assert "latest          unknown" in out
