# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""`sk.py check` is the gate: a compiler error makes it NOT OK.

The case behind it (2026-12-21): a template declared `year ON BIBLIOGRAPHY`, the .bib had no year,
and `check` printed OK, because it reported only the skill's own lints.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugin" / "skills" / "synesis" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from sklib.project import check_template  # noqa: E402

TEMPLATE = """SOURCE FIELDS
    REQUIRED year ON BIBLIOGRAPHY
END SOURCE FIELDS

ITEM FIELDS
    REQUIRED trecho
END ITEM FIELDS

FIELD year TYPE TEXT
    SCOPE SOURCE
    DESCRIPTION Year of the edition
    GUIDELINES
        From the title page of the copy that was coded.
    END GUIDELINES
END FIELD

FIELD trecho TYPE QUOTATION
    SCOPE ITEM
    DESCRIPTION Excerpt of the source
    GUIDELINES
        Copy the words literally.
    END GUIDELINES
END FIELD
"""

SYNP = """PROJECT gate
TEMPLATE "t.synt"
INCLUDE BIBLIOGRAPHY "refs.bib"
INCLUDE ANNOTATIONS "anot"
END PROJECT
"""

ANNOTATION = """SOURCE @s1
END SOURCE

ITEM @s1
    trecho: O terreno é cedido.
END ITEM
"""


def _project(tmp_path: Path, bib: str, annotated: bool = True) -> Path:
    (tmp_path / "t.synt").write_text(TEMPLATE, encoding="utf-8")
    (tmp_path / "refs.bib").write_text(bib, encoding="utf-8")
    (tmp_path / "anot").mkdir()
    if annotated:
        (tmp_path / "anot" / "s1.syn").write_text(ANNOTATION, encoding="utf-8")
    synp = tmp_path / "gate.synp"
    synp.write_text(SYNP, encoding="utf-8")
    return synp


def _check(synp: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, str(SCRIPTS / "sk.py"), "check", str(synp)],
                          capture_output=True, text=True, encoding="utf-8", env=env, check=False)


def test_compiler_error_makes_check_not_ok(tmp_path):
    synp = _project(tmp_path, "@misc{s1,\n  title = {Fonte},\n  note = {Year to be checked}\n}\n")
    assert check_template(synp)["validation"]["errors"] >= 1
    r = _check(synp)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "COMPILER ERROR" in r.stdout
    assert "\nNOT OK\n" in r.stdout


def test_clean_project_is_ok(tmp_path):
    synp = _project(tmp_path, "@misc{s1,\n  title = {Fonte},\n  year = {2019}\n}\n")
    r = _check(synp)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "COMPILER ERROR" not in r.stdout
