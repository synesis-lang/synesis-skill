# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Language detection, coder output language and the synesis-help bridge (2026-11-21)."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugin" / "skills" / "synesis" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from sklib import locale as loc  # noqa: E402
from sklib import runs  # noqa: E402

PROVA = ROOT / "proof" / "prova"


@pytest.mark.parametrize("raw,tag", [
    ("pt_BR.UTF-8", "pt-BR"),
    ("pt-br", "pt-BR"),
    ("Portuguese_Brazil.1252", "pt-BR"),
    ("en_US.UTF-8", "en-US"),
    ("C", None),
    ("", None),
])
def test_normalize(raw, tag):
    assert loc.normalize(raw) == tag


def test_override_and_suggested_language(monkeypatch, tmp_path):
    monkeypatch.setenv("SYNESIS_SKILL_LANG", "pt_BR")
    r = loc.report(None)
    assert r["system_locale"] == "pt-BR"
    assert r["suggested_coder_language"] == "Brazilian Portuguese"
    assert r["synesis_language"] == "en"


def test_project_language_reads_only_that_line(tmp_path):
    synp = tmp_path / "p.synp"
    synp.write_text("PROJECT p\nEND PROJECT\n", encoding="utf-8")
    (tmp_path / ".env").write_text(
        "ANTHROPIC_API_KEY=secret-value\nSYNESIS_CODER_LANGUAGE=Brazilian Portuguese\n",
        encoding="utf-8")
    r = loc.report(synp)
    assert r["project_coder_language"] == "Brazilian Portuguese"
    assert "secret-value" not in json.dumps(r)


def test_language_is_recorded_and_reaches_the_prompt(tmp_path):
    pytest.importorskip("synesis_coder")
    dst = tmp_path / "p"
    shutil.copytree(PROVA, dst, ignore=shutil.ignore_patterns("runs", "dashboard", "saida"))
    synp = dst / "prova.synp"
    saved = os.environ.pop("SYNESIS_CODER_LANGUAGE", None)
    try:
        m = runs.code(synp, "handoff", "document", "ent01",
                      input_path=dst / "fontes" / "ent01.txt", model="test-model",
                      language="Brazilian Portuguese")
    finally:
        os.environ.pop("SYNESIS_CODER_LANGUAGE", None)
        if saved is not None:
            os.environ["SYNESIS_CODER_LANGUAGE"] = saved
    assert m["output_language"] == "Brazilian Portuguese"
    requests = list((dst / "runs" / m["id"] / "requests").glob("*.md"))
    assert requests, m
    assert any("Brazilian Portuguese" in r.read_text(encoding="utf-8") for r in requests)


def test_sk_help_returns_the_json_contract():
    if shutil.which("synesis-help") is None:
        pytest.skip("synesis-help not installed")
    out = subprocess.run([sys.executable, str(SCRIPTS / "sk.py"), "help", "--lookup", "TYPE_CHAIN"],
                         capture_output=True, text=True, encoding="utf-8")
    data = json.loads(out.stdout)
    if "help_version" not in data:
        pytest.skip("synesis-help older than 0.4.0")
    assert data["id"] == "TYPE_CHAIN" and data["locale"] == "en"


def test_every_guide_entry_the_skill_cites_exists():
    """The guide is the only language reference: a dead ID leaves the agent guessing."""
    index = pytest.importorskip("synesis_help.index")
    import synesis_help

    entries = Path(synesis_help.__file__).parent / "entries"
    known = {p.stem for p in entries.rglob("*.md")} | {"INDEX_AZ"}
    assert len(known) > 200 and index
    skill = ROOT / "plugin" / "skills" / "synesis"
    cited = {}
    for doc in [skill / "SKILL.md", *(skill / "references").glob("*.md")]:
        for m in re.finditer(r"\b(?:AGENT|REF|GUIDE|TYPE|MOD|BLOCK|CASE|SYNESIS_[EWI]\d+)(?:_[A-Z_]+)?\b",
                             doc.read_text(encoding="utf-8")):
            if "_" in m.group():
                cited.setdefault(m.group(), doc.name)
    assert "AGENT_START" in cited
    assert {k: v for k, v in cited.items() if k not in known and not k.endswith("_")} == {}


def test_the_skill_carries_no_copy_of_the_language():
    assert not (ROOT / "plugin" / "skills" / "synesis" / "references" / "language.md").exists()
