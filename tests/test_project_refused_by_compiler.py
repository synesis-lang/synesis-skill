"""A project the compiler refuses is refused by `sk.py code`, with the coder's error code.

synesis-coder 0.16.0 reads the project with the compiler (`synesis.read_project`, synesis 0.17.0):
a missing INCLUDE stops the run (C020) instead of coding against a partial project. The run is
recorded as failed, with the code in the manifest.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import synesis

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "skills" / "synesis" / "scripts"))

from sklib import runs  # noqa: E402

pytest.importorskip("synesis_coder.errors", reason="synesis-coder without structured errors")
pytestmark = pytest.mark.skipif(not hasattr(synesis, "read_project"), reason="synesis older than 0.17.0")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_codebook_reaches_coder import _project  # noqa: E402


def test_missing_include_fails_the_run_with_c020(tmp_path):
    synp = _project(tmp_path)
    synp.write_text(synp.read_text(encoding="utf-8").replace(
        "END PROJECT", 'INCLUDE ONTOLOGY "missing.syno"\nEND PROJECT'), encoding="utf-8")
    assert not synesis.SynesisCompiler(synp).compile().success
    m = runs.code(synp, "handoff", "abstract", "alpha2020", model="test")
    assert m["status"] == "failed"
    assert m["error_code"] == "C020"
    assert "missing.syno" in m["error"]
