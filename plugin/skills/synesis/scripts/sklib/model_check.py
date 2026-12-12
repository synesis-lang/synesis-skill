# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Can this OpenAI-compatible server work as the assistant and as the coder? (`sk.py check-model`)

Listing models at /v1/models only shows the server is up. The assistant needs tool calls (to read
files and run approved commands) and the coder needs answers that follow a JSON schema. llama.cpp,
for example, handles tool calls through the model's chat template, which may need extra settings.
Four small requests with fictitious content, nothing from a project:

1. models      the server lists the model;
2. chat        it answers a plain message;
3. tools       it calls a tool with the right arguments (read a fictitious file);
4. json        it returns an object that follows a JSON schema (a fictitious extraction).
"""
import json
import time
import urllib.request
from typing import Dict, List, Optional, Tuple


def _post(base: str, path: str, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(base + path, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - researcher's own server
        return json.loads(r.read().decode("utf-8"))


def _get(base: str, path: str, timeout: float) -> dict:
    with urllib.request.urlopen(base + path, timeout=timeout) as r:  # noqa: S310
        return json.loads(r.read().decode("utf-8"))


def follows(data, schema: dict) -> bool:
    """Does `data` follow this small JSON schema (object, array, string; required; no extra keys)?

    Enough for the fictitious extraction above, without a new dependency."""
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(data, dict):
            return False
        props = schema.get("properties", {})
        if any(k not in data for k in schema.get("required", [])):
            return False
        if schema.get("additionalProperties") is False and set(data) - set(props):
            return False
        return all(follows(v, props[k]) for k, v in data.items() if k in props)
    if kind == "array":
        return isinstance(data, list) and all(follows(v, schema.get("items", {})) for v in data)
    if kind == "string":
        return isinstance(data, str)
    return True


def run(url: str, model: Optional[str] = None, timeout: float = 120) -> List[Tuple[str, bool, str]]:
    base = url.rstrip("/")
    base = base[:-3] if base.endswith("/v1") else base
    results: List[Tuple[str, bool, str]] = []

    def step(name, fn):
        t0 = time.monotonic()
        try:
            ok, detail = fn()
        except Exception as exc:  # noqa: BLE001 - every failure is a result, not a crash
            ok, detail = False, f"{type(exc).__name__}: {exc}"[:200]
        results.append((name, ok, f"{detail} ({time.monotonic() - t0:.1f} s)"))
        return ok

    ids: List[str] = []

    def models():
        data = _get(base, "/v1/models", timeout)
        ids.extend(m.get("id") for m in data.get("data", []))
        if model and model not in ids:
            return False, f"model {model!r} not listed; the server lists {ids}"
        return bool(ids), ", ".join(ids) or "no model listed"

    if not step("models", models):
        return results
    use = model or ids[0]

    def chat():
        r = _post(base, "/v1/chat/completions", {"model": use, "max_tokens": 600, "messages": [
            {"role": "user", "content": "Reply with the single word: ready"}]}, timeout)
        text = (r["choices"][0]["message"].get("content") or "").strip()
        return bool(text), repr(text[:40])

    def tools():
        r = _post(base, "/v1/chat/completions", {"model": use, "max_tokens": 1500, "messages": [
            {"role": "user", "content": "Use the read_file tool to read the file notas_ficticias.txt."}],
            "tools": [{"type": "function", "function": {
                "name": "read_file", "description": "Read a text file",
                "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                               "required": ["path"]}}}]}, timeout)
        calls = r["choices"][0]["message"].get("tool_calls") or []
        if not calls:
            return False, "no tool call in the answer (tool calling may need the chat template enabled)"
        fn = calls[0].get("function", {})
        args = json.loads(fn.get("arguments") or "{}")
        ok = fn.get("name") == "read_file" and isinstance(args, dict) \
            and str(args.get("path", "")).strip() == "notas_ficticias.txt"
        return ok, f"{fn.get('name')}({args})"

    def structured():
        schema = {"type": "object", "additionalProperties": False, "required": ["trecho", "codigos"],
                  "properties": {"trecho": {"type": "string"},
                                 "codigos": {"type": "array", "items": {"type": "string"}}}}
        r = _post(base, "/v1/chat/completions", {"model": use, "max_tokens": 1500, "messages": [
            {"role": "user", "content": "From this fictitious sentence, return the excerpt and one or two "
                                        "snake_case codes: 'Sem água encanada, a horta quase acabou.'"}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "extraction", "strict": True, "schema": schema}}}, timeout)
        data = json.loads(r["choices"][0]["message"].get("content") or "")
        return follows(data, schema), json.dumps(data, ensure_ascii=False)[:120]

    step("chat", chat)
    step("tools", tools)
    step("json", structured)
    return results


def summary(results: List[Tuple[str, bool, str]]) -> Dict[str, object]:
    return {"ok": all(ok for _, ok, _ in results) and len(results) == 4,
            "failed": [n for n, ok, _ in results if not ok]}
