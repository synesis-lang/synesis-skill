"""The coder's internal codebook reaches the session through the Skill, and --verify is guarded.

synesis-coder 0.16.0+ builds concept cards and per-value examples from the project's own
annotations and puts them in every extraction prompt. The Skill drives the coder's modes, so
the handoff request the researcher's Claude session answers must carry them, without the
previous annotation of the reference being coded, and the run manifest must record the setting.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugin" / "skills" / "synesis" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from sklib import runs  # noqa: E402

codebook = pytest.importorskip("synesis_coder.codebook", reason="synesis-coder without the internal codebook")

TEMPLATE = """SOURCE FIELDS
    REQUIRED description
END SOURCE FIELDS

FIELD description TYPE TEXT
    SCOPE SOURCE
    DESCRIPTION What the source is about
    GUIDELINES
        One sentence.
    END GUIDELINES
END FIELD

ITEM FIELDS
    REQUIRED text, chain
END ITEM FIELDS

FIELD text TYPE QUOTATION
    SCOPE ITEM
    DESCRIPTION Verbatim excerpt
    GUIDELINES
        Copy one sentence.
    END GUIDELINES
END FIELD

FIELD chain TYPE CHAIN
    SCOPE ITEM
    ARITY >= 2
    DESCRIPTION Relation between concepts
    RELATIONS
        INFLUENCES: A affects B
        ENABLES: A makes B possible
    END RELATIONS
    GUIDELINES
        Concepts named in the excerpt.
    END GUIDELINES
END FIELD
"""

BIB = """@article{alpha2020,
  title = {Alpha},
  abstract = {Community trust raises the acceptance of wind farms. Costs remain a barrier.}
}

@article{beta2021,
  title = {Beta},
  abstract = {Fair procedures enable local support for solar parks.}
}
"""

ANNOTATIONS = """SOURCE @alpha2020
    description: Trust and acceptance of wind farms.
END SOURCE

ITEM @alpha2020
    text: Community trust raises the acceptance of wind farms.
    chain: trust -> INFLUENCES -> acceptance
END ITEM

SOURCE @beta2021
    description: Procedures and support for solar parks.
END SOURCE

ITEM @beta2021
    text: Fair procedures enable local support for solar parks.
    chain: procedural_justice -> ENABLES -> acceptance
END ITEM
"""


def _project(tmp_path: Path) -> Path:
    (tmp_path / "t.synt").write_text(TEMPLATE, encoding="utf-8")
    (tmp_path / "refs.bib").write_text(BIB, encoding="utf-8")
    (tmp_path / "annotations").mkdir()
    (tmp_path / "annotations" / "a.syn").write_text(ANNOTATIONS, encoding="utf-8")
    synp = tmp_path / "p.synp"
    synp.write_text('PROJECT p\nTEMPLATE "t.synt"\nINCLUDE BIBLIOGRAPHY "refs.bib"\n'
                    'INCLUDE ANNOTATIONS "annotations/*.syn"\nEND PROJECT\n', encoding="utf-8")
    return synp


def _request_text(run_dir: Path) -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted((run_dir / "requests").glob("*.md")))


def test_handoff_request_carries_the_codebook_without_the_reference_itself(tmp_path, monkeypatch):
    monkeypatch.delenv(codebook.ENV, raising=False)
    synp = _project(tmp_path)
    m = runs.code(synp, "handoff", "abstract", "alpha2020", model="test")
    assert m["status"] == "pending", m.get("error")
    assert m["codebook"] == {"available": True, "on": True, "max_cards": codebook.DEFAULT_MAX_CARDS,
                             "setting": None}
    req = _request_text(runs.runs_dir(synp) / m["id"])
    assert codebook.CARDS_HEADER in req and codebook.EXAMPLES_HEADER in req
    # in the system prompt (before the abstract itself), the other reference is an example and
    # the one being coded is not (its previous annotation would be copied)
    system_part = req.split("<abstract>", 1)[0]
    assert "Fair procedures enable local support for solar parks." in system_part
    assert "Community trust raises the acceptance of wind farms." not in system_part


def test_codebook_switch_is_recorded(tmp_path, monkeypatch):
    monkeypatch.setenv(codebook.ENV, "0")
    synp = _project(tmp_path)
    m = runs.code(synp, "handoff", "abstract", "beta2021", model="test")
    assert m["codebook"]["on"] is False and m["codebook"]["setting"] == "0"
    assert codebook.CARDS_HEADER not in _request_text(runs.runs_dir(synp) / m["id"])


def test_verify_needs_abstract_and_the_api(tmp_path):
    synp = _project(tmp_path)
    with pytest.raises(SystemExit):
        runs.code(synp, "handoff", "abstract", "alpha2020", model="test", verify=True)
    with pytest.raises(SystemExit):
        runs.code(synp, "api", "document", "alpha2020", model="test", verify=True)
