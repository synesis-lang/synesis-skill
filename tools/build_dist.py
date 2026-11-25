# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Build the installable plugin package: dist/synesis-plugin-<version>.zip

Usage: python tools/build_dist.py

The zip is what a researcher uploads in Claude Desktop (Customize > Plugins >
Add > upload) or what a marketplace serves. It contains the plugin folder (`plugin/`):
`.claude-plugin/plugin.json`, `skills/`, `docs/`, `README.md`, `LICENSE`, `NOTICE` and `PRIVACY.md`. It does not
contain the proof record (`proof/`), tests, tools or caches.

Before writing, the build checks what Claude and the Anthropic directory
require (frontmatter keys and limits, plugin.json fields, file sizes and
counts). The zip is deterministic: same sources, same bytes.
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / "plugin"      # the plugin folder: what the zip and the directory carry
INCLUDE = [".claude-plugin/plugin.json", "README.md", "LICENSE", "NOTICE", "PRIVACY.md", "docs", "skills"]
EXCLUDE_PARTS = {"__pycache__", ".pytest_cache", "runs", "dashboard", "saida"}
# Keys accepted by claude.ai uploads and the Agent Skills specification.
ALLOWED_FRONTMATTER = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
MAX_FILE_BYTES = 256 * 1024     # directory: larger files are held for review
MAX_FILES = 512                 # directory: more files are held for review
FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def collect() -> list[Path]:
    files: list[Path] = []
    for entry in INCLUDE:
        path = ROOT / entry
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            files.extend(p for p in path.rglob("*") if p.is_file()
                         and not EXCLUDE_PARTS.intersection(p.relative_to(ROOT).parts))
    return sorted(files, key=lambda p: p.relative_to(ROOT).as_posix())


def check(files: list[Path]) -> list[str]:
    problems: list[str] = []
    manifest = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    for key in ("name", "version", "description", "author"):
        if not manifest.get(key):
            problems.append(f"plugin.json: missing `{key}`")
    for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
        text = skill.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---\n", text, re.S)
        if not m:
            problems.append(f"{skill}: no frontmatter")
            continue
        fields = dict(re.findall(r"^([a-z-]+):\s*(.*)$", m.group(1), re.M))
        unknown = set(fields) - ALLOWED_FRONTMATTER
        if unknown:
            problems.append(f"{skill.parent.name}: frontmatter keys not allowed: {sorted(unknown)}")
        if fields.get("name") != skill.parent.name:
            problems.append(f"{skill.parent.name}: `name` must equal the folder name")
        if not 1 <= len(fields.get("description", "")) <= 1024:
            problems.append(f"{skill.parent.name}: description must have 1-1024 characters")
        if len(fields.get("compatibility", "")) > 500:
            problems.append(f"{skill.parent.name}: compatibility above 500 characters")
        if text.count("\n") > 500:
            problems.append(f"{skill.parent.name}: SKILL.md above 500 lines")
    for f in files:
        if f.stat().st_size > MAX_FILE_BYTES:
            problems.append(f"{f.relative_to(ROOT)}: above 256 KiB")
    if len(files) > MAX_FILES:
        problems.append(f"{len(files)} files: above {MAX_FILES}")
    if not (ROOT / "README.md").read_text(encoding="utf-8").split().__len__() >= 40:
        problems.append("README.md: fewer than 40 words")
    return problems


def build() -> Path:
    files = collect()
    problems = check(files)
    if problems:
        for p in problems:
            print(f"  BLOCKED  {p}")
        raise SystemExit(1)
    version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    out = REPO / "dist" / f"synesis-plugin-{version}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            info = zipfile.ZipInfo(f.relative_to(ROOT).as_posix(), date_time=FIXED_TIME)
            info.external_attr = (0o755 if f.suffix in {".sh", ".py"} else 0o644) << 16
            info.create_system = 3          # Unix, whatever the builder: the zip is byte-identical on any OS
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, f.read_bytes())
    print(f"{out.relative_to(REPO)}  {len(files)} files  {out.stat().st_size:,} bytes")
    return out


if __name__ == "__main__":
    sys.exit(0 if build() else 1)
