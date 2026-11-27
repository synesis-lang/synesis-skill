# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Anchoring must report every quotation, in three states, and never skip silently."""

import json
import sys
from pathlib import Path

import pytest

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


def test_bib_abstract_is_matched_ignoring_case_of_the_key(tmp_path):
    # the compiler exports bibliography keys in lower case; source_ref keeps the annotation's spelling
    a = _analytic([_item("Silva2024", trecho="O terreno é cedido.")],
                  bib={"silva2024": {"abstract": "Estudo fictício. O terreno é cedido. Fim."}})
    r = anchor.check(tmp_path, a, "st")
    assert r["results"][0]["status"] == "found"
    assert r["results"][0]["source_ref"] == "Silva2024"
    assert r["verified"] is True


@pytest.mark.parametrize("file_stem, ref", [("Silva2024", "silva2024"), ("silva2024", "Silva2024")])
def test_source_file_is_matched_ignoring_case_and_precedes_the_abstract(tmp_path, file_stem, ref):
    (tmp_path / "fontes").mkdir()
    (tmp_path / "fontes" / f"{file_stem}.txt").write_text("O terreno é cedido.", encoding="utf-8")
    a = _analytic([_item(ref, trecho="O terreno é cedido.")],
                  bib={"silva2024": {"abstract": "Outro texto."}})
    r = anchor.check(tmp_path, a, "st")
    assert r["results"][0]["status"] == "found"
    assert r["results"][0]["origin"] == f"fontes/{file_stem}.txt"


def test_run_record_is_matched_ignoring_case_of_the_key(tmp_path):
    run = tmp_path / "runs" / "r1"
    run.mkdir(parents=True)
    (run / "source.txt").write_text("O terreno é cedido.", encoding="utf-8")
    (run / "manifest.json").write_text(json.dumps({
        "status": "accepted",
        "inputs": {"silva2024": {"kind": "document_text", "path": "source.txt"}},
        "accepted_files": {"a.syn": "hash"},
    }), encoding="utf-8")
    # the run record wins over a newer text in fontes/, whatever the case of the key
    (tmp_path / "fontes").mkdir()
    (tmp_path / "fontes" / "Silva2024.txt").write_text("Texto alterado.", encoding="utf-8")
    r = anchor.check(tmp_path, _analytic([_item("Silva2024", trecho="O terreno é cedido.")]), "st")
    assert r["results"][0]["status"] == "found"
    assert r["results"][0]["origin"] == "runs/r1/source.txt"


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
