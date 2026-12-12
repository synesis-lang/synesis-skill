"""`sk.py topics`: list the ontology topics and merge two that the researcher decided to unite."""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "skills" / "synesis" / "scripts"))

from sklib import topics  # noqa: E402

PROVA = ROOT / "proof" / "prova"


def _proof(tmp_path):
    dest = tmp_path / "prova"
    shutil.copytree(PROVA, dest, ignore=shutil.ignore_patterns("dashboard", "view", "saida"))
    return dest / "prova.synp"


def test_listing_groups_concepts_by_topic(tmp_path):
    fields, data = topics.listing(_proof(tmp_path))
    assert fields == ["grupo"]
    assert data["grupo"]["organizacao_coletiva"] == ["divisao_de_tarefas", "reuniao_mensal"]
    assert data["grupo"]["organizacao"] == ["dependencia_de_poucas_liderancas"]


def test_merge_rewrites_only_that_topic_and_records_it(tmp_path):
    synp = _proof(tmp_path)
    syno = next((synp.parent / "ontologia").glob("*.syno"))
    before = syno.read_bytes()
    changed = topics.merge(synp, "organizacao", "organizacao_coletiva", note="same theme")
    assert list(changed.values()) == [1]
    after = syno.read_bytes()
    assert after.count(b"grupo: organizacao_coletiva") == before.count(b"grupo: organizacao_coletiva") + 1
    assert b"grupo: organizacao\n" not in after and b"grupo: organizacao\r\n" not in after
    _, data = topics.listing(synp)
    assert data["grupo"]["organizacao_coletiva"] == ["dependencia_de_poucas_liderancas", "divisao_de_tarefas",
                                                     "reuniao_mensal"]
    last = json.loads((synp.parent / "runs" / "decisions.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert last["type"] == "manual_edit" and "organizacao -> organizacao_coletiva" in last["note"]


def test_merge_keeps_crlf_line_endings(tmp_path):
    synp = _proof(tmp_path)
    syno = next((synp.parent / "ontologia").glob("*.syno"))
    syno.write_bytes(syno.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    topics.merge(synp, "vinculo_social", "vinculos_no_grupo")
    raw = syno.read_bytes()
    assert b"grupo: vinculos_no_grupo\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")


def test_unknown_topic_or_bad_name_changes_nothing(tmp_path):
    synp = _proof(tmp_path)
    syno = next((synp.parent / "ontologia").glob("*.syno"))
    before = syno.read_bytes()
    with pytest.raises(SystemExit, match="no concept has the topic"):
        topics.merge(synp, "nao_existe", "obstaculos")
    with pytest.raises(SystemExit, match="single line"):
        topics.merge(synp, "organizacao", " espaco ")
    assert syno.read_bytes() == before
