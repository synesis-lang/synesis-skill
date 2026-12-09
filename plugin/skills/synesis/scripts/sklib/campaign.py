# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Refinement loop of the orchestrator profile (references/orchestrator.md).

The loop improves the extraction of a project before the whole corpus is coded:

1. `split`: draw a TUNE part and a reserved TEST part of the sources (stratified, seeded).
   Sources already used in a test part (exposure.jsonl) are never drawn into a new one.
2. `bib`: write the .bib of a part, the input of `synesis-coder abstract`.
3. `baseline`: freeze the project's current annotations of a part (version A).
4. `compare`: a BLIND page that puts two versions side by side, per source, aligned by
   the quoted excerpt. Which version is which is kept in a key file, not in the page.
5. `import`: read the judgements exported by the page; preference counts and an interval.
6. `status`: rounds so far and whether the declared stopping rule is met.
7. `template`: check a proposed template (compiles with the project; GUIDELINES in every
   field) and, only with --approve, replace it, recording both hashes as a decision.

Nothing here calls a model. The researcher judges; the template changes only with an
explicit approval. Everything is written under runs/campaign/ (research data: version it).
"""

from __future__ import annotations

import datetime as _dt
import difflib
import html
import json
import random
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import sample as sampling
from .common import append_jsonl, die, read_json, read_jsonl, sha256_file, write_json
from .runs import decide, runs_dir

PROTOCOL = 1
DEFAULT_TUNE = 40
DEFAULT_TEST = 20
DEFAULT_MAX_ROUNDS = 5
CHOICES = ("1", "2", "tie", "unsure")


def campaign_dir(synp: Path) -> Path:
    return runs_dir(synp) / "campaign"


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", text).strip("-")[:60] or "x"


# --- sources and strata -------------------------------------------------------------

def _sources(synp: Path, strata: Optional[str]) -> Tuple[Dict[str, str], str]:
    """Annotated sources of the project -> stratum (folder or closed SOURCE field)."""
    from .review import _compile, _fields, _strata

    comp = _compile(synp)
    fields = _fields(comp["analytic"] or {})
    group_of, rule = _strata(synp, fields, strata)
    keys = {str(it.get("source_ref", "")).lstrip("@")
            for it in (comp["analytic"] or {}).get("corpus") or []}
    # `_strata` indexa pela chave em minúsculas (sample.key_of); a chave original é mantida.
    return {k: group_of.get(k.casefold(), "") for k in sorted(keys) if k}, rule


def exposed(synp: Path) -> set:
    path = campaign_dir(synp) / "exposure.jsonl"
    return {e["source"] for e in read_jsonl(path)} if path.exists() else set()


def split(synp: Path, tune: int = DEFAULT_TUNE, test: int = DEFAULT_TEST, seed: int = 1,
          strata: Optional[str] = None) -> Dict[str, Any]:
    """Draw a TUNE part and a reserved TEST part, stratified, never reusing exposed sources."""
    synp = Path(synp).resolve()
    group_of, rule = _sources(synp, strata)
    blocked = exposed(synp)
    pool = {k: g for k, g in group_of.items() if k not in blocked}
    if tune + test > len(pool):
        die(f"{tune + test} sources asked, {len(pool)} available (not yet used in a test part)")
    by: Dict[str, List[str]] = {}
    for k, g in sorted(pool.items()):
        by.setdefault(g, []).append(k)
    sizes = {g: len(v) for g, v in by.items()}

    def draw(groups: Dict[str, List[str]], total: int, salt: str) -> List[str]:
        want = sampling.allocate({g: len(v) for g, v in groups.items()}, total, 1 if total >= len(groups) else 0)
        out: List[str] = []
        for g, k in sorted(want.items()):
            out += sampling._draw(sorted(groups[g]), k, f"{seed}:{salt}", g)
        return sorted(out)

    test_keys = draw(by, test, "test")
    rest = {g: [k for k in v if k not in set(test_keys)] for g, v in by.items()}
    rest = {g: v for g, v in rest.items() if v}
    tune_keys = draw(rest, tune, "tune")
    part_id = f"{_dt.datetime.now(_dt.timezone.utc):%Y%m%dT%H%M%S}-s{seed}"
    rec = {"kind": "synesis-skill/campaign-parts", "protocol": PROTOCOL, "id": part_id,
           "created": _now(), "seed": seed, "strata_rule": rule, "strata_sizes": sizes,
           "tune": tune_keys, "test": test_keys, "test_used": False}
    write_json(campaign_dir(synp) / f"parts-{part_id}.json", rec)
    return rec


def load_parts(synp: Path, part_id: Optional[str] = None) -> Dict[str, Any]:
    files = sorted(campaign_dir(synp).glob("parts-*.json"))
    if part_id:
        files = [f for f in files if f.stem == f"parts-{part_id}"]
    if not files:
        die("no campaign parts: run `campaign split` first")
    return read_json(files[-1])


def part_keys(synp: Path, part: str, part_id: Optional[str] = None) -> Tuple[Dict[str, Any], List[str]]:
    rec = load_parts(synp, part_id)
    if part not in ("tune", "test"):
        die("part must be tune or test")
    return rec, rec[part]


def use_test(synp: Path, part_id: Optional[str] = None) -> Dict[str, Any]:
    """Expose the TEST part, once. A second use of the same test part is refused."""
    rec = load_parts(synp, part_id)
    if rec.get("test_used"):
        die(f"the test part of {rec['id']} was already used; draw new parts (`campaign split`)")
    already = exposed(synp) & set(rec["test"])
    if already:
        die(f"sources already exposed in an earlier test: {sorted(already)[:5]}")
    for k in rec["test"]:
        append_jsonl(campaign_dir(synp) / "exposure.jsonl", {"source": k, "parts": rec["id"], "date": _now()})
    rec["test_used"] = True
    write_json(campaign_dir(synp) / f"parts-{rec['id']}.json", rec)
    return rec


# --- inputs and versions -------------------------------------------------------------

def write_bib(synp: Path, keys: List[str], out: Path) -> Dict[str, Any]:
    """The .bib entries of `keys`, taken from the project's bibliography."""
    text = ""
    for bib in sorted(Path(synp).resolve().parent.rglob("*.bib")):
        if "runs" in bib.parts:
            continue
        text += bib.read_text(encoding="utf-8", errors="replace") + "\n"
    found, missing = [], []
    for k in keys:
        m = re.search(rf"@\w+\s*\{{\s*{re.escape(k)}\s*,", text)
        if not m:
            missing.append(k)
            continue
        nxt = re.search(r"\n@\w+\s*\{", text[m.end():])
        found.append(text[m.start(): m.end() + (nxt.start() if nxt else len(text) - m.end())].strip())
    Path(out).write_text("\n\n".join(found) + "\n", encoding="utf-8")
    return {"written": len(found), "missing": missing, "path": str(out)}


def _blocks_by_source(texts: Dict[str, str]) -> Dict[str, List[str]]:
    """{label: .syn text} -> {source key: [block texts]} (SOURCE and ITEM)."""
    from . import view

    out: Dict[str, List[str]] = {}
    for text in texts.values():
        t = text.replace("\r\n", "\n")
        lines = t.split("\n")
        for n in view.parse(t):
            if n.kind == "block" and n.kw in ("SOURCE", "ITEM") and n.text.startswith("@"):
                key = n.text[1:].strip()
                out.setdefault(key, []).append("\n".join(lines[n.line - 1:n.end_line]))
    return out


def baseline(synp: Path, keys: List[str], out_dir: Path) -> Dict[str, Any]:
    """Freeze the project's current annotations of `keys` (one .syn per source)."""
    from . import view

    entries, _ = view.collect(Path(synp).resolve())
    texts = {e.label: e.path.read_text(encoding="utf-8", errors="replace")
             for e in entries if e.group == "annotations"}
    blocks = _blocks_by_source(texts)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    have = 0
    for k in keys:
        if k in blocks:
            (out_dir / f"{_slug(k)}.syn").write_text("\n\n".join(blocks[k]) + "\n", encoding="utf-8")
            have += 1
    return {"written": have, "missing": [k for k in keys if k not in blocks], "dir": str(out_dir)}


def _version(path: Path) -> Dict[str, List[str]]:
    """A version: a folder of .syn files, or a skill run (its output/)."""
    p = Path(path)
    if (p / "output").is_dir():
        p = p / "output"
    if not p.is_dir():
        die(f"{path}: not a folder of .syn files nor a run")
    return _blocks_by_source({f.name: f.read_text(encoding="utf-8", errors="replace")
                              for f in sorted(p.rglob("*.syn"))})


# --- blind comparison ----------------------------------------------------------------

def _quote_of(block: str, quote_fields: List[str]) -> str:
    for name in quote_fields:
        m = re.search(rf"^\s+{re.escape(name)}:\s*(.+)$", block, re.M)
        if m:
            return re.sub(r"\s+", " ", m.group(1).replace("“", '"').replace("”", '"')).strip().lower()
    return ""


def _quotation_fields(synp: Path) -> List[str]:
    from .review import _compile, _fields

    fields = _fields(_compile(Path(synp).resolve())["analytic"] or {})
    return [k for k, v in fields.items() if v.get("s") == "ITEM" and v.get("t") == "QUOTATION"] or ["text"]


def _aligned(a: List[str], b: List[str], qf: List[str]) -> List[Tuple[Optional[str], Optional[str]]]:
    """Pair ITEM blocks of two versions by the quoted excerpt; the unpaired stay alone."""
    a_items = [x for x in a if x.lstrip().startswith("ITEM")]
    b_items = [x for x in b if x.lstrip().startswith("ITEM")]
    used: set = set()
    pairs: List[Tuple[Optional[str], Optional[str]]] = []
    for x in a_items:
        q = _quote_of(x, qf)
        j = next((i for i, y in enumerate(b_items) if i not in used and q and _quote_of(y, qf) == q), None)
        if j is not None:
            used.add(j)
        pairs.append((x, b_items[j] if j is not None else None))
    pairs += [(None, y) for i, y in enumerate(b_items) if i not in used]
    return pairs


def compare(synp: Path, version_a: Path, version_b: Path, label: str = "", seed: int = 1,
            out: Optional[Path] = None) -> Dict[str, Any]:
    """Blind side-by-side page of two versions, per source. The key stays in a separate file."""
    synp = Path(synp).resolve()
    va, vb = _version(version_a), _version(version_b)
    sources = sorted(set(va) & set(vb))
    if not sources:
        die("the two versions have no source in common")
    qf = _quotation_fields(synp)
    rng = random.Random(f"{seed}:{label}")
    cid = f"{_dt.datetime.now(_dt.timezone.utc):%Y%m%dT%H%M%S}-{_slug(label or 'compare')}"
    key: Dict[str, Dict[str, str]] = {}
    cards = []
    for s in sources:
        first_is_a = rng.random() < 0.5
        key[s] = {"1": "A" if first_is_a else "B", "2": "B" if first_is_a else "A"}
        left, right = (va[s], vb[s]) if first_is_a else (vb[s], va[s])
        src_l = next((x for x in left if x.lstrip().startswith("SOURCE")), "")
        src_r = next((x for x in right if x.lstrip().startswith("SOURCE")), "")
        rows = "".join(
            f"<div class='row'><pre>{html.escape(x or '— (no ITEM for this excerpt)')}</pre>"
            f"<pre>{html.escape(y or '— (no ITEM for this excerpt)')}</pre></div>"
            for x, y in _aligned(left, right, qf))
        radios = "".join(
            f"<label><input type='radio' name='{html.escape(s)}' value='{c}'> {lab}</label>"
            for c, lab in (("1", "Version 1 is better"), ("2", "Version 2 is better"),
                           ("tie", "Equivalent"), ("unsure", "Can't judge")))
        cards.append(
            f"<section class='card' data-source='{html.escape(s)}'><h2>@{html.escape(s)}</h2>"
            f"<div class='row head'><h3>Version 1</h3><h3>Version 2</h3></div>"
            f"<div class='row'><pre>{html.escape(src_l)}</pre><pre>{html.escape(src_r)}</pre></div>{rows}"
            f"<div class='judge'>{radios}<textarea placeholder='Why (optional)'></textarea></div></section>")
    cdir = campaign_dir(synp) / "compare"
    cdir.mkdir(parents=True, exist_ok=True)
    write_json(cdir / f"{cid}.key.json", {"id": cid, "label": label, "seed": seed, "created": _now(),
                                         "A": str(version_a), "B": str(version_b), "sources": key})
    page = out or (cdir / f"{cid}.html")
    page.write_text(_PAGE.replace("@@ID@@", cid).replace("@@N@@", str(len(sources)))
                    .replace("@@CARDS@@", "\n".join(cards)), encoding="utf-8")
    return {"id": cid, "page": str(page), "sources": len(sources)}


def import_judgements(synp: Path, path: Path) -> Dict[str, Any]:
    """Read the exported judgements, reveal the versions with the key, and count."""
    from .review import wilson

    text = Path(path).read_text(encoding="utf-8")
    m = re.search(r"```json\n(.*?)\n```", text, re.S)
    data = json.loads(m.group(1) if m else text)
    cdir = campaign_dir(synp) / "compare"
    keyf = cdir / f"{data['id']}.key.json"
    if not keyf.exists():
        die(f"no key for comparison {data['id']}")
    key = read_json(keyf)
    counts = {"A": 0, "B": 0, "tie": 0, "unsure": 0}
    per = []
    for s, j in data["judgements"].items():
        c = j.get("choice")
        if c not in CHOICES or s not in key["sources"]:
            continue
        who = key["sources"][s][c] if c in ("1", "2") else c
        counts[who] += 1
        per.append({"source": s, "preferred": who, "note": j.get("note", "")})
    decisive = counts["A"] + counts["B"]
    lo, hi = wilson(counts["B"], decisive) if decisive else (0.0, 0.0)
    result = {"id": data["id"], "label": key.get("label"), "rater": data.get("rater", ""),
              "counts": counts, "b_share": (counts["B"] / decisive) if decisive else None,
              "b_share_interval": [round(lo, 3), round(hi, 3)], "judgements": per, "imported": _now()}
    write_json(cdir / f"{data['id']}.result.json", result)
    return result


def status(synp: Path, max_rounds: int = DEFAULT_MAX_ROUNDS) -> Dict[str, Any]:
    """Rounds (imported comparisons, oldest first) and the stopping rule.

    Stop when the candidate (B) was not preferred in the last two rounds (B share <= 0.5),
    or when `max_rounds` rounds were judged. Then: one run on the reserved TEST part.
    """
    cdir = campaign_dir(synp) / "compare"
    results = [read_json(f) for f in sorted(cdir.glob("*.result.json"))] if cdir.is_dir() else []
    rounds = [{"id": r["id"], "label": r.get("label"), "counts": r["counts"], "b_share": r["b_share"]}
              for r in results]
    last_two = [r["b_share"] for r in rounds[-2:]]
    stalled = len(last_two) == 2 and all(s is not None and s <= 0.5 for s in last_two)
    stop = stalled or len(rounds) >= max_rounds
    return {"rounds": rounds, "max_rounds": max_rounds, "stop": stop,
            "reason": ("no preference for the candidate in the last two rounds" if stalled
                       else "round limit reached" if len(rounds) >= max_rounds else "keep refining"),
            "exposed_sources": len(exposed(synp))}


# --- template proposals ------------------------------------------------------------------

def template_proposal(synp: Path, proposed: Path, approve: bool = False, note: str = "") -> Dict[str, Any]:
    """Check a proposed template; with approve=True replace the current one, recording both hashes."""
    from .project import compile_project

    synp = Path(synp).resolve()
    content = synp.read_text(encoding="utf-8")
    m = re.search(r'TEMPLATE\s+"([^"]+)"', content)
    if not m:
        die("TEMPLATE not found in the .synp")
    current = (synp.parent / m.group(1)).resolve()
    proposed = Path(proposed).resolve()
    diff = "".join(difflib.unified_diff(
        current.read_text(encoding="utf-8").splitlines(True), proposed.read_text(encoding="utf-8").splitlines(True),
        fromfile=current.name, tofile=proposed.name))
    # Compile the project with the proposed template, in a scratch copy of the .synp next to it.
    probe_tpl = current.parent / f".{current.stem}.proposed{current.suffix}"
    probe = synp.parent / f".{synp.stem}.proposed.synp"
    shutil.copyfile(proposed, probe_tpl)
    probe.write_text(content.replace(m.group(0), f'TEMPLATE "{probe_tpl.relative_to(synp.parent).as_posix()}"'),
                     encoding="utf-8")
    try:
        validation = compile_project(probe)["validation"]
        errors = [d for d in validation.get("diagnostics") or [] if d.get("severity") == "error"]
        if validation.get("errors") and not errors:
            errors = [{"message": f"{validation['errors']} error(s)"}]
    finally:
        probe.unlink(missing_ok=True)
        probe_tpl.unlink(missing_ok=True)
    rec = {"current": str(current), "proposed": str(proposed), "diff": diff,
           "compiles": not errors, "errors": errors[:20], "applied": False}
    if approve:
        if errors:
            die("the proposed template does not compile with the project; nothing was changed")
        before = sha256_file(current)
        keep = campaign_dir(synp) / "templates" / f"{current.stem}.{before[:12]}{current.suffix}"
        keep.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(current, keep)
        shutil.copyfile(proposed, current)
        after = sha256_file(current)
        decide(synp, "template", note=note or "GUIDELINES change approved by the researcher",
               before=before, after=after, kept=str(keep))
        rec.update(applied=True, before=before, after=after, kept=str(keep))
    return rec


_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Blind comparison @@ID@@</title>
<style>
:root{--fg:#1d2433;--mut:#5b6475;--line:#d8dde6;--bg:#fff;--card:#f6f8fb}
@media (prefers-color-scheme:dark){:root{--fg:#e6e9ef;--mut:#a3abba;--line:#343b48;--bg:#14171d;--card:#1c2029}}
body{margin:0;font:15px/1.5 system-ui,Segoe UI,sans-serif;color:var(--fg);background:var(--bg)}
main{max-width:1200px;margin:0 auto;padding:20px}
.card{border:1px solid var(--line);border-radius:8px;padding:12px;margin:0 0 18px}
.row{display:grid;grid-template-columns:1fr 1fr;gap:12px} .head h3{margin:0;color:var(--mut);font-size:13px;text-transform:uppercase}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--card);padding:8px;border-radius:6px;margin:6px 0;font-size:13px}
.judge{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-top:8px} textarea{flex:1 1 100%;min-height:40px}
@media (max-width:760px){.row{grid-template-columns:1fr}}
button{font:inherit;padding:8px 14px}
</style></head><body><main>
<h1>Blind comparison</h1>
<p>@@N@@ source(s). Version 1 and Version 2 are drawn at random for each source: the page does not say which is
the current annotation and which is the candidate. Judge the reading of the source, not the style.
Your answers stay in this browser until you export them.</p>
<p><label>Your name or initials <input id="rater"></label></p>
@@CARDS@@
<p><button id="export">Export judgements (Markdown)</button></p>
<script>
const ID="@@ID@@", K="cmp:"+ID;
const save=()=>{const o={rater:document.getElementById('rater').value,j:{}};
 document.querySelectorAll('.card').forEach(c=>{const s=c.dataset.source;const r=c.querySelector('input:checked');
  o.j[s]={choice:r?r.value:null,note:c.querySelector('textarea').value}});localStorage.setItem(K,JSON.stringify(o));return o};
const load=()=>{const o=JSON.parse(localStorage.getItem(K)||'null');if(!o)return;document.getElementById('rater').value=o.rater||'';
 document.querySelectorAll('.card').forEach(c=>{const v=o.j[c.dataset.source];if(!v)return;
  if(v.choice){const r=c.querySelector(`input[value="${v.choice}"]`);if(r)r.checked=true}c.querySelector('textarea').value=v.note||''})};
document.addEventListener('change',save);document.addEventListener('input',save);load();
document.getElementById('export').onclick=()=>{const o=save();const data={id:ID,rater:o.rater,judgements:o.j};
 const md="# Blind comparison "+ID+"\\n\\nImport with: sk.py campaign PROJECT import FILE\\n\\n```json\\n"+JSON.stringify(data,null,1)+"\\n```\\n";
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([md],{type:'text/markdown'}));
 a.download="comparison-"+ID+(o.rater?"-"+o.rater:"")+".md";a.click()};
</script></main></body></html>"""
