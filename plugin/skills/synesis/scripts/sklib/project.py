# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Compile a project through the synesis library: diagnostics, analytic JSON, template check."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from .common import project_state, rel, relativize

# Fixed instant written into `export_metadata`: the analytic JSON must not change
# between two builds of the same project state.
FIXED_GENERATED_AT = "1970-01-01T00:00:00+00:00"


def _enum_name(value: Any) -> str:
    return getattr(value, "name", None) or str(value)


def _diag(err: Any, severity: str, base: Path) -> Dict[str, Any]:
    loc = getattr(err, "location", None)
    entry: Dict[str, Any] = {
        "severity": severity,
        "code": type(err).__name__,
        "file": rel(loc.file, base) if loc and getattr(loc, "file", None) else None,
        "line": getattr(loc, "line", None) if loc else None,
        "column": getattr(loc, "column", None) if loc else None,
    }
    try:
        entry["message"] = err.to_diagnostic()
    except Exception:  # pragma: no cover - defensive, message is informative only
        entry["message"] = str(err)
    return entry


def compile_project(synp: Path, check_codes: bool = True) -> Dict[str, Any]:
    """Compile `synp` and return {validation, analytic, template, state}.

    Never raises on project errors: the dashboard has to show them.
    """
    from synesis.compiler import SynesisCompiler
    from synesis.exporters.json_export import build_json_payload

    synp = Path(synp).resolve()
    base = synp.parent
    state = project_state(synp)
    result = SynesisCompiler(synp, check_codes=check_codes).compile()
    vr = result.validation_result
    diagnostics: List[Dict[str, Any]] = []
    for severity, items in (("error", vr.errors), ("warning", vr.warnings), ("info", vr.info)):
        diagnostics.extend(_diag(e, severity, base) for e in items)
    diagnostics.sort(key=lambda d: (d["file"] or "", d["line"] or 0, d["column"] or 0, d["code"]))

    analytic: Optional[Dict[str, Any]] = None
    if result.linked_project is not None:
        payload = build_json_payload(
            result.linked_project,
            result.template,
            result.bibliography,
            result.dataset,
            generated_at=FIXED_GENERATED_AT,
        )
        analytic = relativize(payload, base)

    errors = sum(1 for d in diagnostics if d["severity"] == "error")
    warnings = sum(1 for d in diagnostics if d["severity"] == "warning")
    validation = {
        "kind": "synesis-skill/validation",
        "project": synp.name,
        "state": state["state"],
        "errors": errors,
        "warnings": warnings,
        # "ready" is the strict criterion: no errors and no warnings.
        "ready": errors == 0 and warnings == 0,
        "diagnostics": diagnostics,
    }
    return {
        "validation": validation,
        "analytic": analytic,
        "template": result.template,
        "state": state,
        "result": result,
    }


def check_template(synp: Path) -> Dict[str, Any]:
    """Fields without GUIDELINES, and the compiler's diagnostics.

    `ok` covers only the template lints; the caller gates on `validation` too (compiler errors).
    Codes are not checked against the ontology here: before the ontology run they are all undefined.
    """
    synp = Path(synp).resolve()
    compiled = compile_project(synp, check_codes=False)
    template = compiled["template"]
    if template is None:
        return {"ok": False, "error": "template could not be loaded", "missing": [],
                "validation": compiled["validation"]}
    missing = []
    for name in sorted(template.field_specs):
        spec = template.field_specs[name]
        if not (getattr(spec, "guidelines", None) or "").strip():
            missing.append({
                "field": name,
                "type": _enum_name(getattr(spec, "type", "")),
                "scope": _enum_name(getattr(spec, "scope", "")),
            })
    return {"ok": not missing, "missing": missing,
            "fields": len(template.field_specs), "validation": compiled["validation"]}


def include_target(synp: Path, kind: str) -> Optional[Path]:
    """Path declared by `INCLUDE <KIND> "..."` in the .synp (first match)."""
    import re

    text = Path(synp).read_text(encoding="utf-8")
    m = re.search(rf'^\s*INCLUDE\s+(?:SHARED\s+)?{kind}\s+"([^"]+)"', text, re.MULTILINE | re.IGNORECASE)
    return (Path(synp).parent / m.group(1)) if m else None
