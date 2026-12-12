# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Ontology topics (TOPIC fields): list them, and merge two of them when the researcher decides.

The first ontology run sees no topics yet: each concept is asked on its own and invents its theme,
so near-synonyms appear (`barreiras_tecnologicas`, `barreiras_tecnicas_ao_acesso`). Later runs
offer the existing topics to the model (synesis-coder 0.16.1+), so merging the synonyms once,
right after the first run, keeps the whole ontology tidy.

`merge` rewrites only the TOPIC lines that hold the old value, in the project's own .syno files,
and records the decision; the researcher decides every merge.
"""
import re
from pathlib import Path
from typing import Dict, List, Tuple

from . import runs
from .project import compile_project


def _topic_fields(template) -> List[str]:
    return sorted(name for name, sp in (template.field_specs if template else {}).items()
                  if sp.type.value == "TOPIC" and sp.scope.value == "ONTOLOGY")


def listing(synp: Path) -> Tuple[List[str], Dict[str, Dict[str, List[str]]]]:
    """(TOPIC field names, {field: {topic: [concepts]}}), from the compiled project."""
    comp = compile_project(synp)
    fields = _topic_fields(comp.get("template"))
    out: Dict[str, Dict[str, List[str]]] = {f: {} for f in fields}
    for code, data in ((comp.get("analytic") or {}).get("ontology") or {}).items():
        for f in fields:
            value = data.get(f)
            for v in (value if isinstance(value, list) else [value]):
                if v not in (None, ""):
                    out[f].setdefault(str(v), []).append(code)
    for f in out:
        out[f] = {t: sorted(c) for t, c in sorted(out[f].items())}
    return fields, out


def _ontology_files(synp: Path) -> List[Path]:
    """The project's own .syno files (the ones the compiled ontology points to)."""
    comp = compile_project(synp)
    files = set()
    for data in ((comp.get("analytic") or {}).get("ontology") or {}).values():
        loc = (data.get("location") or {}).get("file")
        if loc:
            p = (synp.parent / loc).resolve()
            if p.suffix == ".syno" and synp.parent.resolve() in p.parents:
                files.add(p)
    return sorted(files)


def merge(synp: Path, old: str, new: str, note: str = "") -> Dict[str, int]:
    """Rewrite `<topic field>: old` as `<topic field>: new` in the project's .syno files."""
    fields, current = listing(synp)
    if not fields:
        raise SystemExit("error: the template has no TOPIC field in the ONTOLOGY scope")
    if not any(old in current[f] for f in fields):
        raise SystemExit(f"error: no concept has the topic {old!r}")
    if not re.fullmatch(r"\S(.*\S)?", new) or "\n" in new:
        raise SystemExit("error: the new topic must be a single line without surrounding spaces")
    pattern = re.compile(r"^(?P<lead>[ \t]+(?:%s)[ \t]*:[ \t]*)%s(?P<tail>[ \t]*\r?)$"
                         % ("|".join(map(re.escape, fields)), re.escape(old)), re.M)
    changed = {}
    for path in _ontology_files(synp):
        with open(path, encoding="utf-8", newline="") as fh:
            text = fh.read()
        new_text, n = pattern.subn(lambda m: m.group("lead") + new + m.group("tail"), text)
        if n:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(new_text)
            changed[path.relative_to(synp.parent.resolve()).as_posix()] = n
    runs.decide(synp, "manual_edit", note=f"topic merge: {old} -> {new}" + (f"; {note}" if note else ""),
                files=sorted(changed))
    return changed
