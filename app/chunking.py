"""Structure-aware, hierarchical (parent/child) chunking for long PDFs.

Pipeline
  PDF -> per-page Markdown (pymupdf4llm: headings, tables, lists; plain text as fallback)
      -> units: heading / text / table (each unit knows its page)
      -> PARENTS: never cross a heading, approx. PARENT_CHARS long   (returned to Claude)
      -> CHILDREN: approx. CHILD_CHARS, sentence-aligned, overlap of CHILD_OVERLAP sentences;
                   tables split by rows with the header row repeated  (embedded and searched)

Small children give precise matches. The parent gives Claude enough context to answer.
"""
import os
import re

import fitz  # PyMuPDF

PARENT_CHARS = int(os.environ.get("RAG_PARENT_CHARS", "2500"))
CHILD_CHARS = int(os.environ.get("RAG_CHILD_CHARS", "700"))
CHILD_OVERLAP = int(os.environ.get("RAG_CHILD_OVERLAP_SENTENCES", "1"))
USE_MARKDOWN = os.environ.get("RAG_USE_MARKDOWN", "0") == "1"   # 1 = pymupdf4llm Markdown (better tables, much slower)


# ---------------------------------------------------------------- extraction

def _clean(t: str) -> str:
    t = t.replace("\r", "")
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)          # image placeholders
    t = re.sub(r"(\w)-\n(\w)", r"\1\2", t)               # hyphenated line breaks
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def _toc_paths(toc: list, n_pages: int) -> list[str]:
    marks = sorted((p, lvl, title.strip()) for lvl, title, p in toc if p >= 1)
    out, stack, mi = [], [], 0
    for pno in range(1, n_pages + 1):
        while mi < len(marks) and marks[mi][0] <= pno:
            _, lvl, title = marks[mi]
            stack = stack[: lvl - 1] + [title]
            mi += 1
        out.append(" > ".join(stack))
    return out


def extract_pages(pdf_path, log=print) -> tuple[list[dict], bool, bool]:
    """Returns (pages, has_toc, used_markdown). page = {page, section, text}."""
    with fitz.open(pdf_path) as doc:
        n = doc.page_count
        toc = doc.get_toc(simple=True)
        md = None
        if USE_MARKDOWN:
            try:
                import pymupdf4llm
                res = pymupdf4llm.to_markdown(doc, page_chunks=True, show_progress=False)
                if len(res) == n:
                    md = [r.get("text", "") for r in res]
                else:
                    log(f"pymupdf4llm returned {len(res)} pages, expected {n}; using plain text")
            except Exception as e:  # noqa: BLE001
                log(f"pymupdf4llm failed ({e}); using plain text")
        if md is None:
            md = ["\n\n".join(b[4] for b in page.get_text("blocks", sort=True)
                              if b[6] == 0 and b[4].strip()) for page in doc]
    paths = _toc_paths(toc, n)
    pages = [{"page": i + 1, "section": paths[i], "text": _clean(md[i])} for i in range(n)]
    return pages, bool(toc), md is not None and USE_MARKDOWN


# ---------------------------------------------------------------- units

_HEAD = re.compile(r"^(#{1,6})\s+(.*)$")
_TABLE_SEP = re.compile(r"^\|[\s:\-|]+\|$")
_LIST = re.compile(r"^([-*•·▪]|\d{1,3}[.)]|[a-zA-Z][.)])\s+")
_SENT = re.compile(r"(?<=[.!?؟])\s+(?=[^a-z])")


def page_units(text: str, page: int) -> list[dict]:
    units, para, lines, i = [], [], text.split("\n"), 0

    def flush():
        if para:
            t = "\n".join(para).strip()
            if t:
                units.append({"kind": "text", "text": t, "page": page})
            para.clear()

    while i < len(lines):
        s = lines[i].strip()
        m = _HEAD.match(s)
        if m:
            flush()
            title = re.sub(r"[*_`]+", "", m.group(2)).strip()
            if title:
                units.append({"kind": "heading", "text": title, "level": len(m.group(1)), "page": page})
            i += 1
            continue
        if s.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            units.append({"kind": "table", "text": "\n".join(rows), "page": page})
            continue
        if s:
            para.append(s)
        else:
            flush()
        i += 1
    flush()
    return units


def sentences(par: str, with_lines: bool = False):
    """Logical lines (list items kept separate, wrapped lines joined) -> sentences.
    with_lines=True returns (line_no, sentence) pairs."""
    logical = []
    for ln in par.split("\n"):
        ln = ln.strip()
        if not ln:
            continue
        if logical and not _LIST.match(ln):
            logical[-1] += " " + ln
        else:
            logical.append(ln)
    out = []
    for n, ln in enumerate(logical):
        out.extend((n, s) if with_lines else s for s in _SENT.split(ln) if s.strip())
    return out


def _hard_split(s: str, size: int) -> list[str]:
    out = []
    while len(s) > size:
        cut = s.rfind(" ", 0, size)
        cut = cut if cut > size // 2 else size
        out.append(s[:cut].strip())
        s = s[cut:].strip()
    if s:
        out.append(s)
    return out


def split_table(table: str, size: int) -> list[str]:
    rows = table.split("\n")
    header = rows[:2] if len(rows) > 1 and _TABLE_SEP.match(rows[1]) else rows[:1]
    body = rows[len(header):]
    if not body:
        return _hard_split(table, size)
    hlen = sum(len(r) + 1 for r in header)
    parts, cur, cur_len = [], [], hlen
    for r in body:
        if cur and cur_len + len(r) + 1 > size:
            parts.append("\n".join(header + cur))
            cur, cur_len = [], hlen
        cur.append(r)
        cur_len += len(r) + 1
    if cur:
        parts.append("\n".join(header + cur))
    return parts


# ---------------------------------------------------------------- parents

def build_parents(pages: list[dict], has_toc: bool) -> list[dict]:
    parents: list[dict] = []
    cur: list[dict] = []
    cur_len = 0
    section = ""
    toc_section = None
    md_stack: list[str] = []

    def close():
        nonlocal cur, cur_len
        if any(u["kind"] != "heading" for u in cur):
            parents.append({"section": section, "units": cur})
        cur, cur_len = [], 0

    def add(u):
        nonlocal cur_len
        if cur_len + len(u["text"]) > PARENT_CHARS and any(x["kind"] != "heading" for x in cur):
            close()
        cur.append(u)
        cur_len += len(u["text"])

    for pg in pages:
        if has_toc and pg["section"] != toc_section:
            close()
            toc_section = section = pg["section"]
        for u in page_units(pg["text"], pg["page"]):
            if u["kind"] == "heading":
                close()
                if has_toc:
                    base = toc_section or ""
                    section = base if u["text"] in base else (f"{base} > {u['text']}" if base else u["text"])
                else:
                    md_stack = md_stack[: u["level"] - 1] + [u["text"]]
                    section = " > ".join(md_stack)
                cur, cur_len = [u], len(u["text"])
            elif u["kind"] == "table" and len(u["text"]) > PARENT_CHARS:
                close()
                for part in split_table(u["text"], PARENT_CHARS):
                    parents.append({"section": section, "units": [{**u, "text": part}]})
            elif u["kind"] == "text" and len(u["text"]) > PARENT_CHARS:
                buf = ""
                for s in sentences(u["text"]):
                    for piece in _hard_split(s, PARENT_CHARS):
                        if buf and len(buf) + len(piece) + 1 > PARENT_CHARS:
                            add({**u, "text": buf})
                            buf = ""
                        buf = f"{buf} {piece}".strip()
                if buf:
                    add({**u, "text": buf})
            else:
                add(u)
    close()

    for p in parents:
        p["text"] = "\n\n".join(("## " + u["text"]) if u["kind"] == "heading" else u["text"] for u in p["units"])
        content = [u for u in p["units"] if u["kind"] != "heading"]
        p["page_start"] = min(u["page"] for u in content)
        p["page_end"] = max(u["page"] for u in content)
    return parents


# ---------------------------------------------------------------- children

def _pack(items: list[tuple], size: int, overlap: int) -> list[list[tuple]]:
    windows, i = [], 0
    while i < len(items):
        j, total = i, 0
        while j < len(items) and (j == i or total + len(items[j][0]) + 1 <= size):
            total += len(items[j][0]) + 1
            j += 1
        windows.append(items[i:j])
        if j >= len(items):
            break
        i = max(j - overlap, i + 1)
    return windows


def build_children(parent: dict) -> list[dict]:
    children, items = [], []          # items: (sentence, page, (unit_no, line_no))

    def flush():
        for w in _pack(items, CHILD_CHARS, CHILD_OVERLAP):
            text, last_par = "", None
            for s, _, par in w:
                text += s if last_par is None else ((" " if par == last_par else "\n") + s)
                last_par = par
            children.append({"kind": "text", "text": text,
                             "page_start": min(x[1] for x in w), "page_end": max(x[1] for x in w)})
        items.clear()

    for k, u in enumerate(parent["units"]):
        if u["kind"] == "heading":
            continue
        if u["kind"] == "table":
            flush()
            for part in split_table(u["text"], CHILD_CHARS):
                children.append({"kind": "table", "text": part,
                                 "page_start": u["page"], "page_end": u["page"]})
            continue
        for line_no, s in sentences(u["text"], with_lines=True):
            for piece in _hard_split(s, CHILD_CHARS):
                items.append((piece, u["page"], (k, line_no)))
    flush()
    return children


def chunk_document(pages: list[dict], has_toc: bool) -> list[dict]:
    """Returns parents, each with a 'children' list."""
    parents = build_parents(pages, has_toc)
    for p in parents:
        p["children"] = build_children(p)
    return [p for p in parents if p["children"]]
