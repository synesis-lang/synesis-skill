# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""The correction (fix) of the injected clients works with synesis-coder 0.15 and with a newer coder.

synesis-coder 0.16.0 passes the messages of the generation (the source text) to the free-text
correction, as `generation_messages=`. A client with a fixed signature would break every handoff
run on the first correction (TypeError), so the clients accept it, and any further keyword.
"""

import asyncio
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin" / "skills" / "synesis" / "scripts"))

from sklib.handoff import PendingRequest  # noqa: E402

pytest.importorskip("synesis_coder")
from synesis_coder.llm_client import LLMClient  # noqa: E402

GEN = [{"role": "system", "content": "SYS"},
       {"role": "user", "content": "SOURCE TEXT: the community was consulted."}]


def _newer_build_fix_messages(previous_output, errors, system=None, generation_messages=None):
    """Stand-in for the 0.16 builder: the generation messages come first, then the request."""
    msgs = [dict(m) for m in (generation_messages or [])]
    if not msgs and system:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": f"FIX:\n{previous_output}\nERRORS:\n{errors}"})
    return msgs


def _request_text(tmp_path):
    files = sorted((tmp_path / "requests").glob("*.json"))
    assert len(files) == 1
    return files[0].read_text(encoding="utf-8")


def test_handoff_fix_accepts_unknown_keywords_with_current_coder(tmp_path):
    from sklib.handoff import make_handoff_client

    cls, queue = make_handoff_client(tmp_path, "m")
    with pytest.raises(PendingRequest):
        cls().fix("ITEM @a\nEND ITEM", "E001", system="SYS", some_future_option=True)
    assert len(queue.pending) == 1


def test_handoff_fix_carries_generation_messages(tmp_path, monkeypatch):
    from sklib.handoff import make_handoff_client

    monkeypatch.setattr(LLMClient, "_build_fix_messages", staticmethod(_newer_build_fix_messages))
    cls, queue = make_handoff_client(tmp_path, "m")
    with pytest.raises(PendingRequest):
        cls().fix("ITEM @a\nEND ITEM", "E001", system="SYS", generation_messages=GEN)
    assert "the community was consulted" in _request_text(tmp_path)

    rid = next(iter(queue.pending))
    (tmp_path / "responses" / f"{rid}.txt").write_text("corrected", encoding="utf-8")
    again = cls().fix("ITEM @a\nEND ITEM", "E001", system="SYS", generation_messages=GEN)
    assert again == "corrected"


def test_handoff_fix_async_carries_generation_messages(tmp_path, monkeypatch):
    from sklib.handoff import make_handoff_client

    monkeypatch.setattr(LLMClient, "_build_fix_messages", staticmethod(_newer_build_fix_messages))
    cls, _queue = make_handoff_client(tmp_path, "m")
    with pytest.raises(PendingRequest):
        asyncio.run(cls().fix_async("ITEM @a\nEND ITEM", "E001", context=(0, 1), system="SYS",
                                    generation_messages=GEN))
    assert "the community was consulted" in _request_text(tmp_path)


def test_handoff_asks_a_pending_correction_only_once(tmp_path):
    """The coder falls back to a free-text correction when the JSON one raises: one request, not two."""
    from sklib.handoff import make_handoff_client

    cls, queue = make_handoff_client(tmp_path, "m")

    async def coder_like():
        client = cls()
        for schema in ({"type": "object"}, None):
            with pytest.raises(PendingRequest):
                await client.fix_async("ITEM @a\nEND ITEM", "E001", system="SYS", schema=schema)

    asyncio.run(coder_like())
    assert len(queue.pending) == 1
    assert len(list((tmp_path / "requests").glob("*.json"))) == 1


def _recording_instance(tmp_path):
    from sklib.handoff import make_recording_client

    cls, queue = make_recording_client(tmp_path)
    return object.__new__(cls), queue  # no API key needed: the real call is replaced below


def test_recording_fix_does_not_send_new_keyword_to_current_coder(tmp_path, monkeypatch):
    seen = {}

    def fake_fix(self, previous_output, errors, temperature=0.2, max_tokens=16000, system=None, schema=None):
        seen["called"] = True
        return "ok"

    monkeypatch.setattr(LLMClient, "fix", fake_fix)
    client, _queue = _recording_instance(tmp_path)
    assert client.fix("ITEM @a\nEND ITEM", "E001", system="SYS") == "ok"
    assert seen == {"called": True}


def test_recording_fix_forwards_generation_messages(tmp_path, monkeypatch):
    seen = {}

    def fake_fix(self, previous_output, errors, temperature=0.2, max_tokens=16000, system=None, schema=None,
                 generation_messages=None):
        seen["gen"] = generation_messages
        return "ok"

    monkeypatch.setattr(LLMClient, "fix", fake_fix)
    monkeypatch.setattr(LLMClient, "_build_fix_messages", staticmethod(_newer_build_fix_messages))
    client, _queue = _recording_instance(tmp_path)
    assert client.fix("ITEM @a\nEND ITEM", "E001", system="SYS", generation_messages=GEN) == "ok"
    assert seen["gen"] == GEN
    recorded = [json.loads(p.read_text(encoding="utf-8")) for p in (tmp_path / "requests").glob("*.json")]
    assert any("the community was consulted" in json.dumps(r) for r in recorded)
