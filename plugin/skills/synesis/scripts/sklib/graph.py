# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Access to a project's graph database (MCP) in OpenCode, from the project's own .mcpb file.

A Synesis project that offers graph access distributes one `.mcpb` file (the MCP bundle format
Claude Desktop installs with a double-click). Its `manifest.json` says how to start the server
(`server.mcp_config`), which fields the user fills (`user_config`) and which are secret
(`sensitive: true`). This module does for OpenCode what Claude Desktop does for that file:

- `add`: unpacks it in `<config>/mcp/<name>/`, asks the fields in a window of the operating system
  (never in the chat: the agent only sees names), and writes `mcp.<name>` in `<config>/opencode.json`.
  OpenCode merges that file with the researcher's `opencode.jsonc`, which is never touched.
- Secret fields never go to a file: they go to the system's credential store (Windows Credential
  Manager, macOS Keychain, Linux Secret Service) and the settings refer to them as
  `{env:SYNESIS_MCP_<NAME>_<FIELD>}`. `desktop` reads them from the store and starts OpenCode
  Desktop with them in its environment only.
- `remove` deletes the entry, the unpacked files and the secrets; `list` shows names only.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Callable, Dict, List, Optional

SERVICE = "synesis-mcp"
ENV_PREFIX = "SYNESIS_MCP_"
ENV_REF = re.compile(r"\{env:(" + ENV_PREFIX + r"[A-Z0-9_]+)\}")


def config_dir(override: Optional[str] = None) -> Path:
    if override:
        return Path(override)
    if os.environ.get("OPENCODE_CONFIG_DIR"):
        return Path(os.environ["OPENCODE_CONFIG_DIR"])
    return Path.home() / ".config" / "opencode"


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if not s:
        raise SystemExit("error: the .mcpb manifest has no usable name")
    return s


def env_name(server: str, field: str) -> str:
    return ENV_PREFIX + re.sub(r"[^A-Z0-9]+", "_", f"{server}_{field}".upper()).strip("_")


# ------------------------------------------------------------------ credential store
class Store:
    """The operating system's credential store. Secrets never pass through files or argv logs."""

    def set(self, key: str, secret: str) -> None:
        if sys.platform == "win32":
            _win_write(key, secret)
        elif sys.platform == "darwin":
            subprocess.run(["security", "add-generic-password", "-U", "-s", SERVICE, "-a", key, "-w", secret],
                           check=True, capture_output=True)
        else:
            subprocess.run(["secret-tool", "store", "--label", f"Synesis {key}", "service", SERVICE, "account", key],
                           input=secret.encode("utf-8"), check=True, capture_output=True)

    def get(self, key: str) -> Optional[str]:
        try:
            if sys.platform == "win32":
                return _win_read(key)
            cmd = (["security", "find-generic-password", "-s", SERVICE, "-a", key, "-w"] if sys.platform == "darwin"
                   else ["secret-tool", "lookup", "service", SERVICE, "account", key])
            r = subprocess.run(cmd, capture_output=True, text=True)
            return r.stdout.rstrip("\n") if r.returncode == 0 else None
        except Exception:
            return None

    def delete(self, key: str) -> None:
        try:
            if sys.platform == "win32":
                _win_delete(key)
            elif sys.platform == "darwin":
                subprocess.run(["security", "delete-generic-password", "-s", SERVICE, "-a", key], capture_output=True)
            else:
                subprocess.run(["secret-tool", "clear", "service", SERVICE, "account", key], capture_output=True)
        except Exception:
            pass


def _win_api():
    import ctypes
    from ctypes import wintypes

    class CREDENTIAL(ctypes.Structure):
        _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                    ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
                    ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_char)),
                    ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
                    ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]

    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    adv.CredWriteW.argtypes = [ctypes.POINTER(CREDENTIAL), wintypes.DWORD]
    adv.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(CREDENTIAL))]
    adv.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    adv.CredFree.argtypes = [ctypes.c_void_p]
    return ctypes, CREDENTIAL, adv


def _target(key: str) -> str:
    return f"{SERVICE}:{key}"


def _win_write(key: str, secret: str) -> None:
    ctypes, CREDENTIAL, adv = _win_api()
    blob = secret.encode("utf-16-le")
    buf = ctypes.create_string_buffer(blob, len(blob))
    cred = CREDENTIAL(Type=1, TargetName=_target(key), CredentialBlobSize=len(blob),
                      CredentialBlob=ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)), Persist=2,
                      UserName=key)  # CRED_TYPE_GENERIC, CRED_PERSIST_LOCAL_MACHINE
    if not adv.CredWriteW(ctypes.byref(cred), 0):
        raise OSError(ctypes.get_last_error(), "could not save the secret in Windows Credential Manager")


def _win_read(key: str) -> Optional[str]:
    ctypes, CREDENTIAL, adv = _win_api()
    p = ctypes.POINTER(CREDENTIAL)()
    if not adv.CredReadW(_target(key), 1, 0, ctypes.byref(p)):
        return None
    try:
        c = p.contents
        return ctypes.string_at(c.CredentialBlob, c.CredentialBlobSize).decode("utf-16-le")
    finally:
        adv.CredFree(p)


def _win_delete(key: str) -> None:
    _, _, adv = _win_api()
    adv.CredDeleteW(_target(key), 1, 0)


# ------------------------------------------------------------------ the researcher's answers
def ask_window(title: str, fields: List[Dict]) -> Optional[Dict[str, str]]:
    """One window with every field (secret ones masked). None if the researcher cancels."""
    import tkinter as tk

    root = tk.Tk()
    root.title(title)
    root.attributes("-topmost", True)
    entries, result = {}, {}
    for i, f in enumerate(fields):
        tk.Label(root, text=f["title"], anchor="w").grid(row=2 * i, column=0, sticky="w", padx=12, pady=(10, 0))
        if f.get("description"):
            tk.Label(root, text=f["description"], fg="#555", anchor="w", wraplength=420, justify="left").grid(
                row=2 * i + 1, column=0, sticky="w", padx=12)
        e = tk.Entry(root, width=48, show="*" if f["sensitive"] else "")
        e.insert(0, f.get("default", ""))
        e.grid(row=2 * i, column=1, rowspan=2, padx=12, pady=6)
        entries[f["key"]] = e

    def ok() -> None:
        result.update({k: e.get() for k, e in entries.items()})
        root.destroy()

    row = 2 * len(fields)
    tk.Button(root, text="Cancel", command=root.destroy).grid(row=row, column=0, sticky="w", padx=12, pady=12)
    tk.Button(root, text="Save", command=ok).grid(row=row, column=1, sticky="e", padx=12, pady=12)
    root.mainloop()
    return result or None


# ------------------------------------------------------------------ settings file
def _settings_path(cfg: Path) -> Path:
    return cfg / "opencode.json"


def _load(cfg: Path) -> Dict:
    p = _settings_path(cfg)
    if not p.exists():
        return {"$schema": "https://opencode.ai/config.json"}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"error: {p} is not plain JSON ({e}); fix it or move it away, then try again")


def _save(cfg: Path, data: Dict) -> None:
    cfg.mkdir(parents=True, exist_ok=True)
    _settings_path(cfg).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _expand(value: str, dirname: Path, answers: Dict[str, str], secret_env: Dict[str, str]) -> str:
    def repl(m: "re.Match") -> str:
        name = m.group(1)
        if name == "__dirname":
            return dirname.as_posix()
        if name in ("HOME",):
            return Path.home().as_posix()
        if name == "pathSeparator" or name == "/":
            return os.sep
        if name.startswith("user_config."):
            key = name.split(".", 1)[1]
            if key in secret_env:
                return "{env:" + secret_env[key] + "}"
            return answers.get(key, "")
        return m.group(0)

    return re.sub(r"\$\{([^}]+)\}", repl, value)


# ------------------------------------------------------------------ commands
def add(mcpb: Path, cfg: Path, store: Store = None, ask: Callable = ask_window) -> Dict[str, str]:
    store = store or Store()
    with zipfile.ZipFile(mcpb) as z:
        manifest = json.loads(z.read("manifest.json").decode("utf-8"))
        name = slug(manifest.get("name", mcpb.stem))
        server = manifest.get("server", {})
        conf = server.get("mcp_config") or {}
        if not conf.get("command"):
            raise SystemExit("error: the .mcpb manifest has no server.mcp_config.command")
        user_config = manifest.get("user_config") or {}
        fields = [{"key": k, "title": v.get("title", k), "description": v.get("description", ""),
                   "sensitive": bool(v.get("sensitive")), "default": str(v.get("default", "") or ""),
                   "required": bool(v.get("required"))} for k, v in user_config.items()]
        answers = {}
        if fields:
            answers = ask(f"Synesis: access to {manifest.get('display_name') or name}", fields)
            if answers is None:
                raise SystemExit("cancelled: nothing was changed")
            missing = [f["title"] for f in fields if f["required"] and not answers.get(f["key"])]
            if missing:
                raise SystemExit("error: required field(s) left empty: " + ", ".join(missing))
        dest = cfg / "mcp" / name
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        z.extractall(dest)

    secret_env = {}
    for f in fields:
        if f["sensitive"] and answers.get(f["key"]):
            var = env_name(name, f["key"])
            store.set(var, answers[f["key"]])
            secret_env[f["key"]] = var

    command = [_expand(conf["command"], dest, answers, secret_env)]
    command += [_expand(str(a), dest, answers, secret_env) for a in conf.get("args", [])]
    environment = {k: _expand(str(v), dest, answers, secret_env) for k, v in (conf.get("env") or {}).items()}
    entry = {"type": "local", "command": command, "enabled": True}
    if environment:
        entry["environment"] = environment
    data = _load(cfg)
    data.setdefault("mcp", {})[name] = entry
    _save(cfg, data)

    needs = server.get("type")
    runtime = {"node": "node", "python": "python"}.get(needs or "", None)
    return {"name": name, "settings": str(_settings_path(cfg)), "secrets": str(len(secret_env)),
            "runtime_missing": runtime if runtime and not shutil.which(runtime) else ""}


def _vars_of(entry: Dict) -> List[str]:
    return sorted(set(ENV_REF.findall(json.dumps(entry))))


def remove(name: str, cfg: Path, store: Store = None) -> bool:
    store = store or Store()
    data = _load(cfg)
    entry = (data.get("mcp") or {}).pop(name, None)
    if entry is None:
        return False
    for var in _vars_of(entry):
        store.delete(var)
    if not data["mcp"]:
        del data["mcp"]
    _save(cfg, data)
    shutil.rmtree(cfg / "mcp" / name, ignore_errors=True)
    return True


def listing(cfg: Path, store: Store = None) -> List[Dict[str, str]]:
    store = store or Store()
    out = []
    for name, entry in sorted((_load(cfg).get("mcp") or {}).items()):
        vars_ = _vars_of(entry)
        ready = all(store.get(v) is not None for v in vars_)
        out.append({"name": name, "secrets": str(len(vars_)), "state": "ready" if ready else "secret missing"})
    return out


def secrets_env(cfg: Path, store: Store = None) -> Dict[str, str]:
    """Environment for OpenCode: every {env:SYNESIS_MCP_*} the settings refer to, from the store."""
    store = store or Store()
    env = {}
    for entry in (_load(cfg).get("mcp") or {}).values():
        for var in _vars_of(entry):
            value = store.get(var)
            if value is not None:
                env[var] = value
    return env


def desktop_exe() -> Optional[Path]:
    if sys.platform == "win32":
        p = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ai.opencode.desktop" / "OpenCode.exe"
        return p if p.exists() else None
    return None


def desktop_running() -> bool:
    """Is OpenCode Desktop open? A second launch only brings that window forward, with its old environment."""
    if sys.platform != "win32":
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq OpenCode.exe", "/NH"], capture_output=True,
                             text=True, timeout=15).stdout
        return "opencode.exe" in out.casefold()
    except Exception:
        return False


def service_cli(exe: Path) -> Optional[str]:
    """The OpenCode command line that manages the background server (the Desktop's own copy first)."""
    bundled = exe.parent / "resources" / "opencode-cli.exe"
    return str(bundled) if bundled.exists() else shutil.which("opencode")


def stop_service(cli: Optional[str]) -> None:
    """OpenCode 2.x keeps a background server (`serve --service`). A server started earlier keeps the
    environment it started with, so the graph secrets would never reach it: stop it, and the Desktop
    starts a new one with this environment."""
    if not cli:
        return
    try:
        subprocess.run([cli, "service", "stop"], capture_output=True, timeout=30)
    except Exception:
        pass


def tell(message: str) -> None:
    """The shortcut runs without a console: say it in a window (and on stderr when there is one)."""
    print(message, file=sys.stderr)
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message, "Synesis", 0x40)
        except Exception:
            pass


CLOSE_FIRST = ("OpenCode is already open. To start it with your graph access, close every OpenCode window "
               "and open the Synesis shortcut again.")


def launch_desktop(cfg: Path, store: Store = None, running=desktop_running, stop=stop_service,
                   start=None) -> str:
    exe = desktop_exe()
    if exe is None:
        raise SystemExit("error: OpenCode Desktop not found (this launcher supports Windows for now)")
    env = dict(os.environ)
    secrets = secrets_env(cfg, store)
    env.update(secrets)
    custom_cfg = cfg.resolve() != (Path.home() / ".config" / "opencode").resolve()
    if custom_cfg:
        env["OPENCODE_CONFIG_DIR"] = str(cfg)
    if secrets or custom_cfg:
        if running():
            tell(CLOSE_FIRST)
            raise SystemExit(1)
        stop(service_cli(exe))
    if start is None:
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen([str(exe)], env=env, creationflags=flags, close_fds=True)
    else:
        start([str(exe)], env)
    return str(exe)
