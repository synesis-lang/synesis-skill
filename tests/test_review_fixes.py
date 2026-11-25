# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Regression tests for the three gaps found in the 2026-11-20 review."""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "skills" / "synesis" / "scripts"))

from sklib import anchor, runs  # noqa: E402
from sklib.common import project_state, sha256_file, write_json  # noqa: E402
from sklib.handoff import PendingRequest  # noqa: E402

PROVA = ROOT / "proof" / "prova"


def _project(tmp_path):
    dst = tmp_path / "p"
    shutil.copytree(PROVA, dst, ignore=shutil.ignore_patterns("runs", "dashboard", "saida"))
    return dst / "prova.synp"


def _complete_run(synp, run_id="001-document-ent01", target="ent01", text="Texto original."):
    run = synp.parent / "runs" / run_id
    (run / "output").mkdir(parents=True)
    (run / "inputs").mkdir()
    out = run / "output" / f"{target}.syn"
    out.write_text("SOURCE @ent01\n    descricao: x\nEND SOURCE\n", encoding="utf-8")
    (run / "inputs" / f"{target}.text.txt").write_text(text, encoding="utf-8")
    manifest = {"id": run_id, "mode": "document", "target": target, "backend": "api",
                "status": "complete", "project_state_before": project_state(synp)["state"],
                "inputs": {target: {"kind": "document_text", "path": f"inputs/{target}.text.txt"}},
                "outputs": {f"output/{target}.syn": sha256_file(out)}}
    write_json(run / "manifest.json", manifest)
    return run


# 1. handoff: the free-text correction request (fix) must be built, not crash
def test_handoff_fix_request_is_written(tmp_path):
    pytest.importorskip("synesis_coder")
    from sklib.handoff import make_handoff_client

    cls, queue = make_handoff_client(tmp_path, "m")
    client = cls()
    with pytest.raises(PendingRequest):
        client.fix("ITEM @a\nEND ITEM", "E001 missing field", system="SYS")
    assert len(queue.pending) == 1
    rid = next(iter(queue.pending))
    (tmp_path / "responses" / f"{rid}.txt").write_text("corrected", encoding="utf-8")
    assert cls().fix("ITEM @a\nEND ITEM", "E001 missing field", system="SYS") == "corrected"


# 2. accept re-checks the project state and the recorded output hashes
def test_accept_refuses_when_project_changed(tmp_path):
    synp = _project(tmp_path)
    _complete_run(synp)
    published = synp.parent / "anotacoes" / "ent01.syn"
    before = sha256_file(published)
    tpl = synp.parent / "template.synt"
    tpl.write_text(tpl.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        runs.accept(synp, "001-document-ent01")
    assert sha256_file(published) == before  # nothing was published
    assert runs.list_runs(synp)[0]["status"] == "stale"


def test_accept_refuses_tampered_output(tmp_path):
    synp = _project(tmp_path)
    run = _complete_run(synp)
    (run / "output" / "ent01.syn").write_text("tampered", encoding="utf-8")
    with pytest.raises(SystemExit):
        runs.accept(synp, "001-document-ent01")


def test_accept_publishes_when_unchanged(tmp_path):
    synp = _project(tmp_path)
    _complete_run(synp)
    m = runs.accept(synp, "001-document-ent01")
    assert m["status"] == "accepted"
    assert (synp.parent / "anotacoes" / "ent01.syn").exists()


# 3. anchoring uses the source of the run that produced the current file
def test_anchor_uses_latest_run_for_the_file(tmp_path):
    synp = _project(tmp_path)
    _complete_run(synp, "001-document-ent01", text="Texto antigo da entrevista.")
    runs.accept(synp, "001-document-ent01")
    _complete_run(synp, "002-document-ent01", text="Texto novo da entrevista.")
    runs.accept(synp, "002-document-ent01")
    analytic = {"template": {"field_specs": {"trecho": {"type": "QUOTATION", "scope": "ITEM"}}},
                "corpus": [{"id": "ent01_item0001", "source_ref": "@ent01",
                            "data": {"trecho": "Texto novo da entrevista."},
                            "traceability": {"file": "anotacoes/ent01.syn", "line": 4}}]}
    r = anchor.check(synp.parent, analytic, "st")
    assert r["results"][0]["status"] == "found"
    assert "002-document-ent01" in r["results"][0]["origin"]


def test_bib_abstract_extraction():
    entry = "@article{a,\n  title = {T},\n  abstract = {Um {aninhado} resumo.},\n}\n"
    assert anchor._bib_abstract(entry) == "Um {aninhado} resumo."
