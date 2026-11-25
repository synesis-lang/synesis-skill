# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Handoff request identity and byte-identical reconstruction of the proof project."""

import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "skills" / "synesis" / "scripts"))

from sklib.handoff import _Queue, request_id  # noqa: E402

MSGS = [{"role": "system", "content": "S"}, {"role": "user", "content": "U"}]


def test_request_id_is_stable_and_sensitive():
    a = request_id("json", MSGS, {"type": "object"}, False)
    assert a == request_id("json", [dict(m) for m in MSGS], {"type": "object"}, False)
    assert a != request_id("json", MSGS, {"type": "object"}, True)
    assert a != request_id("text", MSGS, None, False)
    changed = [MSGS[0], {"role": "user", "content": "U2"}]
    assert a != request_id("json", changed, {"type": "object"}, False)


def test_queue_writes_request_and_reads_response(tmp_path):
    q = _Queue(tmp_path)
    rid, text = q.lookup("json", MSGS, None, False)
    assert text is None
    q.write_request(rid, "json", MSGS, None, False)
    md = (tmp_path / "requests" / f"{rid}.md").read_text(encoding="utf-8")
    assert f"responses/{rid}.txt" in md and str(tmp_path) not in md  # relative path only
    (tmp_path / "responses" / f"{rid}.txt").write_text("{}", encoding="utf-8")
    assert q.lookup("json", MSGS, None, False) == (rid, "{}")


@pytest.mark.skipif(not (ROOT / "proof" / "prova" / "runs").exists(), reason="proof not run")
def test_rebuild_is_byte_identical_from_another_folder(tmp_path):
    pytest.importorskip("synesis")
    from sklib.dashboard import rebuild

    src = ROOT / "proof" / "prova"
    ignore = shutil.ignore_patterns("dashboard", "saida", "__pycache__")
    a, b = tmp_path / "a" / "prova", tmp_path / "elsewhere" / "deeper" / "prova"
    shutil.copytree(src, a, ignore=ignore)
    shutil.copytree(src, b, ignore=ignore)
    ha = rebuild(a / "prova.synp", tmp_path / "out_a")
    hb = rebuild(b / "prova.synp", tmp_path / "out_b")
    assert ha == hb
    html = (tmp_path / "out_a" / "dashboard.html").read_text(encoding="utf-8")
    assert str(tmp_path) not in html
