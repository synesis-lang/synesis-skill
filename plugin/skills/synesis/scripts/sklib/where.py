# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Where the texts go: the assistant's model and the coder's model, shown before a pilot.

Two separate settings decide it. The agent's model is set in the agent (OpenCode's settings, or
Claude in Claude Code); the coder's model is set in the project's `.env`. Choosing a local model in
OpenCode does not make the coder local, and a variable inherited from the computer could point the
coder elsewhere. `sk.py where` shows both, with where each value came from. It never prints a key or
a password, only whether one is set.
"""
import ipaddress
import json
import os
import re
from pathlib import Path
from typing import Dict, Optional, Tuple
from urllib.parse import urlparse

CODER_KEYS = ("SYNESIS_CODER_BACKEND", "SYNESIS_CODER_API_URL", "SYNESIS_CODER_MODEL",
              "SYNESIS_CODER_REASONING_EFFORT", "SYNESIS_CODER_LANGUAGE")
SECRET_KEYS = ("SYNESIS_CODER_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY")
CLOUD_BACKENDS = {"anthropic": "api.anthropic.com", "openrouter": "openrouter.ai"}


def place(url: Optional[str]) -> str:
    """'this computer', 'local network', 'internet' or 'unknown', from an address."""
    if not url:
        return "unknown"
    host = urlparse(url if "://" in url else "http://" + url).hostname or ""
    if host in ("localhost",) or host.endswith(".local"):
        return "this computer" if host == "localhost" else "local network"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return "internet"
    if ip.is_loopback:
        return "this computer"
    if ip.is_private or ip.is_link_local:
        return "local network"
    return "internet"


def coder(synp: Path) -> Dict[str, object]:
    """The coder's effective settings, with the same precedence `sk.py code` uses."""
    from dotenv import dotenv_values

    env_file = Path(synp).resolve().parent / ".env"
    declared = {k: v for k, v in (dotenv_values(env_file) if env_file.exists() else {}).items() if v is not None}
    rows = {}
    for key in CODER_KEYS:
        inherited = os.environ.get(key)
        if key in declared:
            note = " (an inherited value was replaced)" if inherited not in (None, declared[key]) else ""
            rows[key] = (declared[key], ".env (project)" + note)
        elif inherited is not None:
            rows[key] = (inherited, "inherited from the computer")
        else:
            rows[key] = ("", "not set")
    keys = {k: ("set" if (k in declared or os.environ.get(k)) else "not set") for k in SECRET_KEYS}
    backend = (rows["SYNESIS_CODER_BACKEND"][0] or "").lower()
    url = rows["SYNESIS_CODER_API_URL"][0] or ("https://" + CLOUD_BACKENDS[backend] if backend in CLOUD_BACKENDS else "")
    if backend == "ollama" and not url:
        url = "http://localhost:11434"
    return {"settings": rows, "keys": keys, "url": url, "place": place(url) if url else "unknown"}


def _read_settings(path: Path) -> Optional[dict]:
    try:
        text = path.read_text(encoding="utf-8")
        return json.loads(re.sub(r"(?m)^\s*//.*$", "", text))
    except Exception:
        return None


def agent() -> Tuple[str, str, str]:
    """(who, model, place) of the assistant's own model, as far as the settings tell."""
    if os.environ.get("CLAUDECODE"):
        return "Claude Code", "Claude", "internet (Anthropic)"
    cfg_dir = Path(os.environ.get("OPENCODE_CONFIG_DIR") or Path.home() / ".config" / "opencode")
    merged: dict = {}
    for name in ("opencode.jsonc", "opencode.json"):
        data = _read_settings(cfg_dir / name)
        if data:
            providers = {**merged.get("provider", {}), **data.get("provider", {})}
            merged.update(data)
            merged["provider"] = providers
    model = merged.get("model")
    if not model:
        return "OpenCode", "not set in the settings (chosen inside OpenCode)", "unknown"
    provider = str(model).split("/", 1)[0]
    base = (((merged.get("provider") or {}).get(provider) or {}).get("options") or {}).get("baseURL")
    if base:
        return "OpenCode", str(model), f"{place(base)} ({urlparse(base).hostname})"
    return "OpenCode", str(model), "internet (a provider built into OpenCode)"


def report(synp: Path) -> str:
    who, model, where = agent()
    c = coder(synp)
    s = c["settings"]
    lines = [
        "ASSISTANT (reads what you open in the conversation)",
        f"  agent        {who}",
        f"  model        {model}",
        f"  runs on      {where}",
        "",
        "CODER (receives the source texts when coding)",
    ]
    for key in CODER_KEYS:
        value, source = s[key]
        shown = value
        if key == "SYNESIS_CODER_API_URL" and value:
            shown = urlparse(value).scheme + "://" + (urlparse(value).netloc or value)
        lines.append(f"  {key.replace('SYNESIS_CODER_', '').lower().replace('_effort', ''):<12} {shown or '-':<34} {source}")
    lines.append(f"  runs on      {c['place']}" + (f" ({urlparse(str(c['url'])).hostname})" if c["url"] else ""))
    lines.append("  keys         " + ", ".join(f"{k} {v}" for k, v in c["keys"].items()))
    lines.append("")
    lines.append("Only the researcher can confirm that a 'local network' server is one they control.")
    return "\n".join(lines)
