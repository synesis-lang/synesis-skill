# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Large projects: size (sklib/size.py), selection (sklib/sample.py), the depth of the project view
and the review of a sample of annotations (sklib/review.py)."""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "skills" / "synesis" / "scripts"))

from sklib import review, sample, size, view  # noqa: E402

TEMPLATE = """SOURCE FIELDS
    REQUIRED kind
END SOURCE FIELDS

FIELD kind TYPE ENUMERATED
    SCOPE SOURCE
    DESCRIPTION What sort of source this is
    GUIDELINES
        interview or report.
    END GUIDELINES
    VALUES
        interview: A conversation with a participant
        report: A written institutional report
    END VALUES
END FIELD

ITEM FIELDS
    REQUIRED excerpt, comment, tags
END ITEM FIELDS

FIELD excerpt TYPE QUOTATION
    SCOPE ITEM
    DESCRIPTION Words of the source
    GUIDELINES
        Copy the words.
    END GUIDELINES
END FIELD

FIELD comment TYPE MEMO
    SCOPE ITEM
    DESCRIPTION My reading of the excerpt
    GUIDELINES
        One sentence.
    END GUIDELINES
END FIELD

FIELD tags TYPE CODE
    SCOPE ITEM
    DESCRIPTION Concepts in the excerpt
    GUIDELINES
        snake_case.
    END GUIDELINES
END FIELD

ONTOLOGY FIELDS
    REQUIRED meaning
END ONTOLOGY FIELDS

FIELD meaning TYPE TEXT
    SCOPE ONTOLOGY
    DESCRIPTION What the concept means
    GUIDELINES
        One sentence.
    END GUIDELINES
END FIELD
"""

CONCEPTS = ["transport", "dropout", "cost", "trust", "family", "rain"]
GROUPS = {"north": 6, "south": 4, "east": 2}


def _big(tmp_path):
    """12 sources in three folders, two items each, one source text each, and a backup copy."""
    (tmp_path / "tpl.synt").write_text(TEMPLATE, encoding="utf-8")
    bib, syno = [], []
    (tmp_path / "fontes").mkdir()
    n = 0
    for group, count in GROUPS.items():
        folder = tmp_path / "notes" / group
        folder.mkdir(parents=True)
        for _ in range(count):
            n += 1
            key = f"s{n:02d}"
            a, b = CONCEPTS[n % 6], CONCEPTS[(n + 1) % 6]
            first, second = f"First sentence of source {n}.", f"Second sentence of source {n}."
            (tmp_path / "fontes" / f"{key}.txt").write_text(f"Opening words. {first} Middle. {second} End.", encoding="utf-8")
            (folder / f"{key}.syn").write_text(
                f"SOURCE @{key}\n    kind: {'interview' if n % 2 else 'report'}\nEND SOURCE\n\n"
                f"ITEM @{key}\n    excerpt: {first}\n    comment: About {a}.\n    tags: {a}\nEND ITEM\n\n"
                f"ITEM @{key}\n    excerpt: {second}\n    comment: About {a} and {b}.\n    tags: {a}, {b}\nEND ITEM\n",
                encoding="utf-8")
            bib.append(f"@misc{{{key},\n  title = {{Source {n}}},\n  year = {{2026}}\n}}\n")
    for c in CONCEPTS:
        syno.append(f"ONTOLOGY {c}\n    meaning: The concept {c}.\nEND ONTOLOGY\n")
    (tmp_path / "concepts").mkdir()
    (tmp_path / "concepts" / "c.syno").write_text("\n".join(syno), encoding="utf-8")
    (tmp_path / "refs.bib").write_text("\n".join(bib), encoding="utf-8")
    (tmp_path / "bkp").mkdir()                              # a copy the project does not include
    (tmp_path / "bkp" / "old.syn").write_text("ITEM @s01\n    excerpt: OLD COPY TEXT\nEND ITEM\n", encoding="utf-8")
    synp = tmp_path / "study.synp"
    synp.write_text('PROJECT study\nTEMPLATE "tpl.synt"\nINCLUDE BIBLIOGRAPHY "refs.bib"\nINCLUDE ANNOTATIONS "notes"\n'
                    'INCLUDE ONTOLOGY "concepts"\nEND PROJECT\n', encoding="utf-8")
    return synp


def _data(page):
    m = re.search(r"var T=(\{.*?\});", page, re.S)
    return json.loads(m.group(1))


# --------------------------------------------------------------------------- size


def test_size_counts_what_the_project_includes(tmp_path, monkeypatch):
    synp = _big(tmp_path)
    m = size.measure(synp)
    assert m["counts"] == {"sources": 12, "items": 24, "concepts": 6, "references": 12, "records": 0}
    assert m["class"] == "small" and m["depth"] == "full" and m["outside"] == 1
    monkeypatch.setattr(size, "LIMITS", {"medium": {"units": 10, "mb": 99}, "large": {"units": 25, "mb": 99}})
    assert size.measure(synp)["class"] == "large"                 # 24 items + 6 concepts


def test_a_project_without_include_lines_is_read_whole(tmp_path):
    (tmp_path / "p.synp").write_text('PROJECT p\nTEMPLATE "t.synt"\nEND PROJECT\n', encoding="utf-8")
    assert size.project_files(tmp_path / "p.synp") is None


# --------------------------------------------------------------------------- selection


def test_allocation_is_proportional_with_a_minimum():
    take = sample.allocate({"a": 60, "b": 30, "c": 1}, 10, 2)
    assert sum(take.values()) == 10 and take["c"] == 1 and take["a"] > take["b"] >= 2
    assert sample.allocate({"a": 3, "b": 2}, 10, 2) == {"a": 3, "b": 2}            # budget above the population
    one_each = sample.allocate({f"g{i}": 5 for i in range(6)}, 4, 2)                # more groups than budget
    assert sum(one_each.values()) == 4 and max(one_each.values()) == 1


def _units(synp):
    entries, _ = view.collect(synp)
    parsed = {e.label: view.parse(e.path.read_text(encoding="utf-8")) for e in entries if e.group == "annotations"}
    fields = {"kind": {"t": "ENUMERATED", "s": "SOURCE"}, "tags": {"t": "CODE", "s": "ITEM"}}
    return sample.units(parsed, {"tags": "CODE", "kind": "ENUMERATED"}, fields)


def test_groups_are_the_folders_and_draws_repeat(tmp_path):
    us, rule = _units(_big(tmp_path))
    assert rule == "folder" and {u.stratum for u in us.values()} == {"north", "south", "east"}
    ch = sample.choose(us, "overview", seed=1)
    assert len(ch["keys"]) == 3 and {g: v[0] for g, v in ch["strata"].items()} == {"north": 1, "south": 1, "east": 1}
    assert sample.choose(us, "overview", seed=1)["keys"] == ch["keys"]
    assert sample.choose(us, "sample", seed=1, n_sources=7)["strata"] == {"north": [3, 6], "south": [2, 4], "east": [2, 2]}


def test_without_folders_the_closed_source_field_makes_the_groups(tmp_path):
    entries = {"a.syn": view.parse("SOURCE @x1\n    kind: interview\nEND SOURCE\nSOURCE @x2\n    kind: report\nEND SOURCE\n")}
    us, rule = sample.units(entries, {}, {"kind": {"t": "ENUMERATED", "s": "SOURCE"}})
    assert rule == "kind" and us["x1"].stratum == "interview" and us["x2"].stratum == "report"


def test_focus_matches_a_group_a_source_or_a_concept(tmp_path):
    us, _ = _units(_big(tmp_path))
    assert sample.focus_filter("South", us)[1] == "stratum" and len(sample.focus_filter("south", us)[0]) == 4
    assert sample.focus_filter("@S03", us)[1] == "source"
    pop, kind = sample.focus_filter("rain", us)
    assert kind == "concept" and all("rain" in u.concepts for u in pop.values())
    assert sample.focus_filter("nothing", us) == ({}, "none")


# --------------------------------------------------------------------------- project view


def test_overview_shows_a_selection_and_counts_everything(tmp_path, monkeypatch):
    monkeypatch.setattr(view, "MATRIX_MAX_COLS", 4)        # 12 sources > 4 columns: the matrix goes by group
    synp = _big(tmp_path)
    page = view.build_view(synp, lang="en", depth="overview").read_text(encoding="utf-8")
    assert "<b>Panoramic view.</b> This page shows 3 of 12 sources" in page
    assert len(re.findall(r'class="card k-item[ "]', page)) == 6                  # 3 sources x 2 items
    assert '<span class="kv">24</span><span class="kl">items</span>' in page     # counted over the whole project
    data = _data(page)
    occ = [o for lst in data["o"].values() for o in lst]
    assert len(occ) == 36 and sum(1 for o in occ if o.get("x")) == 27          # every occurrence, most not on the page
    assert data["mk"] == "g" and "Concepts by group" in page
    assert "OLD COPY TEXT" not in page and "1 Synesis files in this folder are not part of the project" in page
    assert json.loads((synp.parent / "view" / "view-settings.json").read_text(encoding="utf-8")) == {"depth": "overview"}
    assert view.LAST["depth"] == "overview" and view.LAST["shown"] == 3
    # the refresh keeps the depth; "auto" goes back to the size of the project (small -> full)
    view.build_view(synp, lang="en")
    assert view.LAST["depth"] == "overview"
    page = view.build_view(synp, lang="en", depth="auto").read_text(encoding="utf-8")
    assert view.LAST["depth"] == "full" and len(re.findall(r'class="card k-item[ "]', page)) == 24 and 'id="depth"' not in page


def test_a_block_with_a_problem_is_shown_outside_the_selection(tmp_path):
    synp = _big(tmp_path)
    bad = tmp_path / "notes" / "east" / "s12.syn"
    bad.write_text(bad.read_text(encoding="utf-8").replace("Second sentence of source 12.", "Words that are not there."),
                   encoding="utf-8")
    page = view.build_view(synp, lang="en", depth="overview", focus="north").read_text(encoding="utf-8")
    assert "Focus: north (group)" in page
    assert "outside the selection</span>" in page and "Words that are not there." in page


def test_focus_on_a_concept_reads_it_whole(tmp_path):
    synp = _big(tmp_path)
    page = view.build_view(synp, lang="en", depth="full", focus="rain").read_text(encoding="utf-8")
    assert view.LAST["matched"] == "concept"
    shown = set(re.findall(r'<span class="name"[^>]*>@?(s\d\d)<', page))
    with_rain = {p.stem for p in (tmp_path / "notes").rglob("*.syn") if "rain" in p.read_text(encoding="utf-8")}
    assert shown == with_rain and view.LAST["shown"] == len(with_rain)          # every source with the concept, no other


# --------------------------------------------------------------------------- review statistics


def test_wilson_and_the_rule_of_three():
    lo, hi = review.wilson(0, 30)
    assert lo == 0 and 0.11 < hi < 0.12
    lo, hi = review.wilson(4, 29)
    assert round(lo, 3) == 0.055 and round(hi, 3) == 0.306


def test_cohen_kappa():
    assert review.cohen_kappa(["a", "b", "a", "b"], ["a", "b", "a", "b"]) == 1
    assert round(review.cohen_kappa(["a", "a", "b", "b"], ["a", "b", "b", "b"]), 3) == 0.5


def test_krippendorff_alpha_matches_the_published_example():
    # Krippendorff (2011), "Computing Krippendorff's alpha-reliability", nominal data with missing values: 0.743
    rows = ["1 2 3 3 2 1 4 1 2 . . .", "1 2 3 3 2 2 4 1 2 5 . 3", ". 3 3 3 2 3 4 2 2 5 1 .", "1 2 3 3 2 4 4 1 2 5 1 ."]
    table = [r.split() for r in rows]
    units = [[table[r][u] for r in range(4) if table[r][u] != "."] for u in range(12)]
    assert round(review.krippendorff_alpha(units), 3) == 0.743


# --------------------------------------------------------------------------- review flow


def _export(tmp_path, rec, rater, verdicts, proposal=None, fmt="md"):
    """A review file as the page exports it: Markdown with the data block (or plain JSON)."""
    ids = [p["id"] for p in rec["items"]]
    js = [{"item": i, "verdict": v, "reason": "model_failure" if v == "rejected" else "", "note": "", "likert": {},
           "proposal": ""} for i, v in zip(ids, verdicts)]
    if proposal:
        js[-1]["proposal"] = proposal
    data = {"kind": "synesis-skill/review", "sample": rec["id"], "project": "study", "state": rec["state"],
            "rater": rater, "judgments": js}
    f = tmp_path / f"{rater}.{fmt}"
    if fmt == "json":
        f.write_text(json.dumps(data), encoding="utf-8")
    else:
        f.write_text(f"# Synesis review\n\nSome text for people.\n\n{review.EXPORT_MARK}\n```json\n{json.dumps(data)}\n```\n",
                     encoding="utf-8")
    return f


def test_review_draws_judges_imports_and_reports(tmp_path):
    synp = _big(tmp_path)
    rec = review.draw(synp, size=6, seed=3)
    assert len(rec["items"]) == 6 and rec["groups_rule"] == "folder"
    assert {g: v[0] for g, v in rec["groups"].items()} == {"north": 3, "south": 2, "east": 1}
    assert (synp.parent / "runs" / "audit" / "samples" / f"{rec['id']}.json").exists()
    page = review.build_page(synp, rec, "pt").read_text(encoding="utf-8")
    d = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', page, re.S).group(1))["d"]
    assert "Conferência das anotações" in page and "Answer the coordinator in Brazilian Portuguese." in d["ai"]
    q = d["items"][0]["vals"][0]
    assert q["t"] == "QUOTATION" and q["st"] == "found" and q["ctx"][1] == q["v"].rstrip()  # in its source context
    assert d["likert"] == ["comment", "tags"]                                            # what a person judges
    assert d["items"][0]["block"].startswith("ITEM @") and d["items"][0]["block"].endswith("END ITEM")
    fix = rec["snapshot"]["items"][-1]["block"].replace("tags:", "tags: transport,")
    review.import_review(synp, _export(tmp_path, rec, "A", ["approved"] * 5 + ["rejected"], proposal=fix))
    review.import_review(synp, _export(tmp_path, rec, "B", ["approved"] * 4 + ["rejected", "rejected"], fmt="json"))
    rep = review.report(synp, rec["id"])
    a = rep["raters"][0]
    assert a["counts"] == {"approved": 5, "rejected": 1, "doubt": 0} and a["reasons"] == {"model_failure": 1}
    assert a["observed_rejection_rate"] == round(1 / 6, 3) and a["proposals"] == 1
    assert a["weighted_rejection_rate"] is not None
    assert rep["agreement"]["items_in_common"] == 6 and rep["agreement"]["percent"] == round(5 / 6, 3)
    path, n = review.corrections(synp, rec["id"], "Brazilian Portuguese")
    text = path.read_text(encoding="utf-8")
    assert n == {"items": 2, "proposals": 1, "disagreements": 1, "changed": 0}
    assert "**The raters disagree.**" in text and "Correction proposed by A:" in text and fix in text
    assert "Answer the coordinator in Brazilian Portuguese." in text
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"kind": "something-else"}), encoding="utf-8")
    with pytest.raises(SystemExit):
        review.import_review(synp, bad)


def test_the_sample_is_frozen(tmp_path):
    synp = _big(tmp_path)
    rec = review.draw(synp, size=4, seed=1)
    first = rec["snapshot"]["items"][0]
    path = synp.parent / first["f"]
    path.write_text(path.read_text(encoding="utf-8").replace("comment: About", "comment: Changed later, about"),
                    encoding="utf-8")
    d = review.page_data(synp, review.load_sample(synp, rec["id"]))
    shown = d["items"][0]
    assert shown["block"] == first["block"] and "Changed later" not in json.dumps(shown)   # the copy, not the file
    assert shown.get("changed") == 1 and d["project_changed"] is True
    assert review.report(synp, rec["id"])["changed_since_draw"] >= 1


def test_duplicated_judgements_are_refused(tmp_path):
    synp = _big(tmp_path)
    rec = review.draw(synp, size=6, seed=1)
    f = _export(tmp_path, rec, "A", ["approved"] * 6, fmt="json")
    data = json.loads(f.read_text(encoding="utf-8"))
    data["judgments"] += [dict(data["judgments"][0], verdict="rejected")] * 20
    f.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(SystemExit, match="more than once"):
        review.import_review(synp, f)
    assert not (synp.parent / "runs" / "audit" / "reviews").exists()


def test_a_source_text_is_part_of_the_project_state(tmp_path):
    from sklib.common import project_state

    synp = _big(tmp_path)
    before = project_state(synp)["state"]
    (tmp_path / "fontes" / "s01.txt").write_text("A different text.", encoding="utf-8")
    assert project_state(synp)["state"] != before


def test_a_later_accepted_run_is_not_an_edit(tmp_path):
    from sklib import dashboard
    from sklib.common import sha256_bytes, sha256_file, write_json

    synp = _big(tmp_path)
    rel = "notes/north/s01.syn"
    runs = synp.parent / "runs"
    write_json(runs / "001-document-s01" / "manifest.json",
               {"id": "001-document-s01", "status": "accepted", "accepted_files": {rel: sha256_bytes(b"older version")}})
    write_json(runs / "002-document-s01" / "manifest.json",
               {"id": "002-document-s01", "status": "accepted", "accepted_files": {rel: sha256_file(synp.parent / rel)}})
    assert not [s for s in dashboard.gather(synp)["stale"] if s["what"] == rel]


def test_a_large_project_is_sent_to_the_synesis_tools(tmp_path, monkeypatch):
    from sklib import dashboard

    synp = _big(tmp_path)
    assert dashboard.too_large(synp) is None                                    # small: the page is built
    monkeypatch.setattr(size, "LIMITS", {"medium": {"units": 10, "mb": 99}, "large": {"units": 25, "mb": 99}})
    m = dashboard.too_large(synp)
    assert m["class"] == "large" and m["page_mb"] >= 0
