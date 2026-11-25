# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""The project view (sklib/view.py and its view_* companions).

Besides the parser and the page basics, these tests guard the rule that the view is built from the
project: field names, types, scopes and relations come from the template, never from the code.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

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


def _data(page: str) -> dict:
    """The JSON the page carries for hover help, concepts and occurrences."""
    start = page.index("var T=") + len("var T=")
    obj, _ = json.JSONDecoder().raw_decode(page[start:].replace("<\\/", "</"))
    return obj


# --------------------------------------------------------------------------- parser


def test_parser_builds_blocks_and_fields():
    nodes = view.parse(ITEM)
    assert [n.kw for n in nodes] == ["SOURCE", "ITEM"]
    item = nodes[1]
    assert item.text == "@a1" and item.closed and item.end == "END ITEM"
    assert [(c.kw, c.text) for c in item.children][:2] == [("trecho", '"o rio subiu"'), ("codigos", "enchente, alerta")]


def test_parser_keeps_line_numbers():
    nodes = view.parse(ITEM)
    assert (nodes[0].line, nodes[0].end_line) == (1, 3)
    assert (nodes[1].line, nodes[1].end_line) == (5, 9)
    assert [c.line for c in nodes[1].children] == [6, 7, 8]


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


# --------------------------------------------------------------------------- page basics


def test_render_has_cards_pills_chain_and_quote(tmp_path):
    out = view.build_view(_project(tmp_path, ITEM), lang="en")
    page = out.read_text(encoding="utf-8")
    assert out == tmp_path / "view" / "index.html"
    assert re.search(r'class="card k-item[ "]', page) and re.search(r'class="card k-source[ "]', page)
    assert re.search(r'<span class="pill[^"]*" data-c="enchente"', page)          # CODE values are concepts
    assert re.search(r'<span class="rel[^"]*" data-r="CAUSA" data-rf="cadeia"', page) and "→" in page   # CHAIN
    assert '<q class="quote">' in page                                             # QUOTATION
    assert "END ITEM" in page                                                      # block lines stay visible
    assert "1 source · 1 item" in page                                             # singular forms


def test_values_are_escaped(tmp_path):
    syn = 'ITEM @a1\n    trecho: <script>alert(1)</script> & "x"\n    codigos: a\nEND ITEM\n'
    page = view.build_view(_project(tmp_path, syn), lang="en").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page


def test_page_loads_nothing_and_is_deterministic(tmp_path):
    synp = _project(tmp_path, ITEM)
    first = view.build_view(synp, lang="en").read_bytes()
    assert view.build_view(synp, lang="en").read_bytes() == first
    page = first.decode("utf-8")
    # nothing is fetched: no external script, image, stylesheet or font; only links the researcher may click
    assert not re.findall(r"""src=["']https?://""", page)
    assert not re.findall(r"""<link[^>]+href=["']https?://""", page)
    assert b"@import" not in first and b"fetch(" not in first and b"url(http" not in first
    assert set(re.findall(r'<a [^>]*href="(https?://[^"/]+)', page)) <= {"https://synesis-lang.org", "https://github.com"}


def test_language_switch(tmp_path):
    synp = _project(tmp_path, ITEM)
    pt = view.build_view(synp, lang="pt").read_text(encoding="utf-8")
    en = view.build_view(synp, lang="en").read_text(encoding="utf-8")
    assert "Visão do projeto" in pt and "Por onde começar" in pt and "Possibilidades" in pt
    assert "Project view" in en and "Where to start" in en and "Possibilities" in en


def test_pending_run_output_is_listed_but_accepted_is_not(tmp_path):
    synp = _project(tmp_path, ITEM)
    for rid, status in (("001-document-a", "complete"), ("002-document-b", "accepted")):
        out = tmp_path / "runs" / rid / "output"
        out.mkdir(parents=True)
        (out / f"{rid[-1]}.syn").write_text(f"ITEM @{rid[-1]}\n    codigos: novo_{rid[-1]}\nEND ITEM\n", encoding="utf-8")
        (tmp_path / "runs" / rid / "manifest.json").write_text(json.dumps({"id": rid, "status": status}), encoding="utf-8")
    page = view.build_view(synp, lang="en").read_text(encoding="utf-8")
    assert "Awaiting your acceptance" in page and "novo_a" in page and "novo_b" not in page
    assert 'data-tab="pending"' in page


def test_bib_and_toml_are_shown(tmp_path):
    synp = _project(tmp_path, ITEM, {
        "r.bib": "@article{silva2020,\n  title = {Rios},\n  year = {2020}\n}\n",
        "records/x.toml": '[texto]\nreferencia = "A 1.2"\n'})
    page = view.build_view(synp, lang="en").read_text(encoding="utf-8")
    assert "silva2020" in page and "Rios" in page and "A 1.2" in page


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


# --------------------------------------------------------------------------- the proof project


def _proof(tmp_path):
    dest = tmp_path / "prova"
    shutil.copytree(PROVA, dest, ignore=shutil.ignore_patterns("dashboard", "view", "saida"))
    return dest / "prova.synp"


def test_real_proof_project_renders_every_tab(tmp_path):
    page = view.build_view(_proof(tmp_path), lang="en").read_text(encoding="utf-8")
    for tab in ("overview", "start", "project", "template", "ontology", "annotations", "references", "poss"):
        assert f'data-tab="{tab}"' in page, tab
    assert page.count('class="card k-item') >= 10 and 'class="card k-ontology' in page
    data = _data(page)
    assert {"trecho", "nota", "codigos", "cadeia"} <= set(data["f"])           # from the template
    assert data["o"] and all(o["id"].startswith("c-anotacoes-") for lst in data["o"].values() for o in lst)
    assert 'id="matrix"' in page and 'class="mxsum"' in page


def test_proof_problems_are_reported_where_they_are(tmp_path):
    synp = _proof(tmp_path)
    syn = synp.parent / "anotacoes" / "ent02.syn"
    syn.write_text(syn.read_text(encoding="utf-8").replace(
        "desistencia_de_participantes -> CAUSA -> cansaco_dos_participantes",
        "desistencia_de_participantes -> SOBRECARREGA -> cansaco_dos_participantes"), encoding="utf-8", newline="\n")
    page = view.build_view(synp, lang="pt").read_text(encoding="utf-8")
    assert "A relação «SOBRECARREGA» não está declarada no template para este campo." in page
    assert 'class="rel undef" data-r="SOBRECARREGA"' in page
    assert "alterado desde a aceitação" in page                              # the file differs from the accepted one
    assert re.search(r'href="#c-anotacoes-ent02-syn-\d+">anotacoes/ent02\.syn:\d+', page)


# --------------------------------------------------------------------------- dynamic: nothing is tied to field names

OTHER_TEMPLATE = """SOURCE FIELDS
    REQUIRED kind
END SOURCE FIELDS

FIELD kind TYPE ENUMERATED
    SCOPE SOURCE
    DESCRIPTION What sort of source this is
    VALUES
        interview: A conversation with a participant
        report: A written institutional report
    END VALUES
END FIELD

ITEM FIELDS
    REQUIRED excerpt, comment, tags
    OPTIONAL strength
END ITEM FIELDS

FIELD excerpt TYPE QUOTATION
    SCOPE ITEM
    DESCRIPTION Words of the source
END FIELD

FIELD comment TYPE MEMO
    SCOPE ITEM
    DESCRIPTION My reading of the excerpt
END FIELD

FIELD tags TYPE CODE
    SCOPE ITEM
    DESCRIPTION Concepts in the excerpt
END FIELD

FIELD strength TYPE SCALE
    SCOPE ITEM
    FORMAT [1..5]
    DESCRIPTION How strongly the excerpt expresses its concepts
END FIELD

ONTOLOGY FIELDS
    REQUIRED meaning
    OPTIONAL theme
END ONTOLOGY FIELDS

FIELD meaning TYPE TEXT
    SCOPE ONTOLOGY
    DESCRIPTION What the concept means
END FIELD

FIELD theme TYPE TOPIC
    SCOPE ONTOLOGY
    DESCRIPTION Broad theme
END FIELD
"""

OTHER_SYN = """SOURCE @s1
    kind: interview
END SOURCE

ITEM @s1
    excerpt: We stopped going when the bus line was cut.
    comment: Access depends on transport; the cut ended participation.
    tags: transport, dropout
    strength: 4
END ITEM
"""

OTHER_SYNO = """ONTOLOGY transport
    meaning: Means of getting to the place of the activity.
    theme: access
END ONTOLOGY

ONTOLOGY dropout
    meaning: Leaving the activity for good.
    theme: participation
END ONTOLOGY
"""


def _other(tmp_path, syn=OTHER_SYN):
    (tmp_path / "notes").mkdir()
    (tmp_path / "concepts").mkdir()
    (tmp_path / "tpl.synt").write_text(OTHER_TEMPLATE, encoding="utf-8")
    (tmp_path / "notes" / "s1.syn").write_text(syn, encoding="utf-8")
    (tmp_path / "concepts" / "c.syno").write_text(OTHER_SYNO, encoding="utf-8")
    (tmp_path / "refs.bib").write_text("@misc{s1,\n  title = {Interview 1},\n  year = {2026}\n}\n", encoding="utf-8")
    synp = tmp_path / "study.synp"
    synp.write_text('PROJECT study\nTEMPLATE "tpl.synt"\nINCLUDE BIBLIOGRAPHY "refs.bib"\nINCLUDE ANNOTATIONS "notes"\n'
                    'INCLUDE ONTOLOGY "concepts"\nEND PROJECT\n', encoding="utf-8")
    return synp


def test_another_template_drives_the_page(tmp_path):
    page = view.build_view(_other(tmp_path), lang="en").read_text(encoding="utf-8")
    data = _data(page)
    # every field comes from this template, with its own type and scope
    assert {k: (v["t"], v["s"]) for k, v in data["f"].items()} == {
        "kind": ("ENUMERATED", "SOURCE"), "excerpt": ("QUOTATION", "ITEM"), "comment": ("MEMO", "ITEM"),
        "tags": ("CODE", "ITEM"), "strength": ("SCALE", "ITEM"), "meaning": ("TEXT", "ONTOLOGY"),
        "theme": ("TOPIC", "ONTOLOGY")}
    assert data["f"]["kind"]["v"] == [["interview", "A conversation with a participant"],
                                     ["report", "A written institutional report"]]
    # the field names of other projects (or of the proof) never appear
    for name in ("trecho", "nota", "codigos", "cadeia", "definicao", "grupo", "descricao"):
        assert f'data-f="{name}"' not in page and f'"{name}"' not in json.dumps(data["f"])
    # the memo label of the occurrences panel, the concepts and the matrix come from this project
    assert data["mf"] == "comment"
    assert set(data["o"]) == {"transport", "dropout"} and data["c"]["transport"]["f"][0] == ["meaning",
                                                                                               "Means of getting to the place of the activity."]
    assert '<option value="access">access</option>' in page                    # groups from the TOPIC field
    assert '<span class="kl">codes applied</span>' in page and '<span class="kl">chains</span>' not in page
    assert re.search(r'<q class="quote">We stopped going', page)
    # the possibilities tab sees what exists: a scale and a closed list are already there; no chain yet
    assert "This project already has a scale: «strength»." in page
    assert "This project already has: «kind»." in page
    assert "This project does not record connections between concepts yet." in page
    # hover help is attached to this template's words, with its field names
    assert 'data-k="SCOPE" data-kv="ITEM" data-kf="strength"' in page
    assert 'data-k="T:SCALE"' in page


def test_undefined_follows_the_compiler(tmp_path):
    syn = OTHER_SYN.replace("tags: transport, dropout", "tags: transport, dropout, distance")
    page = view.build_view(_other(tmp_path, syn), lang="en").read_text(encoding="utf-8")
    data = _data(page)
    assert data["u"] == ["distance"]                                          # reported by the compiler (UndefinedCode)
    assert 'class="pill undef" data-c="distance"' in page and 'class="pill" data-c="transport"' in page
    assert "The code «distance» has no definition in the ontology yet" in page


def test_chain_concepts_outside_the_ontology_are_not_called_undefined(tmp_path):
    synp = _project(tmp_path, ITEM)                       # no ontology at all, and the template does not ask for one
    data = _data(view.build_view(synp, lang="en").read_text(encoding="utf-8"))
    assert "chuva" in data["o"] and "chuva" not in data["u"]


def test_large_projects_cap_the_matrix(tmp_path, monkeypatch):
    monkeypatch.setattr(view, "MATRIX_MAX_ROWS", 3)
    monkeypatch.setattr(view, "MATRIX_MAX_COLS", 1)
    syn = ITEM + ('\nSOURCE @a2\n    descricao: Outra\nEND SOURCE\n\n'
                  'ITEM @a2\n    trecho: "x"\n    codigos: seca, alerta, fogo, gelo\nEND ITEM\n')
    page = view.build_view(_project(tmp_path, syn), lang="en").read_text(encoding="utf-8")
    table = page[page.index('<table class="mx"'):page.index("</table>", page.index('<table class="mx"'))]
    assert table.count("<tr data-n=") == 3 and table.count('<th class="mc" data-ci=') == 1
    assert "Showing the 3 most frequent concepts" in page and 'data-ns="2"' in table


def test_out_folder_on_another_drive_falls_back_to_an_absolute_address(tmp_path, monkeypatch):
    synp = _project(tmp_path, ITEM)

    def other_drive(*_a, **_k):
        raise ValueError("path is on mount 'D:', start on mount 'C:'")
    monkeypatch.setattr(view.os.path, "relpath", other_drive)
    page = view.build_view(synp, out_dir=tmp_path / "elsewhere", lang="en").read_text(encoding="utf-8")
    assert f'data-base="{tmp_path.resolve().as_uri()}"' in page


def test_a_broken_compiler_still_gives_a_page(tmp_path, monkeypatch):
    def boom(_synp):
        raise RuntimeError("compiler exploded")
    monkeypatch.setattr("sklib.project.compile_project", boom)
    page = view.build_view(_project(tmp_path, ITEM), lang="en").read_text(encoding="utf-8")
    assert "could not be compiled for this page (RuntimeError: compiler exploded)" in page
    assert re.search(r'class="card k-item[ "]', page)


# --------------------------------------------------------------------------- language of the page = language of the project

def _lang_of(page: str) -> str:
    return re.search(r'<html lang="([\w-]+)"', page).group(1).split("-")[0]


def test_page_follows_the_project_prose_not_the_system(tmp_path, monkeypatch):
    monkeypatch.setenv("SYNESIS_SKILL_LANG", "pt-BR")                     # the system says Portuguese...
    page = view.build_view(_other(tmp_path), out_dir=tmp_path / "v").read_text(encoding="utf-8")
    assert _lang_of(page) == "en"                                          # ...but the project is written in English
    assert view.page_language(tmp_path / "study.synp") == ("en", "the project's own text")


def test_quotations_do_not_decide_the_language(tmp_path):
    # English excerpts (language of the source) with Portuguese memos and description (the researcher's)
    synp = _other(tmp_path, OTHER_SYN.replace(
        "    comment: Access depends on transport; the cut ended participation.\n",
        "    comment: A fonte associa a saída do grupo ao corte da linha; é uma condição de acesso, não uma escolha.\n"))
    tpl = tmp_path / "tpl.synt"
    tpl.write_text(tpl.read_text(encoding="utf-8")
                   .replace("Words of the source", "Palavras da fonte, copiadas como estão")
                   .replace("My reading of the excerpt", "A minha leitura do trecho e por que ele importa para a pesquisa")
                   .replace("What the concept means", "O que o conceito significa e quando se aplica")
                   .replace("How strongly the excerpt expresses its concepts", "Quanto o trecho expressa os seus conceitos"),
                   encoding="utf-8")
    (tmp_path / "concepts" / "c.syno").write_text(OTHER_SYNO.replace(
        "Means of getting to the place of the activity.", "Meio de chegar ao local da atividade, como ônibus ou carona.").replace(
        "Leaving the activity for good.", "Saída definitiva da atividade, por qualquer razão que a fonte dê."), encoding="utf-8")
    assert view.page_language(synp)[0] == "pt"


def test_recorded_choices_win_over_the_text(tmp_path, monkeypatch):
    monkeypatch.delenv("SYNESIS_SKILL_LANG", raising=False)
    synp = _other(tmp_path)                                                # English prose
    (tmp_path / ".env").write_text("SYNESIS_CODER_LANGUAGE=Brazilian Portuguese\n", encoding="utf-8")
    assert view.page_language(synp) == ("pt", "SYNESIS_CODER_LANGUAGE in the project .env")
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs" / "decisions.jsonl").write_text(
        json.dumps({"type": "project_language", "note": "English; prose, guidelines and coder output in it"}) + "\n",
        encoding="utf-8")
    assert view.page_language(synp) == ("en", "project_language decision")
    assert _lang_of(view.build_view(synp, lang="pt").read_text(encoding="utf-8")) == "pt"   # --lang still wins


def test_a_run_language_is_used_when_nothing_else_is_recorded(tmp_path, monkeypatch):
    monkeypatch.setenv("SYNESIS_SKILL_LANG", "en")
    synp = _project(tmp_path, ITEM)                                        # too little prose to tell
    run = tmp_path / "runs" / "001-document-a1"
    run.mkdir(parents=True)
    (run / "manifest.json").write_text(json.dumps({"id": run.name, "status": "accepted",
                                                   "output_language": "Brazilian Portuguese"}), encoding="utf-8")
    assert view.page_language(synp) == ("pt", "language of run 001-document-a1")
    (run / "manifest.json").write_text(json.dumps({"id": run.name, "status": "accepted"}), encoding="utf-8")
    assert view.page_language(synp) == ("en", "the operating system")


# --------------------------------------------------------------------------- every language is complete

def _placeholders(text):
    return sorted(set(re.findall(r"\{(\w+)\}", text)))


def _walk(en, other, path, problems):
    if isinstance(en, dict):
        if path.endswith(".short"):                        # English uses the compiler's own first sentence
            return
        missing, extra = set(en) - set(other), set(other) - set(en)
        if missing or extra:
            problems.append(f"{path}: missing {sorted(missing)} extra {sorted(extra)}")
        for k in set(en) & set(other):
            _walk(en[k], other[k], f"{path}.{k}", problems)
    elif isinstance(en, (list, tuple)):
        if len(en) != len(other):
            problems.append(f"{path}: {len(other)} forms instead of {len(en)}")
        for i, (a, b) in enumerate(zip(en, other)):
            _walk(a, b, f"{path}[{i}]", problems)
    elif isinstance(en, str) and not path.endswith("short_fallback"):
        if not isinstance(other, str) or _placeholders(en) != _placeholders(other):
            problems.append(f"{path}: placeholders {_placeholders(en)} vs {_placeholders(str(other))}")


def test_every_language_has_every_text_and_placeholder():
    from sklib import view_text as vt
    problems = []
    for code in vt.LANGS:
        for table in ("STRINGS", "S", "KW", "HELP", "LINKS", "TAB_SHORT", "RUN_STATUS", "GUIDE"):
            got = getattr(vt, table)
            if code not in got:
                problems.append(f"{table}: no {code}")
                continue
            _walk(got["en"], got[code], f"{table}.{code}", problems)
        if code != "en":
            short = vt.S[code]["short"]
            assert set(short) == {"MissingRequiredField", "InvalidChainRelation", "UndefinedCode"}, code
            assert "{code}" in vt.S[code]["short_fallback"], code
    assert not problems, "\n".join(problems[:40])


def test_every_language_renders_and_is_detected(tmp_path):
    from sklib import view_text as vt
    synp = _project(tmp_path, ITEM)
    for code, meta in vt.LANGS.items():
        page = view.build_view(synp, lang=code).read_text(encoding="utf-8")
        assert f'<html lang="{meta["html"]}">' in page
        assert vt.GUIDE[code]["tab"] in page and vt.HELP[code]["tab"] in page
        assert view._ui_lang(meta["label"]) == code or code == "zh"
    assert view._ui_lang("Brazilian Portuguese") == "pt" and view._ui_lang("Spanish") == "es"
    assert view._ui_lang("français") == "fr" and view._ui_lang("Deutsch") == "de"
    assert view._ui_lang("Italian") == "it" and view._ui_lang("Simplified Chinese") == "zh" and view._ui_lang("中文") == "zh"
    assert view._ui_lang("Klingon") is None


def test_prose_in_other_languages_is_recognized(tmp_path):
    texts = {
        "es": "Estudio sobre las huertas comunitarias de la ciudad y cómo los vecinos se organizan para mantenerlas cuando falta el agua.",
        "fr": "Étude sur les jardins partagés de la ville et la façon dont les habitants les entretiennent quand l’eau manque pour les cultures.",
        "de": "Studie über die Gemeinschaftsgärten der Stadt und wie die Nachbarn sie pflegen, wenn das Wasser für die Beete nicht reicht.",
        "it": "Studio sugli orti comunitari della città e su come gli abitanti li mantengono quando manca l’acqua per le coltivazioni.",
        "zh": "本研究关注城市社区菜园，以及居民在缺水时如何组织起来维护菜园、分工合作并保持参与。",
    }
    for code, text in texts.items():
        folder = tmp_path / code
        folder.mkdir()
        synp = _project(folder, ITEM)
        synp.write_text(f'PROJECT p\nTEMPLATE "t.synt"\nDESCRIPTION\n{text} {text}\nEND DESCRIPTION\nEND PROJECT\n', encoding="utf-8")
        assert view.page_language(synp) == (code, "the project's own text"), code


def test_text_cannot_break_out_of_the_page_script(tmp_path):
    synp = _project(tmp_path, ITEM)
    tpl = tmp_path / "t.synt"
    tpl.write_text(tpl.read_text(encoding="utf-8").replace("FIELD codigos TYPE CODE\n    SCOPE ITEM\n",
                   "FIELD codigos TYPE CODE\n    SCOPE ITEM\n    DESCRIPTION a <!--<script> b </script> c\n"), encoding="utf-8")
    page = view.build_view(synp, lang="en").read_text(encoding="utf-8")
    script = page[page.rindex("<script>"):]
    assert script.count("</script>") == 1 and "<!--" not in script
    assert _data(page)["f"]["codigos"]["d"] == "a <!--<script> b </script> c"
