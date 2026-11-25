# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Source intake (sklib/intake.py, `sk.py intake`) and the "Your sources" tab."""

import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugin" / "skills" / "synesis" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tests"))

from sklib import intake, intake_text, runs, view, view_text  # noqa: E402
from sklib.common import INBOX_MARKER, project_state, read_json  # noqa: E402
from sklib.project import compile_project  # noqa: E402

LONG = "A horta começou pequena e cresceu com a ajuda dos vizinhos do bairro. " * 6
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _docx(path: Path, xml: str) -> None:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


def _project(tmp_path: Path, bib: bool = True) -> Path:
    (tmp_path / "t.synt").write_text(
        "SOURCE FIELDS\n    REQUIRED descricao\nEND SOURCE FIELDS\n"
        "FIELD descricao TYPE TEXT\n    SCOPE SOURCE\n    DESCRIPTION Contexto da fonte\n    GUIDELINES\n        Descreva.\n    END GUIDELINES\nEND FIELD\n"
        "ITEM FIELDS\n    REQUIRED trecho\nEND ITEM FIELDS\n"
        "FIELD trecho TYPE QUOTATION\n    SCOPE ITEM\n    DESCRIPTION Trecho da fonte\n    GUIDELINES\n        Copie.\n    END GUIDELINES\nEND FIELD\n",
        encoding="utf-8")
    (tmp_path / "anotacoes").mkdir()
    synp = tmp_path / "p.synp"
    synp.write_text('PROJECT p\nTEMPLATE "t.synt"\nINCLUDE BIBLIOGRAPHY "refs.bib"\nINCLUDE ANNOTATIONS "anotacoes"\n'
                    "END PROJECT\n", encoding="utf-8")
    if bib:
        (tmp_path / "refs.bib").write_text("@misc{old1,\n  title = {Antiga}\n}", encoding="utf-8")   # no final newline
    return synp


def _cli(*args, lang=None):
    env = {**os.environ, "PYTHONHASHSEED": "0", "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, str(SCRIPTS / "sk.py"), "intake", *map(str, args)],
                          capture_output=True, text=True, encoding="utf-8", env=env)


# --------------------------------------------------------------------------- inventory


def test_first_run_creates_inbox_and_page_without_a_project(tmp_path):
    r = _cli(tmp_path / "estudo", "--lang", "pt")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "estudo" / "entrada" / INBOX_MARKER).exists()
    page = (tmp_path / "estudo" / "view" / "index.html").read_text(encoding="utf-8")
    assert 'data-start="sources"' in page and "Coloque as suas fontes" in page and "<code>entrada/</code>" in page
    assert "A pasta <code>entrada/</code> está vazia" in page
    assert not re.findall(r"""src=["']https?://""", page)
    assert _cli(tmp_path / "estudo", "--lang", "pt").returncode == 0           # running again is harmless


def test_every_kind_of_file_is_recognized(tmp_path):
    box = intake.make_inbox(tmp_path, "inbox")
    put = {"a.txt": LONG, "b.md": "# T\n" + LONG, "short.txt": "Oi.", "empty.txt": "  \n", "x.ris": "TY", "t.csv": "a,b",
           "o.rtf": "x", "m.mp3": "x", "i.png": "x", "z.zip": "x", "p.pdf": "%PDF", "u.xyz": "?",
           "r.toml": '[story]\nid = "n1"\n', "bad.toml": "= =", "bad.bib": "nada",
           "full.bib": "@article{a1,\n title={T {x} y},\n abstract={Um {resumo}.}\n}\n",
           "part.bib": "@article{a1, abstract={R}}\n@article{a2, title={T}}", "none.bib": "@misc{z9, title={T}}"}
    for name, text in put.items():
        (box / name).write_text(text, encoding="utf-8")
    (box / "latin.txt").write_bytes(("São João. " + LONG).encode("cp1252"))
    (box / "copy.txt").write_text(LONG, encoding="utf-8")
    _docx(box / "w.docx", f'<w:document {W}><w:body><w:p><w:r><w:t>Primeiro</w:t></w:r></w:p><w:p><w:del><w:r><w:delText>apagado'
                          f'</w:delText></w:r></w:del><w:r><w:t>segundo</w:t></w:r></w:p></w:body></w:document>')
    (box / "broken.docx").write_bytes(b"not a zip")
    (box / ".hidden").write_text("x", encoding="utf-8")
    (box / "~$w.docx").write_text("lock", encoding="utf-8")
    got = {f["name"]: f["kind"] for f in intake.scan(tmp_path)["files"]}
    assert got == {"a.txt": "text_ok", "b.md": "text_ok", "short.txt": "text_short", "empty.txt": "empty", "x.ris": "ref_export",
                   "t.csv": "table", "o.rtf": "office", "m.mp3": "media", "i.png": "image", "z.zip": "archive", "p.pdf": "pdf",
                   "u.xyz": "unknown", "r.toml": "toml_ok", "bad.toml": "toml_bad", "bad.bib": "bib_bad", "full.bib": "bib_ok",
                   "part.bib": "bib_partial", "none.bib": "bib_none", "latin.txt": "text_enc", "copy.txt": "duplicate",
                   "w.docx": "docx_ok", "broken.docx": "docx_bad"}
    assert set(got.values()) <= set(intake.KINDS)
    assert intake.docx_text((box / "w.docx").read_bytes()) == "Primeiro\n\nsegundo"


def test_docx_with_entities_is_refused(tmp_path):
    _docx(tmp_path / "e.docx", f'<!DOCTYPE d [<!ENTITY a "aaaa">]><w:document {W}><w:body><w:p><w:r><w:t>&a;</w:t></w:r></w:p></w:body></w:document>')
    assert intake.docx_text((tmp_path / "e.docx").read_bytes()) is None


def test_terminal_shows_counts_only_unless_asked(tmp_path):
    box = intake.make_inbox(tmp_path, "inbox")
    (box / "entrevista_maria_souza.txt").write_text(LONG, encoding="utf-8")
    quiet = _cli(tmp_path, "--lang", "pt")
    assert "maria" not in quiet.stdout.lower() and "text_ok      1" in quiet.stdout
    assert "entrevista_maria_souza.txt" in _cli(tmp_path, "--lang", "pt", "--names").stdout


def test_inbox_is_not_project_state_and_a_used_folder_is_not_taken(tmp_path):
    synp = _project(tmp_path)
    before = project_state(synp)["state"]
    box = intake.make_inbox(tmp_path, "entrada")
    (box / "r.toml").write_text('a = 1\n', encoding="utf-8")
    (box / "raw.bib").write_text("@misc{k, title={t}}", encoding="utf-8")
    assert project_state(synp)["state"] == before
    other = tmp_path / "x"
    (other / "inbox").mkdir(parents=True)
    (other / "inbox" / "mine.txt").write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit):
        intake.make_inbox(other, "inbox")


# --------------------------------------------------------------------------- preparing


def test_apply_prepares_and_never_touches_originals_or_existing_files(tmp_path):
    synp = _project(tmp_path)
    (tmp_path / "fontes").mkdir()
    (tmp_path / "fontes" / "entrevista_joao.txt").write_text("já existia", encoding="utf-8")
    box = intake.make_inbox(tmp_path, "entrada")
    (box / "Entrevista João.txt").write_bytes(b"\xef\xbb\xbf" + LONG.replace(". ", ".\r\n").encode("utf-8"))
    (box / "latin.txt").write_bytes(("São " + LONG).encode("cp1252"))
    (box / "refs.bib").write_text('@string{rb = "Revista"}\n@article{novo1,\n title={N},\n journal=rb,\n abstract={A}\n}\n'
                                  "@misc{old1,\n  title = {Outro conteúdo}\n}\n", encoding="utf-8")
    (box / "p.pdf").write_bytes(b"%PDF")
    originals = {p.name: p.read_bytes() for p in box.iterdir() if p.name != INBOX_MARKER}
    r = intake.apply(synp)
    assert sorted(r["texts"]) == ["entrevista_joao_2", "latin"] and r["references"] == ["novo1"]
    assert r["conflicts"] == ["old1"] and r["left"] == 1                       # the PDF stays; the clash is reported
    assert (tmp_path / "fontes" / "entrevista_joao.txt").read_text(encoding="utf-8") == "já existia"
    made = (tmp_path / "fontes" / "entrevista_joao_2.txt").read_bytes()
    assert not made.startswith(b"\xef\xbb\xbf") and b"\r" not in made
    assert (tmp_path / "fontes" / "latin.txt").read_text(encoding="utf-8").startswith("São ")
    bib = (tmp_path / "refs.bib").read_text(encoding="utf-8")
    assert bib.startswith("@misc{old1,\n  title = {Antiga}\n}\n") and "Outro conteúdo" not in bib
    assert {k for _, k, _ in intake.bib_blocks(bib) if k} == {"old1", "novo1", "entrevista_joao_2", "latin"}
    assert {p.name: p.read_bytes() for p in box.iterdir() if p.name != INBOX_MARKER} == originals
    again = intake.apply(synp)                                                # idempotent
    assert not again["texts"] and not again["references"] and again["skipped"] == 3
    assert (tmp_path / "refs.bib").read_text(encoding="utf-8") == bib
    errors = [d for d in compile_project(synp)["validation"]["diagnostics"] if d["severity"] == "error"]
    assert not [d for d in errors if "bib" in (d["file"] or "")], errors


def test_neutral_keys_leave_no_name_in_what_is_shared(tmp_path):
    synp = _project(tmp_path)
    box = intake.make_inbox(tmp_path, "entrada")
    for n in ("Maria Souza.txt", "Pedro Lima.txt"):
        (box / n).write_text(n[0] + LONG, encoding="utf-8")
    r = intake.apply(synp, keys="neutral", prefix="ent")
    assert r["texts"] == ["ent01", "ent02"]
    shared = (tmp_path / "refs.bib").read_text(encoding="utf-8") + (tmp_path / "runs" / "decisions.jsonl").read_text(encoding="utf-8")
    assert not re.search("maria|souza|pedro|lima", shared, re.I)
    page = view.build_view(synp, lang="pt").read_text(encoding="utf-8")
    assert not re.search("maria|souza|pedro|lima", page, re.I) and ">ent01<" in page
    entry = json.loads((tmp_path / "runs" / "decisions.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert entry["type"] == "source_intake" and len(entry["originals"]) == 2 and set(entry["outputs"]) == {"fontes/ent01.txt", "fontes/ent02.txt"}


def test_only_the_approved_files_are_prepared(tmp_path):
    synp = _project(tmp_path, bib=False)                                       # the .bib is created when missing
    box = intake.make_inbox(tmp_path, "entrada")
    (box / "a.txt").write_text("a " + LONG, encoding="utf-8")
    (box / "b.txt").write_text("b " + LONG, encoding="utf-8")
    assert intake.apply(synp, only=["a.txt"])["texts"] == ["a"]
    assert [p.name for p in (tmp_path / "fontes").iterdir()] == ["a.txt"] and (tmp_path / "refs.bib").exists()
    with pytest.raises(SystemExit):
        intake.apply(synp, only=["nao_existe.txt"])


def test_bibliography_outside_the_project_is_refused(tmp_path):
    inner = tmp_path / "proj"
    inner.mkdir()
    synp = _project(inner)
    synp.write_text(synp.read_text(encoding="utf-8").replace('"refs.bib"', '"../refs.bib"'), encoding="utf-8")
    box = intake.make_inbox(inner, "entrada")
    (box / "a.txt").write_text(LONG, encoding="utf-8")
    with pytest.raises(SystemExit):
        intake.apply(synp)


# --------------------------------------------------------------------------- the coder accepts what intake prepared


def test_prepared_text_reaches_the_coder(tmp_path):
    synp = _project(tmp_path)
    box = intake.make_inbox(tmp_path, "entrada")
    (box / "entrevista.txt").write_text(LONG, encoding="utf-8")
    intake.apply(synp)
    m = runs.code(synp, "handoff", "document", "entrevista", input_path=tmp_path / "fontes" / "entrevista.txt", model="test")
    assert m["status"] == "pending", m.get("error")                            # requests written: the key was accepted


DATASET_TEMPLATE = """SOURCE FIELDS
    REQUIRED story ON DATASET "story.id"
    REQUIRED outlet ON DATASET "story.outlet"
END SOURCE FIELDS

FIELD story TYPE TEXT
    SCOPE SOURCE
    IDENTIFIES story
END FIELD

FIELD outlet TYPE TEXT
    SCOPE SOURCE
    DESCRIPTION Where it was published
END FIELD

ITEM FIELDS
    REQUIRED excerpt
END ITEM FIELDS

FIELD excerpt TYPE QUOTATION
    SCOPE ITEM
    DESCRIPTION Words of the story
    GUIDELINES
        Copy literally.
    END GUIDELINES
END FIELD
"""


def test_prepared_record_reaches_the_coder_and_is_anchored(tmp_path):
    synp = _project(tmp_path)
    (tmp_path / "t.synt").write_text(DATASET_TEMPLATE, encoding="utf-8")
    synp.write_text(synp.read_text(encoding="utf-8").replace("END PROJECT", 'INCLUDE DATASET "fontes/*.toml"\nEND PROJECT'), encoding="utf-8")
    box = intake.make_inbox(tmp_path, "entrada")
    (box / "n1.toml").write_text('[story]\nid = "n001"\noutlet = "Jornal"\n\n[text]\nbody = "O rio subiu duas vezes neste ano."\n', encoding="utf-8")
    # records only: no bibliography is asked for, and the project compiles without one
    synp.write_text(re.sub(r"INCLUDE BIBLIOGRAPHY.*\n", "", synp.read_text(encoding="utf-8")), encoding="utf-8")
    assert intake.apply(synp)["records"] == ["n1"]
    assert not [d for d in compile_project(synp)["validation"]["diagnostics"] if d["severity"] == "error"]
    m = runs.code(synp, "handoff", "dataset", "n001", input_path=tmp_path / "fontes" / "n1.toml", model="test")
    assert m["status"] == "pending", m.get("error")
    assert m["inputs"]["n001"]["kind"] == "dataset_record"
    run = tmp_path / "runs" / m["id"]
    assert any("O rio subiu duas vezes" in p.read_text(encoding="utf-8") for p in (run / "requests").glob("*.md"))
    data = read_json(run / "manifest.json")                                   # an accepted run anchors against the record
    data.update(status="accepted", accepted_files={"anotacoes/n001.syn": "0"}, outputs={"output/n001.syn": "0"})
    (run / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
    from sklib import anchor
    assert "O rio subiu" in anchor.run_sources(tmp_path)["anotacoes/n001.syn"]["n001"]["text"]


# --------------------------------------------------------------------------- the page


def test_tab_opens_first_only_while_nothing_is_coded(tmp_path):
    synp = _project(tmp_path)
    page = view.build_view(synp, lang="pt").read_text(encoding="utf-8")
    assert 'data-start="sources"' in page and 'href="#tab-sources"' in page and "Nenhuma fonte foi codificada ainda" in page
    (tmp_path / "anotacoes" / "a.syn").write_text("SOURCE @old1\n    descricao: x\nEND SOURCE\n", encoding="utf-8")
    page = view.build_view(synp, lang="pt").read_text(encoding="utf-8")
    assert 'data-start="overview"' in page and "Nenhuma fonte foi codificada ainda" not in page
    assert 'data-tab="sources"' in page                                        # the guide stays available


def test_page_escapes_names_and_tells_how_to_convert_pdf(tmp_path):
    box = intake.make_inbox(tmp_path, "inbox")
    (box / "a&b 'x'.pdf").write_bytes(b"%PDF")
    page = view.build_intake(tmp_path, "pt").read_text(encoding="utf-8")
    assert "a&amp;b &#x27;x&#x27;.pdf" in page
    assert "PDF: converta para .txt" in page and "codificação UTF-8" in page and "(OCR)" in page


def test_every_language_has_every_source_text():
    import test_view
    problems = []
    for code in view_text.LANGS:
        test_view._walk(intake_text.SOURCES["en"], intake_text.SOURCES[code], f"SOURCES.{code}", problems)
        assert set(intake_text.SOURCES[code]["kinds"]) == set(intake.KINDS), code
        assert re.fullmatch(r"[a-z]+", intake_text.SOURCES[code]["inbox"])
    assert not problems, problems


def test_parts_of_a_converted_pdf_are_joined_word_for_word(tmp_path):
    box = intake.make_inbox(tmp_path, "inbox")
    (box / "Art.p001-010.md").write_text("<!-- page 1 -->\nO custo\\_total \\(R$\\) subiu.\n", encoding="utf-8")
    (box / "Art.p011-012.md").write_text("Fim \\* do texto.\n", encoding="utf-8")
    (box / "Gap.p001-010.md").write_text("a", encoding="utf-8")
    (box / "Gap.p021-030.md").write_text("b", encoding="utf-8")
    (box / "Has.p001-002.md").write_text("novo", encoding="utf-8")
    (box / "Has.md").write_text("antigo", encoding="utf-8")
    assert intake.join_parts(tmp_path) == {"joined": 1, "incomplete": 1, "exists": 1}
    assert (box / "Art.md").read_text(encoding="utf-8") == "O custo_total (R$) subiu.\n\nFim * do texto.\n"
    assert (box / "Has.md").read_text(encoding="utf-8") == "antigo" and not (box / "Gap.md").exists()
    names = {f["name"] for f in intake.scan(tmp_path)["files"]}
    assert "Art.md" in names and not any(n.startswith("Art.p") for n in names)      # parts kept, out of the inventory
    assert (box / ".parts" / "Art.p001-010.md").exists()
    assert "joined=0 incomplete=1 exists=1" in _cli(tmp_path, "--lang", "pt", "--join").stdout
