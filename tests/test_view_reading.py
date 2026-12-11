# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Reading and Navigate tabs of the project view (sklib/view_reading.py).

The rule that matters: a highlight is either exact or absent. Positions come from the same
normalization `anchor` uses; a text that cannot be aligned is shown without highlights.
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "skills" / "synesis" / "scripts"))

from sklib import anchor, view, view_reading as vr  # noqa: E402

PROVA = ROOT / "proof" / "prova"


def test_alignment_equals_anchor_normalization_and_maps_back():
    text = "Ela disse:  “a horta­ cresce” —\nmas o terre-\n  no é alugado… e  pronto."
    norm, idx = vr.aligned(text)
    assert norm == anchor.normalize(text)
    assert len(idx) == len(norm)
    p = norm.find("terreno")
    assert text[idx[p]:idx[p + len("terreno") - 1] + 1].replace("\n", "").replace(" ", "") == "terre-no"


def test_excerpt_found_with_other_quotes_and_spaces_maps_to_the_original_words():
    text = "Participante: O que segura o grupo é a “reunião”\n do sábado. Fim."
    found, missing = vr.spans(text, [('O que segura o grupo é a "reunião" do sábado.', "i1"), ("não existe", "i2")])
    assert missing == ["i2"]
    (s, e, key), = found
    assert key == "i1" and text[s:e].startswith("O que segura") and text[s:e].endswith("sábado.")


def test_marks_escape_text_and_anchor_every_overlapping_excerpt():
    text = "a <b> & c d e"
    found, _ = vr.spans(text, [("<b> & c", "x"), ("c d", "y")])
    html = vr.marked(text, found, "r0-", {"x": "X", "y": "Y"})
    assert "&lt;b&gt; &amp;" in html and "<b>" not in html
    assert 'id="r0-q-x"' in html and 'id="r0-q-y"' in html
    assert 'title="X, Y"' in html            # the overlap names both annotations


def test_unalignable_text_gets_no_highlight(monkeypatch):
    monkeypatch.setattr(vr, "aligned", lambda text: None)
    found, missing = vr.spans("abc", [("abc", "k")])
    assert found is None and missing == ["k"]


def _proof(tmp_path):
    dest = tmp_path / "prova"
    shutil.copytree(PROVA, dest, ignore=shutil.ignore_patterns("dashboard", "view", "saida"))
    return dest / "prova.synp"


def test_page_has_reading_and_navigate_with_every_quotation_highlighted(tmp_path):
    synp = _proof(tmp_path)
    page = view.render(synp, lang="pt")
    assert 'data-tab="reading"' in page and 'data-tab="navigate"' in page
    for ref in ("art01", "ent01", "ent02"):
        assert f'id="rd-{ref}"' in page
    anchored = anchor.check(synp.parent, view.gather(synp)[0]["analytic"], "")["summary"]["found"]
    assert len(set(re.findall(r'id="r\d+-q-([^"]+)"', page))) == anchored   # one anchor per excerpt found
    assert 'class="rd-nf"' not in page                                         # nothing missing in the proof
    # every annotation links to its block in the annotations tab, which is on the page
    for target in re.findall(r'<div class="rl">.*?href="#(c-[^"]+)"', page):
        assert f'id="{target}"' in page
    assert "Tópicos da ontologia" in page and "fatores_de_continuidade" in page


def test_large_project_selection_limits_reading_to_the_selected_sources(tmp_path):
    synp = _proof(tmp_path)
    page = view.render(synp, lang="en", depth="sample", focus="ent01")
    assert 'id="rd-ent01"' in page and 'id="rd-ent02"' not in page
    assert "more source(s) are outside this view" in page
    assert "@ent02" in page                 # Navigate still counts the whole project


def test_every_language_has_every_text():
    keys = set(vr.TEXT["en"])
    for lang, t in vr.TEXT.items():
        assert set(t) == keys, lang
    assert set(vr.TEXT) == set(view.LANGS)
