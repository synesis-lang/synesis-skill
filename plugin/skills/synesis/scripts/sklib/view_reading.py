# Copyright 2026 Christian Maciel De Britto
# SPDX-License-Identifier: Apache-2.0
"""Two tabs of the project view that replace the VS Code explorer for reading and navigating.

- **Reading**: each source's text (the run's copy, `fontes/<ref>.txt` or the `.bib` abstract, the
  same text `anchor` checks) with every QUOTATION highlighted, and the source's ITEMs beside it.
  A highlight links to its ITEM and back. Positions come from the same normalization `anchor`
  uses; if the text cannot be aligned exactly, the source is shown without highlights (never an
  approximate highlight), and excerpts not located in the text are listed apart.
- **Navigate**: reference -> its ITEMs; relation -> the chains that use it; ontology topic ->
  concepts -> number of ITEMs. Concepts and relations keep the page's hover help (`data-c`,
  `data-r`), which already lists where a concept is used.

Read-only and offline like the rest of the page; in a large project only the selected sources
are shown (the counts of the Navigate tab always cover the whole project).
"""
import html
import re
import unicodedata
from typing import Any, Dict, List, Optional, Set, Tuple

from . import anchor as anchor_mod

E = html.escape

TEXT: Dict[str, Dict[str, str]] = {
    "en": {"no_conc": "No concept in the ontology yet: topics appear after the ontology is built.", "read": "Reading", "nav": "Navigate",
           "read_intro": "Each source with its annotated excerpts highlighted. Click a highlight to see its annotation; click an annotation to find its excerpt.",
           "items": "Annotations of this source", "go_card": "see the block", "go_text": "find in the text",
           "nf": "Excerpts not located in this text", "no_align": "This text could not be aligned with the check of excerpts, so nothing is highlighted; the annotations are listed beside it.",
           "no_quote": "no excerpt", "empty": "No source with text and annotations yet.",
           "hidden": "{n} more source(s) are outside this view of a large project.",
           "refs": "References", "rels": "Relations", "topics": "Ontology topics", "no_topic": "(no topic)",
           "n_items": "{n} annotation(s)", "n_chains": "{n} chain(s)", "n_conc": "{n} concept(s)",
           "nav_intro": "Go from a reference to its annotations, from a relation to its chains, from a topic to its concepts. Hover a concept for where it is used.",
           "out": "outside this view", "no_rel": "No chains yet.", "no_top": "The template has no ontology topic field."},
    "pt": {"no_conc": "Ainda não há conceitos na ontologia: os tópicos aparecem depois que a ontologia é construída.", "read": "Leitura", "nav": "Navegar",
           "read_intro": "Cada fonte com os trechos anotados destacados. Clique num destaque para ver a anotação; clique numa anotação para achar o trecho.",
           "items": "Anotações desta fonte", "go_card": "ver o bloco", "go_text": "achar no texto",
           "nf": "Trechos não localizados neste texto", "no_align": "Não foi possível alinhar este texto com a conferência dos trechos, então nada é destacado; as anotações estão listadas ao lado.",
           "no_quote": "sem trecho", "empty": "Ainda não há fonte com texto e anotações.",
           "hidden": "Mais {n} fonte(s) ficam fora desta visão de um projeto grande.",
           "refs": "Referências", "rels": "Relações", "topics": "Tópicos da ontologia", "no_topic": "(sem tópico)",
           "n_items": "{n} anotação(ões)", "n_chains": "{n} cadeia(s)", "n_conc": "{n} conceito(s)",
           "nav_intro": "Vá de uma referência às suas anotações, de uma relação às suas cadeias, de um tópico aos seus conceitos. Passe o mouse num conceito para ver onde é usado.",
           "out": "fora desta visão", "no_rel": "Ainda não há cadeias.", "no_top": "O template não tem campo de tópico da ontologia."},
    "es": {"no_conc": "Aún no hay conceptos en la ontología: los temas aparecen después de construirla.", "read": "Lectura", "nav": "Navegar",
           "read_intro": "Cada fuente con los fragmentos anotados resaltados. Haz clic en un resaltado para ver su anotación; haz clic en una anotación para encontrar su fragmento.",
           "items": "Anotaciones de esta fuente", "go_card": "ver el bloque", "go_text": "buscar en el texto",
           "nf": "Fragmentos no localizados en este texto", "no_align": "No fue posible alinear este texto con la verificación de fragmentos, así que no se resalta nada; las anotaciones se listan al lado.",
           "no_quote": "sin fragmento", "empty": "Aún no hay fuentes con texto y anotaciones.",
           "hidden": "{n} fuente(s) más quedan fuera de esta vista de un proyecto grande.",
           "refs": "Referencias", "rels": "Relaciones", "topics": "Temas de la ontología", "no_topic": "(sin tema)",
           "n_items": "{n} anotación(es)", "n_chains": "{n} cadena(s)", "n_conc": "{n} concepto(s)",
           "nav_intro": "Ve de una referencia a sus anotaciones, de una relación a sus cadenas, de un tema a sus conceptos. Pasa el ratón sobre un concepto para ver dónde se usa.",
           "out": "fuera de esta vista", "no_rel": "Aún no hay cadenas.", "no_top": "El template no tiene campo de tema de la ontología."},
    "fr": {"no_conc": "Pas encore de concept dans l’ontologie : les thèmes apparaissent une fois l’ontologie construite.", "read": "Lecture", "nav": "Naviguer",
           "read_intro": "Chaque source avec ses extraits annotés surlignés. Cliquez sur un surlignage pour voir son annotation ; cliquez sur une annotation pour retrouver son extrait.",
           "items": "Annotations de cette source", "go_card": "voir le bloc", "go_text": "trouver dans le texte",
           "nf": "Extraits non localisés dans ce texte", "no_align": "Ce texte n’a pas pu être aligné avec la vérification des extraits : rien n’est surligné ; les annotations sont listées à côté.",
           "no_quote": "sans extrait", "empty": "Aucune source avec texte et annotations pour l’instant.",
           "hidden": "{n} autre(s) source(s) sont hors de cette vue d’un grand projet.",
           "refs": "Références", "rels": "Relations", "topics": "Thèmes de l’ontologie", "no_topic": "(sans thème)",
           "n_items": "{n} annotation(s)", "n_chains": "{n} chaîne(s)", "n_conc": "{n} concept(s)",
           "nav_intro": "Allez d’une référence à ses annotations, d’une relation à ses chaînes, d’un thème à ses concepts. Survolez un concept pour voir où il est utilisé.",
           "out": "hors de cette vue", "no_rel": "Pas encore de chaînes.", "no_top": "Le template n’a pas de champ de thème de l’ontologie."},
    "de": {"no_conc": "Noch keine Konzepte in der Ontologie: Themen erscheinen, sobald die Ontologie erstellt ist.", "read": "Lesen", "nav": "Navigieren",
           "read_intro": "Jede Quelle mit hervorgehobenen annotierten Auszügen. Klicken Sie auf eine Hervorhebung, um ihre Annotation zu sehen; klicken Sie auf eine Annotation, um ihren Auszug zu finden.",
           "items": "Annotationen dieser Quelle", "go_card": "Block ansehen", "go_text": "im Text finden",
           "nf": "In diesem Text nicht gefundene Auszüge", "no_align": "Dieser Text ließ sich nicht mit der Prüfung der Auszüge abgleichen, daher ist nichts hervorgehoben; die Annotationen stehen daneben.",
           "no_quote": "kein Auszug", "empty": "Noch keine Quelle mit Text und Annotationen.",
           "hidden": "{n} weitere Quelle(n) liegen außerhalb dieser Ansicht eines großen Projekts.",
           "refs": "Referenzen", "rels": "Relationen", "topics": "Themen der Ontologie", "no_topic": "(ohne Thema)",
           "n_items": "{n} Annotation(en)", "n_chains": "{n} Kette(n)", "n_conc": "{n} Konzept(e)",
           "nav_intro": "Gehen Sie von einer Referenz zu ihren Annotationen, von einer Relation zu ihren Ketten, von einem Thema zu seinen Konzepten. Fahren Sie über ein Konzept, um zu sehen, wo es verwendet wird.",
           "out": "außerhalb dieser Ansicht", "no_rel": "Noch keine Ketten.", "no_top": "Das Template hat kein Themenfeld der Ontologie."},
    "it": {"no_conc": "Ancora nessun concetto nell’ontologia: i temi compaiono dopo che l’ontologia è stata costruita.", "read": "Lettura", "nav": "Naviga",
           "read_intro": "Ogni fonte con i brani annotati evidenziati. Clicca un’evidenziazione per vedere la sua annotazione; clicca un’annotazione per trovare il suo brano.",
           "items": "Annotazioni di questa fonte", "go_card": "vedi il blocco", "go_text": "trova nel testo",
           "nf": "Brani non trovati in questo testo", "no_align": "Non è stato possibile allineare questo testo con il controllo dei brani, quindi nulla è evidenziato; le annotazioni sono elencate a lato.",
           "no_quote": "senza brano", "empty": "Ancora nessuna fonte con testo e annotazioni.",
           "hidden": "Altre {n} fonte/i restano fuori da questa vista di un progetto grande.",
           "refs": "Riferimenti", "rels": "Relazioni", "topics": "Temi dell’ontologia", "no_topic": "(senza tema)",
           "n_items": "{n} annotazione/i", "n_chains": "{n} catena/e", "n_conc": "{n} concetto/i",
           "nav_intro": "Vai da un riferimento alle sue annotazioni, da una relazione alle sue catene, da un tema ai suoi concetti. Passa il mouse su un concetto per vedere dove è usato.",
           "out": "fuori da questa vista", "no_rel": "Ancora nessuna catena.", "no_top": "Il template non ha un campo tema dell’ontologia."},
    "zh": {"no_conc": "本体中还没有概念：构建本体后才会显示主题。", "read": "阅读", "nav": "导航",
           "read_intro": "每个来源及其标注的摘录高亮显示。点击高亮可查看其标注；点击标注可找到其摘录。",
           "items": "此来源的标注", "go_card": "查看代码块", "go_text": "在文本中查找",
           "nf": "未在此文本中找到的摘录", "no_align": "此文本无法与摘录核对结果对齐，因此不做高亮；标注列在旁边。",
           "no_quote": "无摘录", "empty": "还没有带文本和标注的来源。",
           "hidden": "另有 {n} 个来源不在此大型项目视图中。",
           "refs": "参考文献", "rels": "关系", "topics": "本体主题", "no_topic": "（无主题）",
           "n_items": "{n} 条标注", "n_chains": "{n} 条链", "n_conc": "{n} 个概念",
           "nav_intro": "从参考文献到其标注，从关系到其链，从主题到其概念。将鼠标悬停在概念上可查看其用途。",
           "out": "不在此视图中", "no_rel": "还没有链。", "no_top": "模板没有本体主题字段。"},
}

CSS = """
.rd-src{margin:0 0 22px;border:1px solid var(--line);border-radius:10px;background:var(--card)}
.rd-src>summary{padding:10px 14px;cursor:pointer;font-weight:600}
.rd-grid{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:16px;padding:0 14px 14px}
@media (max-width:900px){.rd-grid{grid-template-columns:1fr}}
.rd-text{white-space:pre-wrap;line-height:1.65;max-height:70vh;overflow:auto;padding-right:6px}
.rd-text mark.q{background:color-mix(in srgb,var(--accent) 24%,transparent);color:inherit;border-radius:3px;padding:0 1px;
box-shadow:inset 0 -2px 0 color-mix(in srgb,var(--accent) 70%,transparent)}
.rd-text a.qa{color:inherit;text-decoration:none}.rd-text a.qa+a.qa mark.q{margin-left:2px}
.rd-text a.qa:hover mark.q,.rd-text a.qa:focus mark.q{outline:2px solid var(--accent)}
.rd-items{max-height:70vh;overflow:auto}.rd-items h4{margin:0 0 8px}
.rd-it{border-left:3px solid var(--line);padding:6px 10px;margin:0 0 10px}.rd-it:target,.rd-it:focus{border-left-color:var(--accent);outline:none}
.rd-it .rq{font-style:italic;margin:2px 0}.rd-it .rl{font-size:.85em;display:flex;gap:12px;flex-wrap:wrap;margin-top:4px}
.rd-it .rl a,.nv a{color:var(--accent)}
.rd-nf{margin:6px 14px 14px;padding:8px 10px;border-radius:8px;background:color-mix(in srgb,#b45309 10%,transparent)}
.nv h2{margin:18px 0 8px}.nv ul{list-style:none;padding:0;margin:0}.nv li{padding:5px 0;border-bottom:1px solid var(--line)}
.nv details summary{cursor:pointer}.nv .ch{margin:4px 0 4px 18px;font-size:.92em}.nv .muted{opacity:.7}
"""


# ------------------------------------------------------------------ alignment
def aligned(text: str) -> Optional[Tuple[str, List[int]]]:
    """The text as `anchor.normalize` makes it, with the original index of every character.
    None when this step-by-step version differs from `anchor.normalize` (no approximate positions)."""
    chars: List[Tuple[str, int]] = []
    for i, c in enumerate(text):
        for ch in unicodedata.normalize("NFKC", c):
            if ch != "­":
                chars.append((ch, i))
    s = "".join(c for c, _ in chars)
    drop: Set[int] = set()
    for m in re.finditer(r"(\w)-\s*\n\s*(\w)", s):          # hyphenated line break joined, as anchor does
        drop.update(range(m.end(1), m.start(2)))
    table = {**anchor_mod._QUOTES, **anchor_mod._DASHES}
    out: List[Tuple[str, int]] = []
    for k, (c, i) in enumerate(chars):
        if k in drop:
            continue
        if c == "…":
            out += [(".", i)] * 3
        else:
            out.append((table.get(c, c), i))
    norm: List[str] = []
    idx: List[int] = []
    for c, i in out:
        if c.isspace() or re.match(r"\s", c):
            if norm and norm[-1] == " ":
                continue
            norm.append(" ")
            idx.append(i)
        else:
            norm.append(c)
            idx.append(i)
    while norm and norm[0] == " ":
        norm.pop(0)
        idx.pop(0)
    while norm and norm[-1] == " ":
        norm.pop()
        idx.pop()
    result = "".join(norm)
    return (result, idx) if result == anchor_mod.normalize(text) else None


def spans(text: str, excerpts: List[Tuple[str, str]]) -> Tuple[Optional[List[Tuple[int, int, str]]], List[str]]:
    """(start, end, key) in the ORIGINAL text for each excerpt found (first occurrence), and the keys
    not found. With a text that cannot be aligned: (None, every key)."""
    a = aligned(text)
    if a is None:
        return None, [k for _, k in excerpts]
    norm, idx = a
    found, missing = [], []
    for ex, key in excerpts:
        needle = anchor_mod.normalize(anchor_mod._strip_outer_quotes(ex))
        p = norm.find(needle) if needle else -1
        if p < 0:
            missing.append(key)
        else:
            found.append((idx[p], idx[p + len(needle) - 1] + 1, key))
    return found, missing


def marked(text: str, found: List[Tuple[int, int, str]], prefix: str, item_of: Dict[str, str]) -> str:
    """Escaped text with <mark> over every found span; overlaps become one mark naming all ITEMs.
    Every excerpt gets an anchor `<prefix>q-<key>` where it starts; a mark links to its first ITEM."""
    cuts = sorted({0, len(text), *[s for s, _, _ in found], *[e for _, e, _ in found]})
    parts = []
    for a, b in zip(cuts, cuts[1:]):
        parts += [f'<span id="{prefix}q-{E(k)}"></span>' for s, _, k in found if s == a]
        keys = [k for s, e, k in found if s <= a and b <= e]
        seg = E(text[a:b])
        if keys:
            items = list(dict.fromkeys(item_of.get(k, k) for k in keys))
            parts.append(f'<a class="qa" href="#{prefix}i-{E(items[0])}"><mark class="q" '
                         f'title="{E(", ".join(items))}">{seg}</mark></a>')
        else:
            parts.append(seg)
    return "".join(parts)


# ------------------------------------------------------------------ values
def _concept(name: str) -> str:
    return f'<span class="pill" data-c="{E(name)}" tabindex="0">{E(name)}</span>'


def _chain(hops: Any, field: str) -> str:
    if not isinstance(hops, list):
        return E(str(hops))
    out = []
    for h in hops:
        if isinstance(h, dict):
            out.append(f'<span class="concept" data-c="{E(str(h.get("from", "")))}" tabindex="0">{E(str(h.get("from", "")))}</span> → '
                       f'<span class="rel" data-r="{E(str(h.get("relation", "")))}" data-rf="{E(field)}" tabindex="0">{E(str(h.get("relation", "")))}</span> → '
                       f'<span class="concept" data-c="{E(str(h.get("to", "")))}" tabindex="0">{E(str(h.get("to", "")))}</span>')
    return "; ".join(out)


def card_id(rel: str, line: Any) -> str:
    return f"c-{re.sub(r'[^a-z0-9]+', '-', str(rel).lower())}-{line}"


def _ids(item: Dict[str, Any]) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", str(item.get("id", "")))


# ------------------------------------------------------------------ the two tabs
def reading(lang: str, base, analytic: Dict[str, Any], types: Dict[str, str], keys: Optional[Set[str]],
            rendered: Set[str]) -> Tuple[List[str], str, int, Dict[str, str]]:
    """(nav links, body, sources shown, {reference key: anchor id}) of the Reading tab."""
    t = TEXT.get(lang, TEXT["en"])
    corpus = (analytic or {}).get("corpus") or []
    qfields = [f for f, ty in types.items() if ty == "QUOTATION"]
    code_f = [f for f, ty in types.items() if ty == "CODE"]
    chain_f = [f for f, ty in types.items() if ty == "CHAIN"]
    by_file = anchor_mod.run_sources(base)
    fallback = anchor_mod.source_texts(base, analytic)
    groups: Dict[str, Dict[str, Any]] = {}
    for it in corpus:
        ref = str(it.get("source_ref", "")).lstrip("@")
        k = anchor_mod._ref_key(ref)
        tr = it.get("traceability") or {}
        src = (by_file.get(tr.get("file") or "") or {}).get(k) or fallback.get(k)
        if src is None:
            continue
        g = groups.setdefault(k, {"ref": ref, "text": src["text"], "items": []})
        g["items"].append(it)
    nav, body, hidden, ids = [], [], 0, {}
    for k in sorted(groups, key=lambda x: groups[x]["ref"].casefold()):
        if keys is not None and k not in keys:
            hidden += 1
            continue
        g = groups[k]
        pre = f"r{len(nav)}-"
        excerpts, item_of = [], {}
        for it in g["items"]:
            for f in qfields:
                v = (it.get("data") or {}).get(f)
                for n, ex in enumerate(x for x in (v if isinstance(v, list) else [v]) if x):
                    key = _ids(it) + (f"~{f}~{n}" if (n or len(qfields) > 1) else "")
                    excerpts.append((str(ex), key))
                    item_of[key] = _ids(it)
        found, missing = spans(g["text"], excerpts)
        text_html = marked(g["text"], found, pre, item_of) if found is not None else E(g["text"])
        missing = list(dict.fromkeys(item_of.get(k, k) for k in missing))
        rows = []
        for it in g["items"]:
            iid, data = _ids(it), it.get("data") or {}
            quote = next((str(data[f][0] if isinstance(data[f], list) else data[f]) for f in qfields if data.get(f)), "")
            codes = [c for f in code_f for c in (data.get(f) or [])]
            chains = [_chain(data[f], f) for f in chain_f if data.get(f)]
            tr = it.get("traceability") or {}
            cid = card_id(tr.get("file", ""), tr.get("line", ""))
            links = []
            first = next((key for _, _, key in sorted(found or []) if item_of.get(key) == iid), None)
            if first:
                links.append(f'<a href="#{pre}q-{E(first)}">{E(t["go_text"])}</a>')
            if cid in rendered:
                links.append(f'<a href="#{cid}">{E(t["go_card"])} ({E(str(tr.get("file", "")))}:{E(str(tr.get("line", "")))})</a>')
            rows.append(f'<div class="rd-it" id="{pre}i-{E(iid)}" tabindex="-1">'
                        f'<div class="rq">{E(quote) if quote else E(t["no_quote"])}</div>'
                        + (f'<div>{"".join(_concept(c) for c in codes)}</div>' if codes else "")
                        + "".join(f"<div>{c}</div>" for c in chains)
                        + f'<div class="rl">{"".join(links)}</div></div>')
        note = ""
        if found is None:
            note = f'<p class="rd-nf">{E(t["no_align"])}</p>'
        elif missing:
            note = f'<p class="rd-nf"><b>{E(t["nf"])}:</b> {E(", ".join(missing))}</p>'
        anchor_id = f"rd-{re.sub(r'[^a-z0-9]+', '-', k)}"
        ids[k] = anchor_id
        nav.append(f'<a href="#{anchor_id}"><span>@{E(g["ref"])}</span><small>{E(t["n_items"].format(n=len(g["items"])))}</small></a>')
        body.append(f'<details class="rd-src" id="{anchor_id}" open><summary>@{E(g["ref"])} · '
                    f'{E(t["n_items"].format(n=len(g["items"])))}</summary>{note}<div class="rd-grid">'
                    f'<div class="rd-text">{text_html}</div><div class="rd-items"><h4>{E(t["items"])}</h4>{"".join(rows)}</div>'
                    f'</div></details>')
    intro = f'<p class="muted">{E(t["read_intro"])}</p>'
    if hidden:
        intro += f'<p class="muted small depth-tab">{E(t["hidden"].format(n=hidden))}</p>'
    if not body:
        body = [f'<p class="muted">{E(t["empty"])}</p>']
    return nav, intro + "".join(body), len(nav), ids


def navigate(lang: str, analytic: Dict[str, Any], types: Dict[str, str], concepts: Dict[str, Any],
             fields: Dict[str, Dict[str, Any]], rendered: Set[str], read_ids: Dict[str, str]) -> Tuple[List[str], str]:
    """(nav links, body) of the Navigate tab. Counts cover the whole project."""
    t = TEXT.get(lang, TEXT["en"])
    corpus = (analytic or {}).get("corpus") or []
    chain_f = [f for f, ty in types.items() if ty == "CHAIN"]

    def item_link(it: Dict[str, Any], label: str) -> str:
        tr = it.get("traceability") or {}
        cid = card_id(tr.get("file", ""), tr.get("line", ""))
        if cid in rendered:
            return f'<a href="#{cid}">{E(label)}</a>'
        return f'{E(label)} <span class="muted">({E(t["out"])})</span>'

    refs: Dict[str, List[Dict[str, Any]]] = {}
    for it in corpus:
        refs.setdefault(str(it.get("source_ref", "")).lstrip("@"), []).append(it)
    li = []
    for ref in sorted(refs, key=str.casefold):
        lst = refs[ref]
        rid = read_ids.get(ref.casefold())
        head = f'<a href="#{rid}">@{E(ref)}</a>' if rid else f"@{E(ref)}"
        inner = "".join(f'<div class="ch">{item_link(it, (it.get("traceability") or {}).get("file", "") + ":" + str((it.get("traceability") or {}).get("line", "")))}</div>' for it in lst)
        li.append(f'<li><details><summary>{head} · {E(t["n_items"].format(n=len(lst)))}</summary>{inner}</details></li>')
    refs_html = f'<h2 id="nv-refs">{E(t["refs"])}</h2><ul>{"".join(li)}</ul>'

    rels: Dict[Tuple[str, str], List[Tuple[Dict[str, Any], Dict[str, Any]]]] = {}
    for it in corpus:
        for f in chain_f:
            for h in (it.get("data") or {}).get(f) or []:
                if isinstance(h, dict) and h.get("relation"):
                    rels.setdefault((f, str(h["relation"])), []).append((it, h))
    li = []
    for (f, r) in sorted(rels, key=lambda x: (-len(rels[x]), x[1])):
        lst = rels[(f, r)]
        inner = "".join(
            f'<div class="ch"><span class="concept" data-c="{E(str(h.get("from", "")))}" tabindex="0">{E(str(h.get("from", "")))}</span> → '
            f'{E(r)} → <span class="concept" data-c="{E(str(h.get("to", "")))}" tabindex="0">{E(str(h.get("to", "")))}</span> · '
            f'{item_link(it, "@" + str(it.get("source_ref", "")).lstrip("@"))}</div>' for it, h in lst)
        li.append(f'<li><details><summary><span class="rel" data-r="{E(r)}" data-rf="{E(f)}" tabindex="0">{E(r)}</span> · '
                  f'{E(t["n_chains"].format(n=len(lst)))}</summary>{inner}</details></li>')
    rels_html = f'<h2 id="nv-rels">{E(t["rels"])}</h2>' + (f'<ul>{"".join(li)}</ul>' if li else f'<p class="muted">{E(t["no_rel"])}</p>')

    topic = next((k for k, v in fields.items() if v.get("t") == "TOPIC" and v.get("s") == "ONTOLOGY"), None)
    if topic:
        by_topic: Dict[str, List[str]] = {}
        for name, c in concepts.items():
            val = next((v for k, v in c.get("f", []) if k == topic), "") or t["no_topic"]
            by_topic.setdefault(val, []).append(name)
        li = []
        for top in sorted(by_topic, key=lambda x: (x == t["no_topic"], x.casefold())):
            names = sorted(by_topic[top], key=lambda n: (-concepts[n].get("n", 0), n))
            inner = "".join(f'<div class="ch">{_concept(n)} <span class="muted">{E(t["n_items"].format(n=concepts[n].get("n", 0)))}</span></div>' for n in names)
            li.append(f'<li><details><summary>{E(top)} · {E(t["n_conc"].format(n=len(names)))}</summary>{inner}</details></li>')
        topics_html = f'<h2 id="nv-topics">{E(t["topics"])}</h2>' + (
            f'<ul>{"".join(li)}</ul>' if li else f'<p class="muted">{E(t["no_conc"])}</p>')
    else:
        topics_html = f'<h2 id="nv-topics">{E(t["topics"])}</h2><p class="muted">{E(t["no_top"])}</p>'

    nav = [f'<a href="#nv-refs"><span>{E(t["refs"])}</span><small>{len(refs)}</small></a>',
           f'<a href="#nv-rels"><span>{E(t["rels"])}</span><small>{len(rels)}</small></a>',
           f'<a href="#nv-topics"><span>{E(t["topics"])}</span></a>']
    return nav, f'<section class="nv"><p class="muted">{E(t["nav_intro"])}</p>{refs_html}{rels_html}{topics_html}</section>'
