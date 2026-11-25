# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Check the plugin folder against the pre-submission checklist of the Claude plugin directory.

Usage:
    python tools/check_plugin.py            # blocks fail (exit 1); held items are printed
    python tools/check_plugin.py --strict   # held items fail too
    python tools/check_plugin.py --json

It mirrors the rules published at https://claude.com/docs/plugins/pre-submission-checklist
(layout, manifest, README, LICENSE, file types and sizes, scripts), and adds two checks of
our own that the directory's security scan rewards: the README must describe everything the
scripts download or run, and the versions written in the README must be the ones the installers
pin. The portal's Validate step runs more checks than this tool; run `claude plugin validate
./plugin` as well when the CLI is available.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugin"

IMG = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
FONT = {".woff", ".woff2", ".ttf", ".otf"}
TEXT = {".md", ".txt", ".json", ".jsonl", ".py", ".sh", ".ps1", ".html", ".css", ".js", ".svg", ".toml",
        ".yml", ".yaml", ".cff", ".synp", ".synt", ".syn", ".syno", ".bib", ".csv", ".cfg", ""}
DEVICES = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}
SYSTEM_FILES = {".ds_store", "thumbs.db", "desktop.ini"}
RESERVED = {"claude", "anthropic", "official", "plugin", "mcp", "test"}
SKIP = {"__pycache__", ".pytest_cache", ".git"}
LICENSE_SPDX = "Apache-2.0"


def plugin_files() -> list[Path]:
    return sorted(p for p in PLUGIN.rglob("*") if p.is_file() and not (SKIP & set(p.relative_to(PLUGIN).parts)))


def _words(markdown: str) -> int:
    return len(re.findall(r"\w+", re.sub(r"```.*?```", "", markdown, flags=re.S)))


def pins(text: str) -> dict[str, str]:
    """Package versions pinned in an installer or written in the README."""
    out = {}
    for m in re.finditer(r"(synesis(?:-coder|-help|-graph)?)==([\d.]+)", text):
        out[m.group(1)] = m.group(2)
    return out


def installer_pins() -> dict[str, str]:
    sh = (PLUGIN / "skills/synesis/scripts/install.sh").read_text(encoding="utf-8")
    keys = {"SYNESIS_VERSION": "synesis", "CODER_VERSION": "synesis-coder", "HELP_VERSION": "synesis-help",
            "GRAPH_VERSION": "synesis-graph"}
    return {pkg: m.group(1) for key, pkg in keys.items() if (m := re.search(rf"^{key}=([\d.]+)", sh, re.M))}


def check() -> dict[str, list[str]]:
    blocks: list[str] = []
    held: list[str] = []
    warns: list[str] = []
    files = plugin_files()
    rel = lambda p: p.relative_to(PLUGIN).as_posix()  # noqa: E731

    manifest_path = PLUGIN / ".claude-plugin" / "plugin.json"
    if not manifest_path.exists():
        return {"block": ["No plugin.json: the plugin folder must hold .claude-plugin/plugin.json"], "held": [], "warn": []}
    m = json.loads(manifest_path.read_text(encoding="utf-8"))

    # --- layout and file rules
    if len(files) > 512:
        held.append(f"{len(files)} files (limit 512)")
    names: dict[str, list[str]] = {}
    for f in files:
        r, ext, size = rel(f), f.suffix.lower(), f.stat().st_size
        names.setdefault(r.lower(), []).append(r)
        if f.name.lower() in SYSTEM_FILES or "__macosx" in r.lower():
            blocks.append(f"system file: {r}")
        if f.is_symlink():
            blocks.append(f"symbolic link: {r}")
        if f.stem.lower() in DEVICES or f.name.endswith((".", " ")) or ":" in f.name:
            blocks.append(f"name not valid on Windows: {r}")
        for part in f.relative_to(PLUGIN).parts[:-1]:
            if not re.fullmatch(r"[A-Za-z0-9._-]+", part):
                blocks.append(f"folder name outside [A-Za-z0-9._-]: {part}")
        if size >= 5 * 1024 * 1024:
            blocks.append(f"{r}: {size / 1048576:.1f} MiB (limit 5 MiB per file)")
        media = ext in IMG or ext in FONT
        if not media and size > 256 * 1024:
            held.append(f"{r}: {size // 1024} KiB (non-image files should stay under 256 KiB)")
        if not media and ext not in TEXT:
            held.append(f"{r}: not a text, image or font file ({ext or 'no extension'})")
        elif ext in TEXT:
            try:
                text = f.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                held.append(f"{r}: not UTF-8 text")
                continue
            if ext in (".py", ".js", ".html") and max((len(x) for x in text.splitlines()), default=0) > 2000:
                warns.append(f"{r}: a line above 2000 characters (minified code can be held for review)")
            if re.search(r"sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|"
                         r"api[_-]?key\s*[=:]\s*['\"][A-Za-z0-9]{16,}", text):
                blocks.append(f"possible secret in {r}")
        if f.name in {".npmrc", "bunfig.toml", "uv.toml", "package.json", "package-lock.json", ".gitattributes"}:
            held.append(f"file the checklist reviews: {r}")
    blocks += [f"names that differ only by case: {v}" for v in names.values() if len(v) > 1]

    # --- manifest
    name = m.get("name", "")
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,62}[a-z0-9])?", name):
        warns.append(f"name `{name}` is not lowercase letters, digits and hyphens (max 64)")
    if name in RESERVED:
        blocks.append(f"name `{name}` is a reserved word")
    for key in ("description", "author", "version"):
        if not m.get(key):
            warns.append(f"plugin.json without `{key}`")
    if not (isinstance(m.get("author"), dict) and m["author"].get("name")):
        warns.append("plugin.json: author.name is missing")
    for key in ("hooks", "mcpServers"):
        if key in m:
            warns.append(f"plugin.json declares `{key}`: this plugin is expected to have none")

    # --- README and license
    readme = PLUGIN / "README.md"
    if not readme.exists():
        blocks.append("README missing")
        readme_text = ""
    else:
        readme_text = readme.read_text(encoding="utf-8")
        if _words(readme_text) < 40:
            blocks.append(f"README too short: {_words(readme_text)} words outside code blocks (minimum 40)")
    if not (PLUGIN / "LICENSE").exists() and not m.get("license"):
        blocks.append("License missing: add a LICENSE file or set `license` in plugin.json")
    if m.get("license") != LICENSE_SPDX:
        warns.append(f"plugin.json license is `{m.get('license')}`, expected `{LICENSE_SPDX}`")
    lic = PLUGIN / "LICENSE"
    if lic.exists() and "Apache License" not in lic.read_text(encoding="utf-8")[:200]:
        blocks.append("LICENSE is not the Apache License text")
    for doc in ("NOTICE", "PRIVACY.md"):
        if not (PLUGIN / doc).exists():
            warns.append(f"{doc} missing")

    # --- skills
    for skill in sorted((PLUGIN / "skills").glob("*/SKILL.md")):
        text = skill.read_text(encoding="utf-8")
        fm = re.match(r"---\n(.*?)\n---\n", text, re.S)
        if not fm:
            blocks.append(f"{rel(skill)}: no front matter")
            continue
        fields = dict(re.findall(r"^([a-z-]+):\s*(.*)$", fm.group(1), re.M))
        if fields.get("name") != skill.parent.name:
            blocks.append(f"{rel(skill)}: `name` must equal the folder name")
        if not 1 <= len(fields.get("description", "")) <= 1024:
            blocks.append(f"{rel(skill)}: description must have 1-1024 characters")
        if text.count("\n") > 500:
            warns.append(f"{rel(skill)}: above 500 lines")

    # --- disclosure: the README must describe what the scripts download or run
    script_text = "\n".join(f.read_text(encoding="utf-8") for f in files if f.suffix in {".sh", ".ps1"})
    disclosures = {
        "astral.sh": ("downloads the uv installer from astral.sh", "astral.sh"),
        "ExecutionPolicy": ("runs PowerShell with -ExecutionPolicy ByPass", "ExecutionPolicy"),
        "uv tool install": ("installs packages with uv tool install", "PyPI"),
        "winget": ("falls back to winget", "winget"),
    }
    for needle, (what, must_mention) in disclosures.items():
        if needle in script_text and must_mention not in readme_text:
            blocks.append(f"the scripts {what}, but the README does not mention `{must_mention}`")
    claimed = pins(readme_text)
    for pkg, version in installer_pins().items():
        if claimed.get(pkg) not in (None, version):
            blocks.append(f"README says {pkg}=={claimed[pkg]} but the installers pin {version}")
        if pkg != "synesis-graph" and pkg not in claimed:
            warns.append(f"README does not state the pinned version of {pkg}")
    return {"block": blocks, "held": held, "warn": warns}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--strict", action="store_true", help="fail on held items too")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    result = check()
    files = plugin_files()
    if args.json:
        print(json.dumps({**result, "files": len(files)}, indent=2))
    else:
        total = sum(f.stat().st_size for f in files)
        print(f"plugin/: {len(files)} files, {total // 1024} KiB")
        for label, key in (("BLOCKS", "block"), ("HELD FOR A REVIEWER", "held"), ("WARNINGS", "warn")):
            print(f"-- {label}: {len(result[key])}")
            for item in result[key]:
                print(f"   {item}")
    failed = bool(result["block"]) or (args.strict and bool(result["held"]))
    print("FAILED" if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
