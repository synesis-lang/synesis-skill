# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""The friendly HTML view of the Synesis files (sklib/view.py)."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugin" / "skills" / "synesis" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from sklib import view  # noqa: E402

PROVA = ROOT / "proof" / "prova"


def _project(tmp_path, syn="", extra=None):
    (tmp_path / "anotacoes").mkdir()
    (tmp_path / "t.synt").write_text(
        "ITEM FIELDS\n    REQUIRED trecho, codigos\n    OPTIONAL cadeia\nEND ITEM FIELDS\n"
        "FIELD trecho TYPE QUOTATION\n    SCOPE ITEM\nEND FIELD\n"
        "FIELD codigos TYPE CODE\n    SCOPE ITEM\nEND FIELD\n"
        "FIELD cadeia TYPE CHAIN\n    SCOPE ITEM\nEND FIELD\n", encoding="utf-8")
    (tmp_path / "anotacoes" / "a.syn").write_text(syn, encoding="utf-8")
    synp = tmp_path / "p.synp"
    synp.write_text('PROJECT p\nTEMPLATE "t.synt"\nEND PROJECT\n', encoding="utf-8")
    for name, body in (extra or {}).items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return synp


ITEM = ('SOURCE @a1\n    descricao: Entrevista\nEND SOURCE\n\n'
        'ITEM @a1\n    trecho: "o rio subiu"\n    codigos: enchente, alerta\n'
        '    cadeia: chuva -> CAUSA -> enchente\nEND ITEM\n')


def test_parser_builds_blocks_and_fields():
    nodes = view.parse(ITEM)
    assert [n.kw for n in nodes] == ["SOURCE", "ITEM"]
    item = nodes[1]
    assert item.text == "@a1" and item.closed and item.end == "END ITEM"
    assert [(c.kw, c.text) for c in item.children][:2] == [("trecho", '"o rio subiu"'), ("codigos", "enchente, alerta")]


def test_continuation_lines_belong_to_the_field():
    nodes = view.parse("ITEM @a\n    nota: primeira parte\n        segunda parte\n    outro: x\nEND ITEM\n")
    nota, outro = nodes[0].children
    assert nota.extra == ["segunda parte"] and outro.kw == "outro"


def test_malformed_files_never_crash():
    for text in ("ITEM @a\n    trecho: sem fim\n", "END ITEM\nlixo\n", "FIELD x TYPE\n  ???\n", "", "# só comentário\n",
                 "GUIDELINES\nnunca fecha\n"):
        view.parse(text)


def test_template_blocks_nest_and_mark_correct_wrong():
    nodes = view.parse("FIELD a TYPE TEXT\n    SCOPE ITEM\n    DESCRIPTION algo\n    GUIDELINES\n"
                       "        Correto: bom\n        Errado: ruim\n    END GUIDELINES\nEND FIELD\n")
    field = nodes[0]
    assert [c.kind for c in field.children] == ["prop", "prop", "block"]
    assert field.children[2].kw == "GUIDELINES" and len(field.children[2].children) == 2


def test_render_has_cards_pills_chain_and_quote(tmp_path):
    out = view.build_view(_project(tmp_path, ITEM), lang="en")
    page = out.read_text(encoding="utf-8")
    assert out == tmp_path / "view" / "index.html"
    assert 'class="card k-item"' in page and 'class="card k-source"' in page
    assert '<span class="pill">enchente</span>' in page          # CODE as pills
    assert '<span class="rel">CAUSA</span>' in page and "→" in page   # CHAIN
    assert '<q class="quote">' in page                            # QUOTATION
    assert "END ITEM" in page                                     # block lines stay visible
    assert "1 source · 1 item" in page                            # singular forms


def test_values_are_escaped(tmp_path):
    syn = 'ITEM @a1\n    trecho: <script>alert(1)</script> & "x"\n    codigos: a\nEND ITEM\n'
    page = view.build_view(_project(tmp_path, syn), lang="en").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page


def test_page_is_offline_and_deterministic(tmp_path):
    synp = _project(tmp_path, ITEM)
    first = view.build_view(synp, lang="en").read_bytes()
    assert view.build_view(synp, lang="en").read_bytes() == first
    assert not re.findall(r"""(?:src|href)=["']https?://""", first.decode("utf-8"))
    assert b"@import" not in first and b"fetch(" not in first


def test_language_switch(tmp_path):
    synp = _project(tmp_path, ITEM)
    assert "Visão do projeto" in view.build_view(synp, lang="pt").read_text(encoding="utf-8")
    assert "Project view" in view.build_view(synp, lang="en").read_text(encoding="utf-8")


def test_pending_run_output_is_listed_but_accepted_is_not(tmp_path):
    synp = _project(tmp_path, ITEM)
    for rid, status in (("001-document-a", "complete"), ("002-document-b", "accepted")):
        out = tmp_path / "runs" / rid / "output"
        out.mkdir(parents=True)
        (out / f"{rid[-1]}.syn").write_text(f"ITEM @{rid[-1]}\n    codigos: novo_{rid[-1]}\nEND ITEM\n", encoding="utf-8")
        (tmp_path / "runs" / rid / "manifest.json").write_text(json.dumps({"id": rid, "status": status}), encoding="utf-8")
    page = view.build_view(synp, lang="en").read_text(encoding="utf-8")
    assert "Awaiting your acceptance" in page and "novo_a" in page and "novo_b" not in page


def test_bib_and_toml_are_shown(tmp_path):
    synp = _project(tmp_path, ITEM, {
        "r.bib": "@article{silva2020,\n  title = {Rios},\n  year = {2020}\n}\n",
        "records/x.toml": '[texto]\nreferencia = "A 1.2"\n'})
    page = view.build_view(synp, lang="en").read_text(encoding="utf-8")
    assert "silva2020" in page and "Rios" in page and "A 1.2" in page


def test_real_proof_project_renders_every_file(tmp_path):
    entries, pending = view.collect(PROVA / "prova.synp")
    groups = {e.group for e in entries}
    assert {"project", "template", "ontology", "annotations", "references"} <= groups
    page = view.render("prova", entries, pending, "en")
    assert page.count('class="card k-item"') >= 10 and 'class="card k-ontology"' in page


def test_cli_view_and_auto_refresh(tmp_path):
    synp = _project(tmp_path, ITEM)
    env = {"PYTHONHASHSEED": "0", "PYTHONIOENCODING": "utf-8", "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")}
    run = subprocess.run([sys.executable, str(SCRIPTS / "sk.py"), "view", str(synp), "--lang", "en"],
                         capture_output=True, text=True, encoding="utf-8", env=env)
    assert run.returncode == 0 and "view:" in run.stdout
    assert (tmp_path / "view" / "index.html").exists()
    # the view folder is generated output: it must not change the project state
    from sklib.common import project_state
    before = project_state(synp)["state"]
    view.build_view(synp, lang="en")
    assert project_state(synp)["state"] == before
