# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Where the texts go: the assistant's model and the coder's model, shown before a pilot.

Two separate settings decide it. The agent's model is set in the agent (OpenCode's settings, or
Claude in Claude Code); the coder's model is set in the project's `.env`. Choosing a local model in
OpenCode does not make the coder local, and a variable inherited from the computer could point the
coder elsewhere. `sk.py where` shows both, with where each value came from. It never prints a key or
a password, only whether one is set, and shows addresses without user, password, query or fragment.

The coder's destination follows the coder's own rules (synesis_coder.llm_client): the backend comes
first. `openai` sends to SYNESIS_CODER_API_URL (default http://localhost:11434); any other value, or
none, uses the Anthropic API (api.anthropic.com, or ANTHROPIC_BASE_URL), and SYNESIS_CODER_API_URL
is then ignored. The agent's side is only what the settings files say: OpenCode has several layers
(project settings, the model picked in the session), so anything this cannot read is "not confirmed".
"""
import ipaddress
import json
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

CODER_KEYS = ("SYNESIS_CODER_BACKEND", "SYNESIS_CODER_API_URL", "SYNESIS_CODER_MODEL",
              "SYNESIS_CODER_REASONING_EFFORT", "SYNESIS_CODER_LANGUAGE", "ANTHROPIC_BASE_URL")
SECRET_KEYS = ("SYNESIS_CODER_API_KEY", "ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY")
URL_KEYS = ("SYNESIS_CODER_API_URL", "ANTHROPIC_BASE_URL")
DEFAULT_BACKEND = "anthropic"
DEFAULT_OPENAI_URL = "http://localhost:11434"
ANTHROPIC_URL = "https://api.anthropic.com"
# Settings that send part of the work to another model; only their names are shown.
OTHER_ROUTES = ("SYNESIS_CODER_CRITIQUE_", "SYNESIS_CODER_PHASE_")
# Providers OpenCode brings built in; they answer from the provider's servers on the internet.
BUILTIN_CLOUD = {"anthropic", "openai", "openrouter", "google", "opencode", "github-copilot",
                 "groq", "mistral", "deepseek", "xai", "azure", "amazon-bedrock", "vertex"}


def safe_url(url: Optional[str]) -> str:
    """scheme://host[:port]: no user, password, path, query or fragment."""
    if not url:
        return ""
    p = urlparse(url if "://" in url else "http://" + url)
    host = p.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    try:
        port = f":{p.port}" if p.port else ""
    except ValueError:
        port = ""
    return f"{p.scheme}://{host}{port}" if host else ""


def place(url: Optional[str]) -> str:
    """'this computer', 'local network', 'internet' or 'unknown', from an address."""
    if not url:
        return "unknown"
    host = urlparse(url if "://" in url else "http://" + url).hostname or ""
    if not host:
        return "unknown"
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


def _settings_source(synp: Path, env_file: Optional[Path]) -> Tuple[Dict[str, str], bool, str]:
    """(declared values, declared wins over inherited, label): the same order `sk.py code` uses."""
    from dotenv import dotenv_values, find_dotenv

    def read(p) -> Dict[str, str]:
        return {k: v for k, v in dotenv_values(p).items() if v is not None}

    if env_file is not None:
        return read(env_file), True, "settings file (--env-file)"
    local = Path(synp).resolve().parent / ".env"
    if local.exists():
        return read(local), True, ".env (project)"
    found = find_dotenv(usecwd=True)
    if found:
        return read(found), False, ".env found from the working directory"
    return {}, False, ""


def coder(synp: Path, env_file: Optional[Path] = None) -> Dict[str, object]:
    """The coder's effective settings and destination, with the precedence `sk.py code` uses."""
    declared, wins, label = _settings_source(synp, env_file)
    rows: Dict[str, Tuple[str, str]] = {}

    def value(key: str) -> Optional[str]:
        inherited = os.environ.get(key)
        if key in declared and (wins or inherited is None):
            return declared[key]
        return inherited

    for key in CODER_KEYS:
        inherited = os.environ.get(key)
        if key in declared and (wins or inherited is None):
            note = " (an inherited value was replaced)" if inherited not in (None, declared[key]) else ""
            rows[key] = (declared[key], label + note)
        elif inherited is not None:
            note = f" (wins over the {label})" if key in declared else ""
            rows[key] = (inherited, "inherited from the computer" + note)
        else:
            rows[key] = ("", "not set")
    keys = {k: ("set" if value(k) else "not set") for k in SECRET_KEYS}

    backend = (rows["SYNESIS_CODER_BACKEND"][0] or DEFAULT_BACKEND).strip().lower()
    ignored: List[str] = []
    if backend == "openai":
        url = rows["SYNESIS_CODER_API_URL"][0] or DEFAULT_OPENAI_URL
        how = "openai-compatible server"
    else:
        url = rows["ANTHROPIC_BASE_URL"][0] or ANTHROPIC_URL
        how = "Anthropic API" if backend == "anthropic" else f"Anthropic API (backend {backend!r} is not 'openai')"
        if rows["SYNESIS_CODER_API_URL"][0]:
            ignored.append("SYNESIS_CODER_API_URL")
    names = set(declared) | set(os.environ)
    others = sorted(n for n in names if n.startswith(OTHER_ROUTES) and value(n))
    return {"settings": rows, "keys": keys, "backend": backend, "how": how, "url": url,
            "place": place(url), "ignored": ignored, "other_routes": others}


def _read_settings(path: Path) -> Optional[dict]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    text = re.sub(r'("(?:[^"\\]|\\.)*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or "", text, flags=re.S)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _settings_files(project_dir: Optional[Path]) -> List[Path]:
    files: List[Path] = []
    cfg_dir = Path(os.environ.get("OPENCODE_CONFIG_DIR") or Path.home() / ".config" / "opencode")
    files += [cfg_dir / "opencode.json", cfg_dir / "opencode.jsonc"]
    if os.environ.get("OPENCODE_CONFIG"):
        files.append(Path(os.environ["OPENCODE_CONFIG"]))
    if project_dir is not None:
        for d in (project_dir, project_dir / ".opencode"):
            files += [d / "opencode.json", d / "opencode.jsonc"]
    return [f for f in files if f.is_file()]


def _provider_base(cfg: dict, provider: str) -> Optional[str]:
    """baseURL of a provider in either settings shape (`provider.X.options` or `providers.X.settings`)."""
    for section in ("provider", "providers"):
        entries = cfg.get(section)
        if isinstance(entries, list):
            entries = {str(e.get("id") or e.get("name")): e for e in entries if isinstance(e, dict)}
        entry = (entries or {}).get(provider) if isinstance(entries, dict) else None
        if not isinstance(entry, dict):
            continue
        for holder in (entry.get("options"), entry.get("settings"), entry):
            if isinstance(holder, dict):
                base = holder.get("baseURL") or holder.get("baseUrl") or holder.get("base_url")
                if base:
                    return str(base)
    return None


def agent(project_dir: Optional[Path] = None) -> Tuple[str, str, str, List[str]]:
    """(who, model, place, files read) of the assistant's model, as far as the settings files say."""
    if os.environ.get("CLAUDECODE"):
        return "Claude Code", "Claude", "internet (Anthropic)", []
    files = _settings_files(project_dir)
    model, base = None, None
    for f in files:  # later files win, as in OpenCode (global, then project)
        cfg = _read_settings(f)
        if not cfg:
            continue
        model = cfg.get("model") or model
    if model:
        provider = str(model).split("/", 1)[0]
        for f in files:
            cfg = _read_settings(f) or {}
            base = _provider_base(cfg, provider) or base
    shown = [str(f) for f in files]
    if not model:
        return "OpenCode", "not found in the settings (chosen inside OpenCode)", "not confirmed", shown
    if base:
        return "OpenCode", str(model), f"{place(base)} ({urlparse(base).hostname})", shown
    if provider.lower() in BUILTIN_CLOUD:
        return "OpenCode", str(model), "internet (a provider built into OpenCode)", shown
    return "OpenCode", str(model), "not confirmed (no address found for this provider)", shown


def report(synp: Path, env_file: Optional[Path] = None) -> str:
    synp = Path(synp).resolve()
    who, model, where, files = agent(synp.parent)
    c = coder(synp, env_file)
    s = c["settings"]
    lines = [
        "ASSISTANT (reads what you open in the conversation)",
        f"  agent        {who}",
        f"  model        {model}" + ("  (found in the settings)" if who == "OpenCode" and files else ""),
        f"  runs on      {where}",
    ]
    if who == "OpenCode":
        lines.append("  confirm      the model picked in the OpenCode session can differ from the settings")
    lines += ["", "CODER (receives the source texts when coding with --backend api)"]
    for key in CODER_KEYS:
        value, source = s[key]
        shown = safe_url(value) if key in URL_KEYS else value
        label = "anth_url" if key == "ANTHROPIC_BASE_URL" else \
            key.replace("SYNESIS_CODER_", "").lower().replace("_effort", "")
        lines.append(f"  {label:<12} {shown or '-':<34} {source}")
    lines.append(f"  sends to     {c['how']}")
    lines.append(f"  runs on      {c['place']} ({urlparse(str(c['url'])).hostname})")
    for key in c["ignored"]:
        lines.append(f"  note         {key} is set but this backend does not use it")
    if c["other_routes"]:
        lines.append("  also set     " + ", ".join(c["other_routes"])
                     + " (part of the work may go to another model: not confirmed here)")
    lines.append("  keys         " + ", ".join(f"{k} {v}" for k, v in c["keys"].items()))
    lines.append("")
    lines.append("With --backend handoff (Claude Code only) the assistant's own model codes the texts.")
    lines.append("Only the researcher can confirm that a 'local network' server is one they control.")
    return "\n".join(lines)
