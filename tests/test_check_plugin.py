# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""tools/check_plugin.py: it passes for the real plugin and fails for each rule it claims to enforce."""

import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_plugin", ROOT / "tools" / "check_plugin.py")
check_plugin = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_plugin)


@pytest.fixture()
def plugin(tmp_path, monkeypatch):
    dst = tmp_path / "plugin"
    shutil.copytree(ROOT / "plugin", dst, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(check_plugin, "PLUGIN", dst)
    return dst


def test_real_plugin_passes():
    result = check_plugin.check()
    assert result["block"] == [] and result["held"] == [], result


def test_missing_license_blocks(plugin):
    (plugin / "LICENSE").unlink()
    manifest = plugin / ".claude-plugin" / "plugin.json"
    manifest.write_text(manifest.read_text(encoding="utf-8").replace('"license": "Apache-2.0"', '"x": 1'), encoding="utf-8")
    assert any("License missing" in b for b in check_plugin.check()["block"])


def test_short_readme_blocks(plugin):
    (plugin / "README.md").write_text("# Too short\n", encoding="utf-8")
    assert any("README too short" in b for b in check_plugin.check()["block"])


def test_binary_and_large_files_are_held(plugin):
    (plugin / "extra.zip").write_bytes(b"PK\x03\x04")
    (plugin / "big.md").write_text("x" * (300 * 1024), encoding="utf-8")
    held = " ".join(check_plugin.check()["held"])
    assert "extra.zip" in held and "big.md" in held


def test_oversize_file_blocks(plugin):
    (plugin / "movie.mov").write_bytes(b"0" * (5 * 1024 * 1024 + 1))
    assert any("movie.mov" in b for b in check_plugin.check()["block"])


def test_secret_blocks(plugin):
    (plugin / "notes.md").write_text("key: sk-" + "a" * 30, encoding="utf-8")
    assert any("possible secret" in b for b in check_plugin.check()["block"])


def test_system_file_blocks(plugin):
    (plugin / ".DS_Store").write_bytes(b"x")
    assert any("system file" in b for b in check_plugin.check()["block"])


def test_case_collision_blocks(plugin):
    (plugin / "Notes.md").write_text("a", encoding="utf-8")
    (plugin / "notes.md").write_text("b", encoding="utf-8")
    if len([p for p in plugin.iterdir() if p.name.lower() == "notes.md"]) < 2:
        pytest.skip("case-insensitive file system: two names that differ only by case cannot exist")
    assert any("differ only by case" in b for b in check_plugin.check()["block"])


def test_readme_must_match_installer_pins(plugin):
    readme = plugin / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8").replace("synesis-help==0.4.1", "synesis-help==0.3.0"), encoding="utf-8")
    assert any("README says synesis-help==0.3.0" in b for b in check_plugin.check()["block"])


def test_undisclosed_installer_behaviour_blocks(plugin):
    readme = plugin / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8").replace("astral.sh", "the uv site"), encoding="utf-8")
    assert any("astral.sh" in b for b in check_plugin.check()["block"])


def test_hooks_or_mcp_in_manifest_warn(plugin):
    manifest = plugin / ".claude-plugin" / "plugin.json"
    manifest.write_text(manifest.read_text(encoding="utf-8").replace('"license"', '"hooks": "x", "license"'), encoding="utf-8")
    assert any("hooks" in w for w in check_plugin.check()["warn"])
