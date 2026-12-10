#!/usr/bin/env python3
"""MCP Server for Beckhoff SPT Application Framework Documentation.

Exposes the LLM-optimized Markdown corpus in `../llm-docs` and `../llms.txt`
via Model Context Protocol (stdio transport) using `mcp.server.fastmcp.FastMCP`.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from mcp.server.fastmcp import FastMCP

DOCS_ROOT = Path(__file__).resolve().parent.parent
LLM_DOCS_DIR = DOCS_ROOT / "llm-docs"
CATALOG_PATH = LLM_DOCS_DIR / "catalog.json"
LLMS_TXT_PATH = DOCS_ROOT / "llms.txt"

mcp = FastMCP(
    "spt-docs",
    instructions=(
        "Beckhoff TwinCAT SPT Application Framework (V4) documentation server. "
        "Use `lookup_symbol` for FB_*/I_*/ST_*/E_*/F_* API definitions, "
        "`search_docs` to find concepts/guides/examples, `list_pages` to browse "
        "a library, and `get_doc` to read a specific page or section."
    ),
)


@dataclass
class SectionRecord:
    path: str
    title: str
    category: str
    heading: str
    heading_path: str
    anchor: str
    level: int
    start_line: int  # 1-based line in full file
    end_line: int    # 1-based inclusive
    text: str
    tokens: dict[str, int]
    length: int


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def slugify(text: str) -> str:
    s = text.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s]+", "-", s)
    return s.strip("-")


class DocsIndex:
    def __init__(self) -> None:
        self.catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        self.pages_by_path: dict[str, dict] = {
            p["path"]: p for p in self.catalog.get("pages", [])
        }
        self.symbols: list[dict] = self.catalog.get("symbols", [])
        self.sections: list[SectionRecord] = []
        self.doc_freq: dict[str, int] = {}
        self.avg_len: float = 1.0
        self._build_section_index()

    def _build_section_index(self) -> None:
        total_len = 0
        for page in self.catalog.get("pages", []):
            rel_path = page["path"]
            full_path = LLM_DOCS_DIR / rel_path
            if not full_path.exists():
                continue
            lines = full_path.read_text(encoding="utf-8").splitlines()

            # Skip YAML frontmatter
            idx = 0
            if lines and lines[0].strip() == "---":
                idx = 1
                while idx < len(lines) and lines[idx].strip() != "---":
                    idx += 1
                idx += 1

            in_fence = False
            heading_stack: list[tuple[int, str]] = []
            cur_heading = page["title"]
            cur_level = 1
            cur_anchor = ""
            cur_start = idx + 1
            cur_buf: list[str] = []

            def flush_sec(end_line_1based: int) -> None:
                body = "\n".join(cur_buf).strip()
                if not body and cur_heading == page["title"]:
                    return
                hpath = " > ".join(h[1] for h in heading_stack) if heading_stack else cur_heading
                toks = tokenize(f"{page['title']} {hpath} {body}")
                tf: dict[str, int] = {}
                for t in toks:
                    tf[t] = tf.get(t, 0) + 1
                for t in tf:
                    self.doc_freq[t] = self.doc_freq.get(t, 0) + 1
                rec = SectionRecord(
                    path=rel_path,
                    title=page["title"],
                    category=page["category"],
                    heading=cur_heading,
                    heading_path=hpath,
                    anchor=cur_anchor or slugify(cur_heading),
                    level=cur_level,
                    start_line=cur_start,
                    end_line=max(cur_start, end_line_1based),
                    text=body,
                    tokens=tf,
                    length=max(1, len(toks)),
                )
                self.sections.append(rec)

            for i in range(idx, len(lines)):
                ln = lines[i]
                if ln.startswith("```"):
                    in_fence = not in_fence
                    cur_buf.append(ln)
                    continue
                if not in_fence:
                    m = re.match(r"^(#{1,6})\s+(.*)$", ln)
                    if m:
                        flush_sec(i)  # previous line 1-based is i
                        lvl = len(m.group(1))
                        htitle = m.group(2).strip()
                        while heading_stack and heading_stack[-1][0] >= lvl:
                            heading_stack.pop()
                        heading_stack.append((lvl, htitle))
                        cur_heading = htitle
                        cur_level = lvl
                        cur_anchor = slugify(htitle)
                        cur_start = i + 1
                        cur_buf = []
                        continue
                cur_buf.append(ln)
            flush_sec(len(lines))

        if self.sections:
            total_len = sum(s.length for s in self.sections)
            self.avg_len = total_len / len(self.sections)

    def search(self, query: str, category: str = "", limit: int = 10) -> list[tuple[float, SectionRecord]]:
        q_norm = query.strip().lower()
        if not q_norm:
            return []
        q_tokens = tokenize(query)
        n_docs = max(1, len(self.sections))
        k1 = 1.5
        b = 0.75
        cat_filter = category.strip().lower()

        scored: list[tuple[float, SectionRecord]] = []
        for sec in self.sections:
            if cat_filter and sec.category.lower() != cat_filter:
                continue

            score = 0.0
            # BM25 over tokens
            for t in q_tokens:
                tf = sec.tokens.get(t, 0)
                if tf > 0:
                    df = self.doc_freq.get(t, 1)
                    idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
                    denom = tf + k1 * (1.0 - b + b * (sec.length / self.avg_len))
                    score += idf * (tf * (k1 + 1.0)) / denom

            if score <= 0.0 and q_norm not in sec.heading.lower() and q_norm not in sec.text.lower():
                continue

            # Exact / phrase / symbol boosts
            h_low = sec.heading.lower()
            hp_low = sec.heading_path.lower()
            t_low = sec.title.lower()
            if q_norm == h_low or q_norm == sec.anchor:
                score += 40.0
            elif q_norm in h_low:
                score += 18.0
            elif q_norm in hp_low:
                score += 10.0
            if q_norm in t_low:
                score += 6.0
            if len(q_tokens) > 1 and q_norm in sec.text.lower():
                score += 8.0

            if score > 0.0:
                scored.append((score, sec))

        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[: max(1, min(limit, 30))]


INDEX = DocsIndex()


def make_snippet(text: str, q_tokens: list[str], max_chars: int = 320) -> str:
    if not text:
        return ""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    best_idx = 0
    best_hits = -1
    for i, ln in enumerate(lines):
        low = ln.lower()
        hits = sum(1 for t in q_tokens if t in low)
        if hits > best_hits:
            best_hits = hits
            best_idx = i
    window = " ".join(lines[best_idx : best_idx + 4])
    if len(window) > max_chars:
        window = window[: max_chars - 3] + "..."
    return window


def resolve_doc_path(path: str) -> Optional[Path]:
    clean = path.strip().replace("\\", "/").lstrip("/")
    if clean.startswith("llm-docs/"):
        clean = clean[len("llm-docs/") :]
    if clean.endswith(".html"):
        clean = clean[:-5] + ".md"
    candidate = (LLM_DOCS_DIR / clean).resolve()
    try:
        candidate.relative_to(LLM_DOCS_DIR.resolve())
    except ValueError:
        return None
    if candidate.is_file():
        return candidate
    # Case-insensitive fallback
    target_low = clean.lower()
    for p in INDEX.pages_by_path:
        if p.lower() == target_low:
            return LLM_DOCS_DIR / p
    return None


def extract_symbol_block(rel_path: str, anchor: str, heading_name: str) -> tuple[str, int, int]:
    """Return full markdown for a symbol heading including its nested sub-headings (Properties, Methods)."""
    full = LLM_DOCS_DIR / rel_path
    lines = full.read_text(encoding="utf-8").splitlines()
    in_fence = False
    start_idx: Optional[int] = None
    start_level = 6

    target_slug = slugify(anchor or heading_name)
    target_low = heading_name.lower()

    for i, ln in enumerate(lines):
        if ln.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if not m:
            continue
        lvl = len(m.group(1))
        htxt = m.group(2).strip()
        hslug = slugify(htxt)
        if start_idx is None:
            if hslug == target_slug or htxt.lower() == target_low or htxt.lower().startswith(target_low + " "):
                start_idx = i
                start_level = lvl
        else:
            if lvl <= start_level:
                return "\n".join(lines[start_idx:i]), start_idx + 1, i
    if start_idx is not None:
        return "\n".join(lines[start_idx:]), start_idx + 1, len(lines)
    return "", 1, 1


@mcp.tool()
def get_overview() -> str:
    """Get the top-level SPT Application Framework documentation overview (llms.txt)."""
    if LLMS_TXT_PATH.exists():
        return LLMS_TXT_PATH.read_text(encoding="utf-8")
    return json.dumps(INDEX.catalog.get("categories", []), indent=2)


@mcp.tool()
def list_categories() -> str:
    """List all SPT documentation categories / libraries with page counts and descriptions."""
    lines = [
        f"# SPT Documentation Categories ({INDEX.catalog.get('page_count', 0)} pages, {INDEX.catalog.get('symbol_count', 0)} API symbols)",
        "",
        "| Category | Pages | Description |",
        "| --- | ---: | --- |",
    ]
    for c in INDEX.catalog.get("categories", []):
        lines.append(f"| `{c['name']}` | {c['page_count']} | {c['description']} |")
    return "\n".join(lines)


@mcp.tool()
def list_pages(category: str = "") -> str:
    """List documentation pages, optionally filtered by category (e.g. 'SPT_XTS', 'SPT_Base_Types')."""
    cat_filter = category.strip().lower()
    pages = [
        p for p in INDEX.catalog.get("pages", [])
        if not cat_filter or p["category"].lower() == cat_filter
    ]
    if not pages:
        avail = ", ".join(c["name"] for c in INDEX.catalog.get("categories", []))
        return f"No pages found for category '{category}'. Available categories: {avail}"

    lines = [f"Found {len(pages)} page(s):", ""]
    for p in pages:
        syms = ", ".join(f"`{s}`" for s in p["symbols"][:5])
        if len(p["symbols"]) > 5:
            syms += f" (+{len(p['symbols']) - 5})"
        sym_part = f" | Symbols: {syms}" if syms else ""
        lines.append(f"- **`{p['path']}`** — {p['title']} ({p['line_count']} lines){sym_part}")
        lines.append(f"  {p['summary']}")
    return "\n".join(lines)


@mcp.tool()
def search_docs(query: str, category: str = "", limit: int = 10) -> str:
    """Search across all SPT documentation sections, headings, code examples, and API symbols.

    Args:
        query: Search keywords, TwinCAT symbol name, or concept (e.g., 'FB_ComponentBase CyclicLogic', 'XTS station', 'PackML hold').
        category: Optional category filter (e.g., 'SPT_Base_Types', 'SPT_Components', 'SPT Training').
        limit: Max results to return (default 10, max 30).
    """
    results = INDEX.search(query=query, category=category, limit=limit)
    if not results:
        return f"No documentation matches found for '{query}'."

    q_tokens = tokenize(query)
    out = [f"Top {len(results)} match(es) for `{query}`:", ""]
    for rank, (score, sec) in enumerate(results, start=1):
        snippet = make_snippet(sec.text, q_tokens)
        out.append(
            f"### {rank}. {sec.heading_path} (`{sec.path}` lines {sec.start_line}-{sec.end_line}, score {score:.1f})"
        )
        out.append(f"- Category: `{sec.category}` | Page: {sec.title} | Section anchor: `#{sec.anchor}`")
        if snippet:
            out.append(f"- Snippet: {snippet}")
        out.append("")
    return "\n".join(out)


@mcp.tool()
def lookup_symbol(name: str, kind: str = "") -> str:
    """Look up a TwinCAT/SPT API symbol (Function Block, Interface, Struct, Enum, Function, Parameters).

    Args:
        name: Symbol name or partial name (e.g., 'FB_Component_XPU', 'I_PackML_BaseModule', 'ST_Cylinder').
        kind: Optional kind filter (e.g., 'FunctionBlock', 'Interface', 'Struct', 'Enum', 'Function').
    """
    q = name.strip().lower()
    k = kind.strip().lower()
    if not q:
        return "Please provide a symbol name."

    exact = [
        s for s in INDEX.symbols
        if s["name"].lower() == q and (not k or s["kind"].lower() == k)
    ]
    if exact:
        blocks: list[str] = []
        for sym in exact[:3]:
            content, sline, eline = extract_symbol_block(sym["path"], sym["anchor"], sym["name"])
            lines = content.splitlines()
            truncated = ""
            if len(lines) > 220:
                content = "\n".join(lines[:220])
                truncated = (
                    f"\n\n... (truncated; {len(lines) - 220} more lines. "
                    f"Call `get_doc(path='{sym['path']}', start_line={sline + 220})` to continue.)"
                )
            blocks.append(
                f"**Symbol:** `{sym['name']}` ({sym['kind']}) | **Source:** `{sym['path']}` (lines {sline}-{eline})\n\n"
                f"{content}{truncated}"
            )
        return "\n\n---\n\n".join(blocks)

    partial = [
        s for s in INDEX.symbols
        if q in s["name"].lower() and (not k or s["kind"].lower() == k)
    ]
    if not partial:
        return f"No symbol matching '{name}' found. Try `search_docs(query='{name}')`."

    lines = [f"No exact match for `{name}`. Found {len(partial)} matching symbol(s):", ""]
    for s in partial[:25]:
        sig = f" {s['signature']}" if s["signature"] else ""
        lines.append(f"- **`{s['name']}`** ({s['kind']}){sig} — `{s['path']}#{s['anchor']}`")
        if s["summary"]:
            lines.append(f"  {s['summary']}")
    return "\n".join(lines)


@mcp.tool()
def get_doc(path: str, section: str = "", start_line: int = 1, max_lines: int = 200) -> str:
    """Read a documentation page or a specific section from the LLM Markdown corpus.

    Args:
        path: Relative path such as 'SPT_XTS/functionblocks.md' or 'Getting_Started/DesignGuide.md'.
        section: Optional heading title or anchor slug to slice a specific section (e.g., 'FB_Component_XPU' or 'error-responseerror-propagation').
        start_line: 1-based line offset within the page (or within the sliced section).
        max_lines: Maximum lines to return per call (default 200, max 500).
    """
    target = resolve_doc_path(path)
    if target is None:
        return f"Document not found: '{path}'. Use `list_pages()` or `search_docs()` to find valid paths."

    rel = target.relative_to(LLM_DOCS_DIR).as_posix()
    raw_lines = target.read_text(encoding="utf-8").splitlines()

    if section.strip():
        content, sline, eline = extract_symbol_block(rel, section.strip(), section.strip())
        if not content:
            return f"Section '{section}' not found in `{rel}`."
        slice_lines = content.splitlines()
        label = f"`{rel}` section `{section}` (file lines {sline}-{eline})"
    else:
        slice_lines = raw_lines
        label = f"`{rel}` (total {len(raw_lines)} lines)"

    max_l = max(1, min(max_lines, 500))
    start = max(1, start_line)
    chunk = slice_lines[start - 1 : start - 1 + max_l]
    end_shown = start + len(chunk) - 1
    header = f"[{label} | showing lines {start}-{end_shown} of {len(slice_lines)}]"
    footer = ""
    if end_shown < len(slice_lines):
        footer = f"\n\n... ({len(slice_lines) - end_shown} more lines; call `get_doc(path='{rel}', section='{section}', start_line={end_shown + 1})`)."
    return header + "\n\n" + "\n".join(chunk) + footer


@mcp.resource("spt-docs://llms.txt")
def res_llms_txt() -> str:
    """Top-level llms.txt overview of the SPT Application Framework documentation."""
    return LLMS_TXT_PATH.read_text(encoding="utf-8")


@mcp.resource("spt-docs://index")
def res_index() -> str:
    """Categorized Markdown index of all documentation pages."""
    return (LLM_DOCS_DIR / "INDEX.md").read_text(encoding="utf-8")


@mcp.resource("spt-docs://api-index")
def res_api_index() -> str:
    """Complete API symbol index (Function Blocks, Interfaces, DUTs, Enums, Functions)."""
    return (LLM_DOCS_DIR / "API_INDEX.md").read_text(encoding="utf-8")


@mcp.resource("spt-docs://page/{path}")
def res_page(path: str) -> str:
    """Read a full Markdown documentation page by relative path."""
    target = resolve_doc_path(path)
    if target is None:
        raise FileNotFoundError(f"Page not found: {path}")
    return target.read_text(encoding="utf-8")


if __name__ == "__main__":
    mcp.run(transport="stdio")
