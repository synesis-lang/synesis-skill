# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Anchoring must report every quotation, in three states, and never skip silently."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin" / "skills" / "synesis" / "scripts"))

from sklib import anchor  # noqa: E402

TEMPLATE = {"field_specs": {
    "trecho": {"type": "QUOTATION", "scope": "ITEM"},
    "trecho_2": {"type": "QUOTATION", "scope": "ITEM"},
    "nota": {"type": "MEMO", "scope": "ITEM"},
}}


def _analytic(items, bib=None):
    return {"template": TEMPLATE, "bibliography": bib or {}, "corpus": items}


def _item(ref, **data):
    return {"id": f"{ref}_item0001", "source_ref": f"@{ref}", "data": data,
            "traceability": {"file": "a.syn", "line": 1}}


def test_second_quotation_is_checked(tmp_path):
    (tmp_path / "fontes").mkdir()
    (tmp_path / "fontes" / "s1.txt").write_text("A água chegou. O grupo cresceu.", encoding="utf-8")
    a = _analytic([_item("s1", trecho="A água chegou.", trecho_2="Frase que não existe.")])
    r = anchor.check(tmp_path, a, "st")
    statuses = sorted((x["field"], x["status"]) for x in r["results"])
    assert statuses == [("trecho", "found"), ("trecho_2", "not_found")]
    assert r["verified"] is False


def test_source_without_text_is_unverifiable_not_ok(tmp_path):
    a = _analytic([_item("sem_texto", trecho="Qualquer coisa.")])
    r = anchor.check(tmp_path, a, "st")
    assert r["summary"] == {"found": 0, "not_found": 0, "unverifiable": 1}
    assert r["verified"] is False


def test_bib_abstract_is_a_source(tmp_path):
    a = _analytic([_item("art", trecho="O terreno é cedido.")],
                  bib={"art": {"abstract": "Estudo fictício. O terreno é cedido. Fim."}})
    r = anchor.check(tmp_path, a, "st")
    assert r["results"][0]["status"] == "found"
    assert r["results"][0]["origin"] == "bib:art:abstract"


def test_normalization_is_declared_and_literal_mode_is_strict(tmp_path):
    (tmp_path / "fontes").mkdir()
    (tmp_path / "fontes" / "s1.txt").write_text("Ela disse “vamos” — e foi.", encoding="utf-8")
    a = _analytic([_item("s1", trecho='Ela disse "vamos" - e foi.')])
    normalized = anchor.check(tmp_path, a, "st")
    literal = anchor.check(tmp_path, a, "st", literal=True)
    assert normalized["results"][0]["status"] == "found"
    assert normalized["normalization"]
    assert literal["results"][0]["status"] == "not_found"
    assert literal["normalization"] == []


def test_no_quotations_is_not_verified(tmp_path):
    r = anchor.check(tmp_path, _analytic([]), "st")
    assert r["verified"] is False
