# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""The installable zip: plugin root, checks enforced, nothing that must not ship."""

import importlib.util
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_dist", ROOT / "tools" / "build_dist.py")
build_dist = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_dist)


def test_package_contents_and_determinism():
    first = build_dist.build()
    data = first.read_bytes()
    second = build_dist.build()
    assert second.read_bytes() == data  # same sources, same bytes
    names = zipfile.ZipFile(second).namelist()
    assert ".claude-plugin/plugin.json" in names
    assert "skills/synesis/SKILL.md" in names
    assert "skills/synesis/examples/prova/template.synt" in names
    assert "docs/RESEARCHER_GUIDE.md" in names
    forbidden = ("proof/", "tests/", "tools/", "__pycache__", "/runs/", "/dashboard/", "marketplace.json")
    assert not [n for n in names if any(f in n for f in forbidden)]


def test_checks_pass_for_current_sources():
    assert build_dist.check(build_dist.collect()) == []
