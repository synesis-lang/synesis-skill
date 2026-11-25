# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Researcher-friendly view of the Synesis files of a project: one offline HTML page.

Each block of a file (SOURCE, ITEM, ONTOLOGY, FIELD, PROJECT...) is shown as a card.
The block lines (`ITEM @key` ... `END ITEM`) stay visible, in a subtle style, and the
fields and values are colored in the spirit of the VS Code extension (Light+ / Dark+).
Values are set in a readable proportional font; the structure is monospaced and muted.

The parser is line based and tolerant: a file with errors (or one the coder just wrote and
the researcher has not accepted yet) is still shown. It never reads the source texts, only
the Synesis files, and it writes no timestamp, so the same project gives the same page.

Python 3.10+, standard library only. No network: the page has inline CSS and JS only.
"""

from __future__ import annotations

import html
import re
import webbrowser
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .common import iter_state_files, read_json

# --------------------------------------------------------------------------- parsing

_OPEN = re.compile(
    r"^\s*(SOURCE FIELDS|ITEM FIELDS|ONTOLOGY FIELDS|PROJECT|FIELD|SOURCE|ITEM|ONTOLOGY|METADATA|"
    r"DESCRIPTION|QUESTIONS|EXPORT|PHASE|RELATIONS|VALUES|GUIDELINES)\b(.*)$"
)
_END = re.compile(r"^\s*END\s+(.+?)\s*$")
_FIELD = re.compile(r"^(\s*)([A-Za-z_][\w.-]*)\s*:\s?(.*)$")
_PROP = re.compile(r"^\s*((?:[A-Z][A-Z_]+)(?: (?:[A-Z][A-Z_]+)){0,2})(?:\s+(.*))?$")
_ENTRY = re.compile(r"^\s*(\[\d+\]\s*)?([^:#][^:]*?)\s*:\s*(.*)$")
_TEXTUAL = {"GUIDELINES", "DESCRIPTION"}
_DATA = {"SOURCE", "ITEM", "ONTOLOGY"}
_STATEMENT = re.compile(r"^\s*(TEMPLATE|INCLUDE)\b\s*(.*)$")


@dataclass
class Node:
    kind: str                       # block | field | prop | entry | text | comment | note
    kw: str = ""                    # block keyword, property keyword, or field/entry name
    text: str = ""                  # header rest, value or text
    extra: List[str] = field(default_factory=list)   # continuation lines of a field value
    children: List["Node"] = field(default_factory=list)
    closed: bool = False
    end: str = ""


def parse(text: str) -> List[Node]:
    root = Node("block", "ROOT")
    stack: List[Node] = [root]
    base_indent: Dict[int, int] = {}

    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.rstrip()
        top = stack[-1]
        if not line.strip():
            continue

        end = _END.match(line)
        if end and any(n.kw == end.group(1) for n in stack[1:]):
            while stack[-1].kw != end.group(1):
                stack.pop()
            closing = stack.pop()
            closing.closed = True
            closing.end = line.strip()
            continue

        if top.kw in _TEXTUAL:
            top.children.append(Node("text", text=line.strip()))
            continue

        if line.lstrip().startswith("#"):
            top.children.append(Node("comment", text=line.strip()))
            continue

        opened = _OPEN.match(line)
        if opened:
            kw, rest = opened.group(1), opened.group(2).strip()
            alone = rest == ""
            is_block = True
            if kw in ("DESCRIPTION", "RELATIONS", "VALUES", "GUIDELINES"):
                is_block = alone and (kw == "DESCRIPTION" or top.kw == "FIELD")
            if kw in _DATA and top.kw in _DATA:
                is_block = False          # a field line that happens to start with a keyword
            if is_block:
                node = Node("block", kw, rest)
                top.children.append(node)
                stack.append(node)
                continue

        if top.kw in _DATA:
            m = _FIELD.match(line)
            key = id(top)
            indent = len(line) - len(line.lstrip())
            if m and (key not in base_indent or indent <= base_indent[key]):
                base_indent.setdefault(key, indent)
                top.children.append(Node("field", m.group(2), m.group(3)))
                continue
            if top.children and top.children[-1].kind == "field":
                top.children[-1].extra.append(line.strip())
                continue
            top.children.append(Node("text", text=line.strip()))
            continue

        stmt = _STATEMENT.match(line)
        if stmt:
            top.children.append(Node("prop", stmt.group(1), stmt.group(2).strip()))
            continue

        if top.kw in ("RELATIONS", "VALUES", "QUESTIONS", "METADATA"):
            m = _ENTRY.match(line)
            if m:
                label = ((m.group(1) or "").strip() + " " + m.group(2).strip()).strip()
                top.children.append(Node("entry", label, m.group(3)))
                continue
        if top.kw in ("ROOT", "PROJECT", "EXPORT", "PHASE", "FIELD", "SOURCE FIELDS", "ITEM FIELDS",
                      "ONTOLOGY FIELDS"):
            m = _PROP.match(line)
            if m:
                top.children.append(Node("prop", m.group(1), (m.group(2) or "").strip()))
                continue
        top.children.append(Node("text", text=line.strip()))
    return root.children


def parse_bib(text: str) -> List[Node]:
    out: List[Node] = []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,(.*?)\n\}", text, re.S):
        node = Node("block", "@" + m.group(1), m.group(2), closed=True, end="}")
        for f in re.finditer(r"^\s*([\w-]+)\s*=\s*(.+?),?\s*$", m.group(3), re.M):
            node.children.append(Node("field", f.group(1), f.group(2).strip().strip("{}\"")))
        out.append(node)
    return out


def parse_toml(text: str) -> List[Node]:
    out: List[Node] = []
    cur: Optional[Node] = None
    for line in text.replace("\r\n", "\n").split("\n"):
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            (cur.children if cur else out).append(Node("comment", text=s))
        elif s.startswith("["):
            cur = Node("block", "[[table]]" if s.startswith("[[") else "[table]", s.strip("[]"), closed=True)
            out.append(cur)
        elif "=" in s:
            k, v = s.split("=", 1)
            (cur.children if cur else out).append(Node("field", k.strip(), v.strip().strip('"')))
        else:
            (cur.children if cur else out).append(Node("text", text=s))
    return out


# --------------------------------------------------------------------------- rendering

STRINGS = {
    "en": {
        "title": "Project view", "files": "Files", "awaiting": "Awaiting your acceptance",
        "awaiting_hint": "Written by the coder; not part of the project until you accept the run.",
        "project": "Project", "template": "Template", "ontology": "Ontology", "annotations": "Annotations",
        "records": "Records", "references": "References", "search": "Search in all files…",
        "code_lines": "Code lines", "theme": "Light / dark", "empty": "Nothing to show yet.",
        "blocks": ("block", "blocks"), "sources": ("source", "sources"), "items": ("item", "items"),
        "concepts": ("concept", "concepts"), "fields": ("field", "fields"), "run": "run", "no_match": "No block matches the search.",
        "hint": "Read-only view of the Synesis files. Edit the files, not this page.",
        "correct": "Correct", "wrong": "Wrong",
    },
    "pt": {
        "title": "Visão do projeto", "files": "Arquivos", "awaiting": "Aguardando sua aceitação",
        "awaiting_hint": "Escrito pelo coder; só entra no projeto quando você aceitar a execução.",
        "project": "Projeto", "template": "Template", "ontology": "Ontologia", "annotations": "Anotações",
        "records": "Registros", "references": "Referências", "search": "Buscar em todos os arquivos…",
        "code_lines": "Linhas de código", "theme": "Claro / escuro", "empty": "Nada para mostrar ainda.",
        "blocks": ("bloco", "blocos"), "sources": ("fonte", "fontes"), "items": ("item", "itens"),
        "concepts": ("conceito", "conceitos"), "fields": ("campo", "campos"), "run": "execução", "no_match": "Nenhum bloco corresponde à busca.",
        "hint": "Visão somente de leitura dos arquivos Synesis. Edite os arquivos, não esta página.",
        "correct": "Correto", "wrong": "Errado",
    },
}

_E = lambda s: html.escape(s, quote=True)  # noqa: E731
_REL = re.compile(r"^[A-Z][A-Z0-9_]*$")
_MARK = re.compile(r"^(Correct|Correto|Right|Wrong|Errado|Incorrect|Incorreto)\s*:\s*(.*)$", re.I)


def _plain(node: Node) -> str:
    parts = [node.kw, node.text, *node.extra]
    for c in node.children:
        parts.append(_plain(c))
    return " ".join(p for p in parts if p)


def _value(text: str, ftype: str) -> str:
    t = text.strip()
    if not t:
        return '<span class="empty">—</span>'
    if ftype == "CHAIN" or "->" in t:
        pieces = [p.strip() for p in t.split("->")]
        out = []
        for i, p in enumerate(pieces):
            cls = "rel" if _REL.match(p) and 0 < i < len(pieces) - 1 else "concept"
            out.append(f'<span class="{cls}">{_E(p)}</span>')
            if i < len(pieces) - 1:
                out.append('<span class="arrow">→</span>')
        return '<span class="chain">' + "".join(out) + "</span>"
    if ftype in ("CODE", "TOPIC") or (not ftype and re.fullmatch(r"[\w .-]+(,\s*[\w .-]+)+", t) and len(t) < 160):
        return "".join(f'<span class="pill">{_E(p.strip())}</span>' for p in t.split(",") if p.strip())
    if ftype in ("ENUMERATED", "ORDERED"):
        return f'<span class="chip">{_E(t)}</span>'
    if ftype in ("SCALE", "DATE") or re.fullmatch(r"-?\d+(\.\d+)?", t):
        return f'<span class="num">{_E(t)}</span>'
    if ftype == "QUOTATION":
        return f'<q class="quote">{_E(t.strip(chr(34)))}</q>'
    return _E(t)


def _prop_value(text: str) -> str:
    """Property value: quoted strings get the string color, a leading UPPERCASE word the keyword color."""
    t = text.strip()
    m = re.match(r"^([A-Z][A-Z_]+(?: SHARED| [A-Z]+)?)\s+(\".*)$", t)
    head = ""
    if m:
        head, t = f'<span class="kw">{_E(m.group(1))}</span> ', m.group(2)
    parts = re.split(r'("[^"]*")', t)
    return head + "".join(f'<span class="str">{_E(p)}</span>' if p.startswith('"') else _E(p) for p in parts)


def _field_row(n: Node, types: Dict[str, str]) -> str:
    ftype = types.get(n.kw, "")
    value = " ".join([n.text, *n.extra]).strip()
    cont = ""
    if n.extra:
        cont = ' <span class="cont" title="continuation lines">↵</span>'
    return (f'<span class="k"><span class="fname">{_E(n.kw)}</span><span class="colon">:</span></span>'
            f'<span class="fval t-{ftype.lower() or "plain"}">{_value(value, ftype)}{cont}</span>')


def _head(n: Node, t: Dict[str, str]) -> str:
    kw = f'<span class="kw">{_E(n.kw)}</span>'
    rest = n.text
    if n.kw == "FIELD":
        m = re.match(r"(\S+)\s+TYPE\s+(\S+)", rest)
        if m:
            return (f'{kw} <span class="name">{_E(m.group(1))}</span> '
                    f'<span class="kw">TYPE</span> <span class="ftype">{_E(m.group(2))}</span>')
    if rest.startswith("@"):
        return f'{kw} <span class="ref">{_E(rest)}</span>'
    if rest:
        return f'{kw} <span class="name">{_E(rest)}</span>'
    return kw


def _children(n: Node, types: Dict[str, str], s: Dict[str, str]) -> str:
    out: List[str] = []
    for c in n.children:
        if c.kind == "field":
            out.append(_field_row(c, types))
        elif c.kind == "prop":
            val = _prop_value(c.text) if c.text else ""
            if c.kw in ("REQUIRED", "OPTIONAL", "FORBIDDEN") or c.text.startswith("BUNDLE") or "BUNDLE" in c.text.split()[:1]:
                names = re.sub(r"^BUNDLE\s+", "", c.text)
                bundle = '<span class="chip">BUNDLE</span>' if c.text.startswith("BUNDLE") else ""
                val = bundle + "".join(f'<span class="pill">{_E(p.strip())}</span>' for p in names.split(",") if p.strip())
            out.append(f'<span class="k"><span class="kw pk">{_E(c.kw)}</span></span><span class="fval">{val}</span>')
        elif c.kind == "entry":
            out.append(f'<span class="k"><span class="fname">{_E(c.kw)}</span><span class="colon">:</span></span>'
                       f'<span class="fval">{_E(c.text)}</span>')
        elif c.kind == "comment":
            txt = c.text.lstrip("# ").strip()
            if txt and not set(txt) <= set("=-_*# "):
                out.append(f'<div class="note"># {_E(txt)}</div>')
        elif c.kind == "text":
            m = _MARK.match(c.text) if n.kw == "GUIDELINES" else None
            if m:
                good = m.group(1).lower() in ("correct", "correto", "right")
                label = s["correct"] if good else s["wrong"]
                out.append(f'<div class="mark {"good" if good else "bad"}"><b>{_E(label)}</b> {_E(m.group(2))}</div>')
            else:
                out.append(f'<div class="text">{_E(c.text)}</div>')
        elif c.kind == "block":
            out.append(_block(c, types, s, nested=True))
    return "".join(out)


def _block(n: Node, types: Dict[str, str], s: Dict[str, str], nested: bool = False, ident: str = "",
           badge: str = "") -> str:
    kind = re.sub(r"[^a-z]+", "-", n.kw.lower()).strip("-")
    foot = f'<div class="foot"><span class="kw">{_E(n.end or "END " + n.kw)}</span></div>' if n.closed else ""
    search = _E(_plain(n).lower()[:2000])
    cls = "card nested" if nested else "card"
    attr = f' id="{ident}"' if ident else ""
    return (f'<div class="{cls} k-{kind}"{attr} data-s="{search}">'
            f'<div class="head">{_head(n, types)}{badge}</div>'
            f'<div class="body">{_children(n, types, s)}</div>{foot}</div>')


def _loose(nodes: List[Node], types: Dict[str, str], s: Dict[str, str]) -> str:
    holder = Node("block", "ROOT", children=[c for c in nodes if c.kind != "block"])
    body = _children(holder, types, s)
    return f'<div class="loose">{body}</div>' if body else ""


@dataclass
class Entry:
    path: Path
    label: str
    group: str                      # project | template | ontology | annotations | records | references | pending
    run: str = ""


def _group(path: Path) -> Optional[str]:
    return {".synp": "project", ".synt": "template", ".syno": "ontology", ".syn": "annotations",
            ".toml": "records", ".bib": "references"}.get(path.suffix.lower())


def collect(synp: Path) -> Tuple[List[Entry], List[Entry]]:
    base = Path(synp).resolve().parent
    entries = [Entry(p, p.relative_to(base).as_posix(), g) for p in iter_state_files(base)
               if (g := _group(p)) and "view" not in p.relative_to(base).parts]
    pending: List[Entry] = []
    runs = base / "runs"
    if runs.is_dir():
        for run in sorted(runs.iterdir()):
            mf = run / "manifest.json"
            if not (mf.exists() and (run / "output").is_dir()):
                continue
            try:
                status = read_json(mf).get("status", "")
            except Exception:  # noqa: BLE001
                continue
            if status in ("accepted", "stale"):
                continue
            for out in sorted((run / "output").iterdir()):
                if out.suffix.lower() in (".syn", ".syno"):
                    pending.append(Entry(out, f"{run.name}/{out.name}", "pending", run.name))
    order = ["project", "template", "ontology", "annotations", "records", "references"]
    entries.sort(key=lambda e: (order.index(e.group), e.label))
    return entries, pending


def _types(entries: List[Entry]) -> Dict[str, str]:
    types: Dict[str, str] = {}
    for e in entries:
        if e.group == "template":
            for m in re.finditer(r"^\s*FIELD\s+(\S+)\s+TYPE\s+(\S+)", e.path.read_text(encoding="utf-8", errors="replace"), re.M):
                types[m.group(1)] = m.group(2).upper()
    return types


def _counts(nodes: List[Node], s: Dict[str, str]) -> str:
    c: Dict[str, int] = {}
    for n in nodes:
        if n.kind == "block":
            c[n.kw] = c.get(n.kw, 0) + 1
    names = {"SOURCE": s["sources"], "ITEM": s["items"], "ONTOLOGY": s["concepts"], "FIELD": s["fields"]}
    names = {k: v for k, v in names.items()}
    def label(k: str, v: int) -> str:
        one, many = names[k]
        return f"{v} {one if v == 1 else many}"

    shown = [label(k, v) for k, v in c.items() if k in names]
    total = sum(c.values())
    return " · ".join(shown) or (f"{total} {s['blocks'][0 if total == 1 else 1]}" if c else "")


def render(project_name: str, entries: List[Entry], pending: List[Entry], lang: str = "en") -> str:
    s = STRINGS.get(lang, STRINGS["en"])
    types = _types(entries + pending)
    nav: List[str] = []
    sections: List[str] = []
    seq = 0

    def section(e: Entry, anchor: str, extra_badge: str = "") -> None:
        nonlocal seq
        text = e.path.read_text(encoding="utf-8", errors="replace")
        suffix = e.path.suffix.lower()
        nodes = parse_bib(text) if suffix == ".bib" else parse_toml(text) if suffix == ".toml" else parse(text)
        cards = []
        for n in nodes:
            if n.kind == "block":
                seq += 1
                cards.append(_block(n, types, s, ident=f"c{seq}", badge=extra_badge))
        body = _loose([n for n in nodes if n.kind != "block"], types, s) + "".join(cards)
        counts = _counts(nodes, s)
        nav.append(f'<a href="#{anchor}" title="{_E(e.label)}"><span>{_E(e.label)}</span>'
                   f'<small>{_E(counts)}</small></a>')
        sections.append(
            f'<details class="file" id="{anchor}" open><summary><span class="fn">{_E(e.label)}</span>'
            f'<span class="cnt">{_E(counts)}</span></summary>{body or "<p class=empty>" + _E(s["empty"]) + "</p>"}</details>')

    groups = ["project", "template", "ontology", "annotations", "records", "references"]
    if pending:
        nav.append(f'<h3 class="pend">{_E(s["awaiting"])}</h3>')
        sections.append(f'<div class="banner"><b>{_E(s["awaiting"])}.</b> {_E(s["awaiting_hint"])}</div>')
        for i, e in enumerate(pending):
            section(e, f"p{i}", f'<span class="badge">{_E(s["run"])} {_E(e.run)}</span>')
    for g in groups:
        files = [e for e in entries if e.group == g]
        if not files:
            continue
        nav.append(f'<h3>{_E(s[g])}</h3>')
        sections.append(f'<h2 class="grp">{_E(s[g])}</h2>')
        for i, e in enumerate(files):
            section(e, f"{g[0]}{g}-{i}")

    return _PAGE.format(lang=lang, title=_E(project_name), s_title=_E(s["title"]), s_files=_E(s["files"]),
                        s_search=_E(s["search"]), s_code=_E(s["code_lines"]), s_theme=_E(s["theme"]),
                        s_hint=_E(s["hint"]), s_nomatch=_E(s["no_match"]),
                        nav="".join(nav), body="".join(sections), css=_CSS, js=_JS)


def default_language() -> str:
    try:
        from . import locale as loc

        tag = (loc.report(None).get("system_locale") or "en").lower()
    except Exception:  # noqa: BLE001
        tag = "en"
    return "pt" if tag.startswith("pt") else "en"


def build_view(synp: Path, out_dir: Optional[Path] = None, lang: Optional[str] = None) -> Path:
    synp = Path(synp).resolve()
    out = Path(out_dir).resolve() if out_dir else synp.parent / "view"
    out.mkdir(parents=True, exist_ok=True)
    entries, pending = collect(synp)
    lang = "pt" if (lang or default_language()).lower().startswith("pt") else "en"
    page = render(synp.stem, entries, pending, lang)
    target = out / "index.html"
    target.write_text(page, encoding="utf-8", newline="\n")
    return target


def open_in_browser(path: Path) -> bool:
    return webbrowser.open(Path(path).resolve().as_uri())


# --------------------------------------------------------------------------- page

_CSS = """
:root{--bg:#f6f7f9;--panel:#fff;--ink:#24292f;--muted:#6e7781;--line:#e3e6ea;--accent:#2f6fb2;
--kw:#0000ff;--name:#001080;--ref:#267f99;--rel:#795e26;--arrow:#af00db;--str:#a31515;--num:#098658;--com:#008000;
--ok:#1a7f37;--bad:#b3261e;--pill:#eef2f7;--shadow:0 1px 2px rgba(20,30,50,.06),0 2px 8px rgba(20,30,50,.05);
--s-source:#2e8b74;--s-item:#2f6fb2;--s-ontology:#8250b6;--s-field:#b7791f;--s-project:#57606a}
[data-theme=dark]{--bg:#1b1d21;--panel:#23262b;--ink:#d4d4d4;--muted:#8b949e;--line:#33373d;--accent:#6aa7e6;
--kw:#569cd6;--name:#9cdcfe;--ref:#4ec9b0;--rel:#dcdcaa;--arrow:#c586c0;--str:#ce9178;--num:#b5cea8;--com:#6a9955;
--ok:#56d364;--bad:#ff7b72;--pill:#2c3036;--shadow:0 1px 2px rgba(0,0,0,.3);
--s-source:#4fb59b;--s-item:#6aa7e6;--s-ontology:#b392e0;--s-field:#d6a24a;--s-project:#9aa4af}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 "Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif}
.layout{display:flex;min-height:100vh}
aside{width:270px;flex:none;padding:18px 14px;border-right:1px solid var(--line);background:var(--panel);position:sticky;top:0;height:100vh;overflow:auto}
aside h1{font-size:16px;margin:0 0 2px}aside .sub{color:var(--muted);font-size:12px;margin-bottom:12px}
aside h3{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:16px 0 4px}
aside h3.pend{color:var(--s-field)}
aside a{display:block;padding:5px 8px;border-radius:6px;color:var(--ink);text-decoration:none;font-size:13px}
aside a:hover{background:var(--pill)}aside a small{display:block;color:var(--muted);font-size:11px}
main{flex:1;min-width:0;padding:22px 28px 80px;max-width:1000px}
.bar{display:flex;gap:10px;align-items:center;margin-bottom:6px;flex-wrap:wrap}
.bar input[type=search]{flex:1;min-width:200px;padding:8px 12px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--ink);font:inherit}
.bar button{padding:7px 12px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--ink);cursor:pointer;font:inherit;font-size:13px}
.hint{color:var(--muted);font-size:12.5px;margin:0 0 14px}
h2.grp{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:26px 0 6px}
details.file{margin:10px 0}details.file>summary{cursor:pointer;list-style:none;display:flex;gap:10px;align-items:baseline;padding:6px 2px}
details.file>summary::-webkit-details-marker{display:none}.fn{font-weight:600}.cnt{color:var(--muted);font-size:12.5px}
.banner{border:1px solid var(--s-field);border-left-width:4px;background:var(--panel);border-radius:8px;padding:10px 14px;margin:6px 0 10px}
.card{background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--s-project);border-radius:10px;margin:10px 0;box-shadow:var(--shadow);overflow:hidden}
.card.nested{box-shadow:none;margin:8px 12px;border-radius:8px}
.k-source{border-left-color:var(--s-source)}.k-item{border-left-color:var(--s-item)}.k-ontology{border-left-color:var(--s-ontology)}
.k-field{border-left-color:var(--s-field)}.k-project{border-left-color:var(--s-project)}
.head,.foot{padding:7px 14px;font:12.5px/1.4 ui-monospace,SFMono-Regular,Consolas,Menlo,monospace}
.head{border-bottom:1px solid var(--line);background:color-mix(in srgb,var(--panel) 92%,var(--ink) 8%)}
.foot{border-top:1px solid var(--line);color:var(--muted);opacity:.8}
.kw{color:var(--kw);opacity:.85}.name{color:var(--name);font-weight:600}.ref{color:var(--ref);font-weight:600}.ftype{color:var(--ref)}
.badge{float:right;font:11px "Segoe UI",system-ui,sans-serif;color:var(--s-field);border:1px solid var(--s-field);border-radius:20px;padding:1px 8px}
.body{padding:8px 14px 10px;display:grid;grid-template-columns:max-content minmax(0,1fr);column-gap:12px;row-gap:4px;align-items:baseline}
.body>.text,.body>.mark,.body>.note,.body>.card{grid-column:1/-1}
.k{white-space:nowrap}.fname{color:var(--name);font-weight:600;font-size:13.5px}
.colon{color:var(--muted);opacity:.55;margin-left:1px}.fval{min-width:0;overflow-wrap:anywhere}
.pk{font:12.5px ui-monospace,Consolas,monospace}.str{color:var(--str);opacity:.9}
.pill{display:inline-block;background:var(--pill);color:var(--ref);border-radius:20px;padding:0 9px;margin:1px 4px 1px 0;font-size:13px}
.chip{display:inline-block;border:1px solid var(--line);color:var(--rel);border-radius:6px;padding:0 8px;font-size:13px;margin-right:4px}
.num{color:var(--num);font-variant-numeric:tabular-nums}.empty{color:var(--muted)}.cont{color:var(--muted);font-size:12px}
.quote{display:block;border-left:3px solid var(--s-item);padding:1px 0 1px 10px;color:color-mix(in srgb,var(--str) 72%,var(--ink));quotes:none;font-style:italic}
.chain .concept{color:var(--ref);font-weight:600}.chain .rel{color:var(--rel);font-size:12.5px;letter-spacing:.03em}.arrow{color:var(--arrow);margin:0 6px}
.note{color:var(--com);font-style:italic;font-size:13px;padding:2px 0}.text{padding:2px 0}
.mark{padding:3px 8px;border-left:3px solid var(--line);margin:3px 0;font-size:13.5px}
.mark.good{border-color:var(--ok)}.mark.good b{color:var(--ok)}.mark.bad{border-color:var(--bad)}.mark.bad b{color:var(--bad)}
.loose{padding:2px 4px 6px}.nomatch{display:none;color:var(--muted);padding:20px}
body.nocode .foot,body.nocode .colon{display:none}body.nocode .head{font:inherit;font-size:14px;background:none}
@media(max-width:820px){aside{display:none}main{padding:16px}}
@media print{aside,.bar{display:none}.card{break-inside:avoid;box-shadow:none}}
"""

_JS = """
(function(){var d=document,r=d.documentElement,b=d.body;
var dark=matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches;r.setAttribute('data-theme',dark?'dark':'light');
d.getElementById('theme').onclick=function(){r.setAttribute('data-theme',r.getAttribute('data-theme')==='dark'?'light':'dark')};
d.getElementById('code').onclick=function(){b.classList.toggle('nocode')};
var q=d.getElementById('q'),cards=[].slice.call(d.querySelectorAll('.card:not(.nested)')),nm=d.getElementById('nomatch');
q.oninput=function(){var t=q.value.trim().toLowerCase(),n=0;cards.forEach(function(c){var ok=!t||c.getAttribute('data-s').indexOf(t)>-1;c.style.display=ok?'':'none';if(ok)n++});
nm.style.display=(t&&!n)?'block':'none'};})();
"""

_PAGE = """<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="generator" content="Synesis Skill - project view"><title>{title} · {s_title}</title>
<style>{css}</style></head><body>
<div class="layout"><aside><h1>{title}</h1><div class="sub">{s_title}</div><h3>{s_files}</h3>{nav}</aside>
<main><div class="bar"><input id="q" type="search" placeholder="{s_search}" aria-label="{s_search}">
<button id="code" type="button">{s_code}</button><button id="theme" type="button">{s_theme}</button></div>
<p class="hint">{s_hint}</p>{body}<p class="nomatch" id="nomatch">{s_nomatch}</p></main></div>
<script>{js}</script></body></html>
"""
