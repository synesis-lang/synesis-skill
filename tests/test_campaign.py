# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Orchestrator profile (0.5.0): parts, exposure, blind comparison, stopping rule, template."""

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "skills" / "synesis" / "scripts"))

from sklib import campaign as cp  # noqa: E402
from sklib import locale as loc  # noqa: E402
from sklib.common import read_jsonl  # noqa: E402

PROVA = ROOT / "proof" / "prova"


@pytest.fixture
def synp(tmp_path):
    dst = tmp_path / "p"
    shutil.copytree(PROVA, dst, ignore=shutil.ignore_patterns("runs", "dashboard", "saida", "view", "review"))
    return dst / "prova.synp"


# --- parts and exposure ------------------------------------------------------------------

def test_split_is_disjoint_and_reproducible(synp):
    a = cp.split(synp, tune=2, test=1, seed=7)
    assert len(a["tune"]) == 2 and len(a["test"]) == 1
    assert not set(a["tune"]) & set(a["test"])
    b = cp.split(synp, tune=2, test=1, seed=7)
    assert (a["tune"], a["test"]) == (b["tune"], b["test"])


def test_split_refuses_more_than_available(synp):
    with pytest.raises(SystemExit):
        cp.split(synp, tune=3, test=1)


def test_test_part_is_used_once_and_never_redrawn(synp):
    rec = cp.split(synp, tune=1, test=1, seed=3)
    cp.use_test(synp, rec["id"])
    with pytest.raises(SystemExit):
        cp.use_test(synp, rec["id"])
    exposed = {e["source"] for e in read_jsonl(cp.campaign_dir(synp) / "exposure.jsonl")}
    assert exposed == set(rec["test"])
    for seed in range(5):
        again = cp.split(synp, tune=1, test=1, seed=seed)
        assert not set(again["test"]) & exposed and not set(again["tune"]) & exposed


# --- inputs and versions ------------------------------------------------------------------

def test_bib_and_baseline(synp, tmp_path):
    out = cp.write_bib(synp, ["art01", "nope"], tmp_path / "t.bib")
    assert out["written"] == 1 and out["missing"] == ["nope"]
    assert "art01" in (tmp_path / "t.bib").read_text(encoding="utf-8")
    base = cp.baseline(synp, ["art01", "ent01"], tmp_path / "A")
    assert base["written"] == 2
    text = (tmp_path / "A" / "art01.syn").read_text(encoding="utf-8")
    assert text.startswith("SOURCE @art01") and "ITEM @art01" in text


# --- blind comparison ------------------------------------------------------------------------

def _versions(synp, tmp_path):
    cp.baseline(synp, ["art01", "ent01"], tmp_path / "A")
    shutil.copytree(tmp_path / "A", tmp_path / "B")
    f = tmp_path / "B" / "art01.syn"
    f.write_text(f.read_text(encoding="utf-8") + "\nITEM @art01\n    trecho: novo trecho\nEND ITEM\n",
                 encoding="utf-8")
    return tmp_path / "A", tmp_path / "B"


def test_compare_page_is_blind_and_key_is_separate(synp, tmp_path):
    a, b = _versions(synp, tmp_path)
    res = cp.compare(synp, a, b, label="r1")
    page = Path(res["page"]).read_text(encoding="utf-8")
    assert res["sources"] == 2
    assert str(a) not in page and str(b) not in page          # nada revela as versões
    assert "Version 1" in page and "novo trecho" in page
    key = json.loads((cp.campaign_dir(synp) / "compare" / f"{res['id']}.key.json").read_text(encoding="utf-8"))
    assert set(key["sources"]) == {"art01", "ent01"}


def _export(cid, key_sources, prefer_b=True, sources=None):
    judgements = {}
    for s, m in key_sources.items():
        if sources and s not in sources:
            continue
        want = "B" if prefer_b else "A"
        judgements[s] = {"choice": next(c for c, v in m.items() if v == want), "note": ""}
    return "# x\n\n```json\n" + json.dumps({"id": cid, "rater": "r", "judgements": judgements}) + "\n```\n"


def test_import_reveals_versions_and_counts(synp, tmp_path):
    a, b = _versions(synp, tmp_path)
    res = cp.compare(synp, a, b, label="r1")
    key = json.loads((cp.campaign_dir(synp) / "compare" / f"{res['id']}.key.json").read_text(encoding="utf-8"))
    exp = tmp_path / "exp.md"
    exp.write_text(_export(res["id"], key["sources"], prefer_b=True), encoding="utf-8")
    out = cp.import_judgements(synp, exp)
    assert out["counts"] == {"A": 0, "B": 2, "tie": 0, "unsure": 0}
    assert out["b_share"] == 1.0 and out["b_share_interval"][1] == 1.0


def test_status_stops_after_two_rounds_without_preference(synp, tmp_path):
    a, b = _versions(synp, tmp_path)
    for label, prefer_b in (("r1", True), ("r2", False), ("r3", False)):
        res = cp.compare(synp, a, b, label=label)
        key = json.loads((cp.campaign_dir(synp) / "compare" / f"{res['id']}.key.json").read_text(encoding="utf-8"))
        exp = tmp_path / f"{label}.md"
        exp.write_text(_export(res["id"], key["sources"], prefer_b=prefer_b), encoding="utf-8")
        cp.import_judgements(synp, exp)
        st = cp.status(synp)
        if label == "r2":
            assert st["stop"] is False
    assert st["stop"] is True and "last two rounds" in st["reason"]


# --- template proposals ------------------------------------------------------------------------

def test_template_proposal_checks_and_applies_only_with_approval(synp, tmp_path):
    current = synp.parent / "template.synt"
    original = current.read_text(encoding="utf-8")
    proposed = tmp_path / "proposed.synt"
    marker = "GUIDELINES\n"
    assert marker in original
    proposed.write_text(original.replace(marker, marker + "        Correto: exemplo novo.\n", 1), encoding="utf-8")

    rec = cp.template_proposal(synp, proposed)
    assert rec["compiles"] and not rec["applied"] and "Correto: exemplo novo." in rec["diff"]
    assert current.read_text(encoding="utf-8") == original      # nada muda sem aprovação

    rec = cp.template_proposal(synp, proposed, approve=True, note="exemplo")
    assert rec["applied"] and "Correto: exemplo novo." in current.read_text(encoding="utf-8")
    assert Path(rec["kept"]).read_text(encoding="utf-8") == original
    decisions = read_jsonl(synp.parent / "runs" / "decisions.jsonl")
    assert decisions[-1]["type"] == "template" and decisions[-1]["before"] == rec["before"]
    assert not list(synp.parent.glob(".*.proposed.*"))              # sondas removidas


def test_broken_template_is_never_applied(synp, tmp_path):
    current = synp.parent / "template.synt"
    original = current.read_text(encoding="utf-8")
    bad = tmp_path / "bad.synt"
    bad.write_text(original + "\nFIELD sem_fim TYPE TEXT\n", encoding="utf-8")
    assert cp.template_proposal(synp, bad)["compiles"] is False
    with pytest.raises(SystemExit):
        cp.template_proposal(synp, bad, approve=True)
    assert current.read_text(encoding="utf-8") == original


# --- profile hint and coder API ---------------------------------------------------------------

def test_profile_hint(monkeypatch):
    for k in list(__import__("os").environ):
        if k.startswith("VSCODE_"):
            monkeypatch.delenv(k, raising=False)
    monkeypatch.delenv("TERM_PROGRAM", raising=False)
    assert loc.host_hint() == {"host_hint": "desktop-or-cli", "suggested_profile": "didactic"}
    monkeypatch.setenv("VSCODE_PID", "1")
    assert loc.host_hint()["suggested_profile"] == "orchestrator"


def test_coder_api_shim():
    pytest.importorskip("synesis_coder")
    from sklib.coder_api import coder

    c = coder()
    assert callable(c.process_abstract) and callable(c.build_fix_messages)
    msgs = c.build_fix_messages("OUT", "ERR", "SYS")
    assert "OUT" in msgs[-1]["content"]
