#!/usr/bin/env python3
"""Compile MkDocs static HTML documentation into LLM-friendly Markdown + catalog.json.

Zero external dependencies (Python 3.12 stdlib only).
Reads HTML files from the docs root, extracts clean <article> content, converts to
structured Markdown in `llm-docs/`, and generates `llms.txt`, `llm-docs/INDEX.md`,
`llm-docs/API_INDEX.md`, and `llm-docs/catalog.json`.
"""

from __future__ import annotations

import html
import json
import os
import posixpath
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Optional
from urllib.parse import unquote

DOCS_ROOT = Path(__file__).resolve().parent.parent
LLM_DOCS_DIR = DOCS_ROOT / "llm-docs"

SKIP_HTML = {
    "404.html",
    "index.html",
    "overrides/home.html",
    "Getting_Started/Changes.html",
    "SPT Training/blank.html",
}

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

CATEGORY_DESCRIPTIONS = {
    "Getting_Started": "Architecture overview, PackML/TR88 concepts, setup, design guide, and SPT Framework basics.",
    "V4 Release Notes": "V4.0 requirements, new features, breaking changes from V3, library pinning, known issues, and samples.",
    "SPT Training": "Step-by-step training modules: conventions, PackML states/modes, control sources, alarms/events, and component design.",
    "References": "External reference materials including PackML / ISA-TR88 standard overview.",
    "SPT_Base_Types": "Core framework base classes and interfaces (FB_BaseFB, FB_CyclicFB, FB_ComponentBase, FB_PackML_BaseModule, alarms, PackML tags).",
    "SPT_Components": "Standard machine components: cylinders, sensors, solenoid banks, Modbus RTU, motion control, and vision components.",
    "SPT_Diagnostic": "Hardware and EtherCAT diagnostic function blocks, interfaces, and data types.",
    "SPT_Event_Logger": "TwinCAT Event Logger wrapper functions and integration.",
    "SPT_Kinematic": "Kinematic transformations and coordinated motion components.",
    "SPT_MotionControl": "Single-axis and multi-axis motion control components, DUTs, interfaces, and parameters.",
    "SPT_NCI": "Numerical Control Interpolation (NCI) components, interfaces, and data types.",
    "SPT_Utilities": "Utility function blocks, helper functions, interfaces, and data types.",
    "SPT_Vision": "TwinCAT Vision concept, PLC task, vision task, blob processing, detection, and playback.",
    "SPT_XPlanar": "Beckhoff XPlanar planar motor system components, interfaces, and globals.",
    "SPT_XTS": "Beckhoff XTS eXtended Transport System components (XPU, movers, stations), DUTs, quickstart, and examples.",
}

SYMBOL_PREFIX_RE = re.compile(
    r"^(FB_|I_|ST_|E_|T_|F_|GVL_|Parameters_|MC_|AX_|NC_|SPT_)[A-Za-z0-9_]+"
)
SYMBOL_DOTTED_RE = re.compile(r"^(FB_|I_|ST_|E_|F_)[A-Za-z0-9_]+\.[A-Za-z0-9_]+")

ST_CODE_HINT_RE = re.compile(
    r"\b(FUNCTION_BLOCK|FUNCTION|METHOD|PROPERTY|INTERFACE|PROGRAM|VAR_INPUT|VAR_OUTPUT|VAR_IN_OUT|VAR|END_VAR|END_FUNCTION_BLOCK|END_METHOD|END_PROPERTY|END_INTERFACE|END_TYPE|TYPE|STRUCT|EXTENDS|IMPLEMENTS|SUPER\^|THIS\^)\b"
)


@dataclass
class Node:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list["Node | str"] = field(default_factory=list)

    def cls_list(self) -> list[str]:
        return self.attrs.get("class", "").split()

    def has_class(self, name: str) -> bool:
        return name in self.cls_list()

    def text_content(self) -> str:
        parts: list[str] = []
        for ch in self.children:
            if isinstance(ch, str):
                parts.append(ch)
            else:
                if ch.tag == "br":
                    parts.append("\n")
                else:
                    parts.append(ch.text_content())
        return "".join(parts)

    def find_all(self, tag: str) -> list["Node"]:
        res: list[Node] = []
        for ch in self.children:
            if isinstance(ch, Node):
                if ch.tag == tag:
                    res.append(ch)
                res.extend(ch.find_all(tag))
        return res

    def find_by_class(self, cls_name: str) -> list["Node"]:
        res: list[Node] = []
        for ch in self.children:
            if isinstance(ch, Node):
                if ch.has_class(cls_name):
                    res.append(ch)
                res.extend(ch.find_by_class(cls_name))
        return res


class DOMBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack: list[Node] = [self.root]
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        attr_dict = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if self._skip_depth > 0:
            if tag not in VOID_TAGS:
                self._skip_depth += 1
            return
        if tag in {"script", "style", "svg"}:
            if tag not in VOID_TAGS:
                self._skip_depth = 1
            return
        node = Node(tag=tag, attrs=attr_dict)
        self.stack[-1].children.append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if tag in VOID_TAGS:
            return
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        self.stack[-1].children.append(data)

    def handle_comment(self, data: str) -> None:
        # Drop HTML comments (mostly author dev notes)
        return


def parse_fragment(html_fragment: str) -> Node:
    parser = DOMBuilder()
    parser.feed(html_fragment)
    parser.close()
    return parser.root


def detect_code_lang(code: str) -> str:
    stripped = code.strip()
    if not stripped:
        return ""
    if ST_CODE_HINT_RE.search(stripped) or ":=" in stripped or re.search(r"\b(BOOL|INT|DINT|UDINT|LREAL|REAL|STRING|TIME)\b", stripped):
        return "iecst"
    if stripped.startswith("<") and stripped.endswith(">"):
        return "xml"
    if (stripped.startswith("{") and stripped.endswith("}")) or (stripped.startswith("[") and stripped.endswith("]")):
        return "json"
    return ""


def normalize_inline_ws(text: str) -> str:
    return re.sub(r"[ \t\r\n]+", " ", text)


def slugify_heading(text: str) -> str:
    s = text.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s]+", "-", s)
    return s.strip("-")


class MarkdownRenderer:
    def __init__(self, rel_html_path: str, valid_html_set: set[str]) -> None:
        self.rel_html_path = rel_html_path
        self.html_dir = posixpath.dirname(rel_html_path)
        self.valid_html_set = valid_html_set
        self.headings: list[dict] = []

    def resolve_link(self, href: str) -> str:
        href = href.strip()
        if not href or href.startswith(("#", "http://", "https://", "mailto:")):
            return href
        path_part, sep, frag = href.partition("#")
        path_part_unq = unquote(path_part)
        if not path_part_unq:
            return f"#{frag}" if frag else ""
        joined = posixpath.normpath(posixpath.join(self.html_dir, path_part_unq))
        if joined in self.valid_html_set:
            md_target = joined[:-5] + ".md"
            md_dir = posixpath.dirname(self.rel_html_path)
            rel_md = posixpath.relpath(md_target, md_dir if md_dir else ".").replace("\\", "/")
            return f"{rel_md}#{frag}" if frag else rel_md
        # Otherwise link to raw asset relative to llm-docs/<subpath>
        llm_sub_dir = posixpath.join("llm-docs", self.html_dir) if self.html_dir else "llm-docs"
        rel_asset = posixpath.relpath(joined, llm_sub_dir).replace("\\", "/")
        return f"{rel_asset}#{frag}" if frag else rel_asset

    def resolve_image(self, src: str) -> str:
        src = src.strip()
        if not src or src.startswith(("http://", "https://", "data:")):
            return src
        src_unq = unquote(src)
        joined = posixpath.normpath(posixpath.join(self.html_dir, src_unq))
        llm_sub_dir = posixpath.join("llm-docs", self.html_dir) if self.html_dir else "llm-docs"
        return posixpath.relpath(joined, llm_sub_dir).replace("\\", "/")

    def render_inline(self, node: Node | str, in_table: bool = False) -> str:
        if isinstance(node, str):
            txt = normalize_inline_ws(node)
            return txt.replace("|", "\\|") if in_table else txt

        tag = node.tag
        cls = node.cls_list()

        if "headerlink" in cls or "footnote-backref" in cls or "twemoji" in cls:
            if "twemoji" in cls:
                imgs = node.find_all("img")
                if imgs and imgs[0].attrs.get("alt"):
                    return imgs[0].attrs["alt"]
            return ""

        if tag == "br":
            return "<br>" if in_table else "  \n"
        if tag == "code":
            code_txt = node.text_content().replace("\n", " ").strip()
            if in_table:
                code_txt = code_txt.replace("|", "\\|")
            ticks = "``" if "`" in code_txt else "`"
            return f"{ticks}{code_txt}{ticks}" if code_txt else ""
        if tag in {"strong", "b"}:
            inner = "".join(self.render_inline(c, in_table) for c in node.children).strip()
            return f"**{inner}**" if inner else ""
        if tag in {"em", "i"}:
            inner = "".join(self.render_inline(c, in_table) for c in node.children).strip()
            return f"*{inner}*" if inner else ""
        if tag == "a":
            href = node.attrs.get("href", "")
            inner = "".join(self.render_inline(c, in_table) for c in node.children).strip()
            if not inner:
                return ""
            if not href:
                return inner
            resolved = self.resolve_link(href)
            return f"[{inner}]({resolved})"
        if tag == "img":
            alt = node.attrs.get("alt", "").strip()
            src = node.attrs.get("src", "").strip()
            if not src:
                return alt
            if alt == "Alt text":
                alt = Path(src).stem
            resolved = self.resolve_image(src)
            return f"![{alt}]({resolved})"
        if tag == "sup":
            inner = "".join(self.render_inline(c, in_table) for c in node.children).strip()
            return f"[^{inner}]" if "footnote-ref" in str(node.find_all("a")) or inner.isdigit() else inner
        if tag == "input":
            return ""

        return "".join(self.render_inline(c, in_table) for c in node.children)

    def render_children_inline(self, children: list[Node | str], in_table: bool = False) -> str:
        raw = "".join(self.render_inline(c, in_table) for c in children)
        # Collapse extra spaces around line breaks while preserving trailing double-space br
        lines = [re.sub(r" {2,}", " ", ln).strip() for ln in raw.split("\n")]
        return "\n".join(lines).strip()

    def render_blocks(self, children: list[Node | str], list_indent: int = 0) -> str:
        blocks: list[str] = []
        inline_buf: list[Node | str] = []

        def flush_inline() -> None:
            nonlocal inline_buf
            if inline_buf:
                txt = self.render_children_inline(inline_buf)
                if txt:
                    blocks.append(txt)
                inline_buf = []

        for child in children:
            if isinstance(child, str):
                if child.strip():
                    inline_buf.append(child)
                elif inline_buf:
                    inline_buf.append(" ")
                continue

            tag = child.tag
            cls = child.cls_list()

            # Block elements
            if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                flush_inline()
                level = int(tag[1])
                heading_txt = self.render_children_inline(child.children)
                heading_txt = re.sub(r"\s*¶$", "", heading_txt).strip()
                if heading_txt:
                    anchor = child.attrs.get("id") or slugify_heading(heading_txt)
                    self.headings.append({"level": level, "title": heading_txt, "anchor": anchor})
                    blocks.append(f"{'#' * level} {heading_txt}")
            elif tag == "p":
                flush_inline()
                txt = self.render_children_inline(child.children)
                if txt:
                    blocks.append(txt)
            elif tag == "hr":
                flush_inline()
                blocks.append("---")
            elif tag == "div" and "highlight" in cls:
                flush_inline()
                blocks.append(self.render_highlight(child))
            elif tag == "pre":
                flush_inline()
                blocks.append(self.render_pre(child))
            elif tag == "div" and "tabbed-set" in cls:
                flush_inline()
                blocks.append(self.render_tabbed_set(child))
            elif (tag == "div" and "admonition" in cls) or tag == "details":
                flush_inline()
                blocks.append(self.render_callout(child))
            elif tag == "div" and "footnote" in cls:
                flush_inline()
                blocks.append(self.render_footnotes(child))
            elif tag == "table":
                flush_inline()
                if "highlighttable" in cls:
                    blocks.append(self.render_highlight(child))
                else:
                    blocks.append(self.render_table(child))
            elif tag in {"ul", "ol"}:
                flush_inline()
                blocks.append(self.render_list(child, ordered=(tag == "ol"), indent=list_indent))
            elif tag == "blockquote":
                flush_inline()
                inner = self.render_blocks(child.children)
                if inner:
                    quoted = "\n".join(f"> {ln}" if ln else ">" for ln in inner.splitlines())
                    blocks.append(quoted)
            elif tag == "figure":
                flush_inline()
                blocks.append(self.render_figure(child))
            elif tag in {"div", "section", "article"}:
                flush_inline()
                inner = self.render_blocks(child.children, list_indent=list_indent)
                if inner:
                    blocks.append(inner)
            elif tag == "input":
                continue
            else:
                inline_buf.append(child)

        flush_inline()
        return "\n\n".join(b for b in blocks if b.strip())

    def render_pre(self, node: Node) -> str:
        cls = node.cls_list()
        raw = node.text_content().strip("\n")
        if "mermaid" in cls:
            return f"```mermaid\n{raw}\n```"
        lang = detect_code_lang(raw)
        return f"```{lang}\n{raw}\n```"

    def render_highlight(self, node: Node) -> str:
        code_tds = node.find_by_class("code")
        if code_tds:
            pres = code_tds[0].find_all("pre")
            raw = pres[0].text_content() if pres else code_tds[0].text_content()
        else:
            pres = node.find_all("pre")
            raw = pres[0].text_content() if pres else node.text_content()
        raw = raw.strip("\n")
        lang = detect_code_lang(raw)
        return f"```{lang}\n{raw}\n```"

    def render_tabbed_set(self, node: Node) -> str:
        labels: list[str] = []
        for lbl_div in node.find_by_class("tabbed-labels"):
            for lbl in lbl_div.find_all("label"):
                labels.append(self.render_children_inline(lbl.children))
        tab_blocks: list[Node] = []
        for ch in node.children:
            if isinstance(ch, Node) and ch.has_class("tabbed-content"):
                for blk in ch.children:
                    if isinstance(blk, Node) and blk.has_class("tabbed-block"):
                        tab_blocks.append(blk)
        if not tab_blocks:
            tab_blocks = node.find_by_class("tabbed-block")

        parts: list[str] = []
        for idx, blk in enumerate(tab_blocks):
            label = labels[idx] if idx < len(labels) else f"Tab {idx + 1}"
            body = self.render_blocks(blk.children)
            if body:
                parts.append(f"**[{label}]**\n\n{body}")
        return "\n\n".join(parts)

    def render_callout(self, node: Node) -> str:
        cls_types = [c for c in node.cls_list() if c not in {"admonition", "note", "info", "tip", "warning", "important", "danger", "bug", "example", "abstract", "question", "quote", "success", "failure"}]
        kind = "NOTE"
        for c in node.cls_list():
            if c in {"note", "info", "information", "tip", "warning", "important", "danger", "bug", "example", "abstract", "question", "quote", "success", "failure", "rules", "dependency", "task"}:
                kind = c.upper()
                break
        title = ""
        body_children: list[Node | str] = []
        for ch in node.children:
            if isinstance(ch, Node) and (ch.has_class("admonition-title") or ch.tag == "summary"):
                title = self.render_children_inline(ch.children)
            else:
                body_children.append(ch)
        body = self.render_blocks(body_children)
        header = f"> **{kind}: {title}**" if title and title.upper() != kind else f"> **{kind}**"
        if not body:
            return header
        quoted_body = "\n".join(f"> {ln}" if ln else ">" for ln in body.splitlines())
        return f"{header}\n>\n{quoted_body}"

    def render_footnotes(self, node: Node) -> str:
        ols = node.find_all("ol")
        if not ols:
            return ""
        lines = ["---", "**Footnotes:**"]
        for idx, li in enumerate(ols[0].find_all("li"), start=1):
            txt = self.render_blocks(li.children).replace("\n\n", " ")
            lines.append(f"[^{idx}]: {txt}")
        return "\n".join(lines)

    def render_figure(self, node: Node) -> str:
        imgs = [self.render_inline(img) for img in node.find_all("img")]
        caps = [self.render_children_inline(fc.children) for fc in node.find_all("figcaption")]
        out = "\n".join(i for i in imgs if i)
        if caps and caps[0]:
            out = f"{out}\n*{caps[0]}*" if out else f"*{caps[0]}*"
        return out

    def render_list(self, node: Node, ordered: bool, indent: int = 0) -> str:
        lines: list[str] = []
        idx = 1
        prefix_pad = "  " * indent
        for ch in node.children:
            if not (isinstance(ch, Node) and ch.tag == "li"):
                continue
            marker = f"{idx}." if ordered else "-"
            idx += 1
            li_inline: list[Node | str] = []
            li_blocks: list[str] = []
            for sub in ch.children:
                if isinstance(sub, Node) and sub.tag in {"ul", "ol"}:
                    if li_inline:
                        t = self.render_children_inline(li_inline)
                        if t:
                            li_blocks.append(t)
                        li_inline = []
                    li_blocks.append(self.render_list(sub, ordered=(sub.tag == "ol"), indent=indent + 1))
                elif isinstance(sub, Node) and sub.tag in {"p", "div", "pre", "table", "blockquote"}:
                    if li_inline:
                        t = self.render_children_inline(li_inline)
                        if t:
                            li_blocks.append(t)
                        li_inline = []
                    if sub.tag == "div" and sub.has_class("highlight"):
                        li_blocks.append(self.render_highlight(sub))
                    elif sub.tag == "pre":
                        li_blocks.append(self.render_pre(sub))
                    elif sub.tag == "p":
                        t = self.render_children_inline(sub.children)
                        if t:
                            li_blocks.append(t)
                    else:
                        b = self.render_blocks([sub], list_indent=indent + 1)
                        if b:
                            li_blocks.append(b)
                else:
                    li_inline.append(sub)
            if li_inline:
                t = self.render_children_inline(li_inline)
                if t:
                    li_blocks.append(t)

            if not li_blocks:
                continue
            first = li_blocks[0]
            lines.append(f"{prefix_pad}{marker} {first}")
            for extra in li_blocks[1:]:
                if extra.startswith("  " * (indent + 1)):
                    lines.append(extra)
                else:
                    for ln in extra.splitlines():
                        lines.append(f"{prefix_pad}  {ln}" if ln else "")
        return "\n".join(lines)

    def render_table(self, node: Node) -> str:
        rows: list[tuple[bool, list[str]]] = []

        def collect_tr(tr: Node, is_head: bool) -> None:
            cells: list[str] = []
            for cell in tr.children:
                if isinstance(cell, Node) and cell.tag in {"th", "td"}:
                    # Render cell blocks joined cleanly
                    cell_parts: list[str] = []
                    for sub in cell.children:
                        if isinstance(sub, Node) and sub.tag in {"p", "ul", "ol", "pre"}:
                            if sub.tag in {"ul", "ol"}:
                                items = [self.render_children_inline(li.children, in_table=True) for li in sub.find_all("li")]
                                cell_parts.append("; ".join(i for i in items if i))
                            else:
                                cell_parts.append(self.render_children_inline(sub.children, in_table=True))
                        else:
                            cell_parts.append(self.render_inline(sub, in_table=True))
                    txt = normalize_inline_ws(" ".join(p for p in cell_parts if p)).strip()
                    txt = txt.replace("|", "\\|")
                    cells.append(txt)
            if cells:
                rows.append((is_head or all(isinstance(c, Node) and c.tag == "th" for c in tr.children if isinstance(c, Node)), cells))

        for ch in node.children:
            if not isinstance(ch, Node):
                continue
            if ch.tag == "thead":
                for tr in ch.find_all("tr"):
                    collect_tr(tr, True)
            elif ch.tag == "tbody":
                for tr in ch.find_all("tr"):
                    collect_tr(tr, False)
            elif ch.tag == "tr":
                collect_tr(ch, False)

        if not rows:
            return ""
        col_count = max(len(r[1]) for r in rows)
        norm_rows = [r[1] + [""] * (col_count - len(r[1])) for r in rows]
        header = norm_rows[0]
        body = norm_rows[1:]
        lines = [
            "| " + " | ".join(header) + " |",
            "| " + " | ".join(["---"] * col_count) + " |",
        ]
        for r in body:
            lines.append("| " + " | ".join(r) + " |")
        return "\n".join(lines)


def extract_article(html_text: str) -> str:
    m = re.search(r"<article[^>]*>(.*?)</article>", html_text, re.S)
    return m.group(1) if m else ""


def extract_page_title(html_text: str, rel_path: str) -> str:
    m = re.search(r"<title>(.*?)</title>", html_text, re.S)
    if m:
        t = html.unescape(m.group(1)).strip()
        suffix = " - SPT Application Framework Documentation"
        if t.endswith(suffix):
            t = t[: -len(suffix)].strip()
        if t:
            return t
    return Path(rel_path).stem


def classify_symbol(name: str, rel_path: str) -> str:
    if name.startswith("FB_"):
        return "FunctionBlock"
    if name.startswith("I_"):
        return "Interface"
    if name.startswith("ST_"):
        return "Struct"
    if name.startswith("E_"):
        return "Enum"
    if name.startswith("T_"):
        return "Alias/Type"
    if name.startswith("F_"):
        return "Function"
    if name.startswith(("Parameters_", "GVL_")):
        return "Globals/Parameters"
    if "." in name:
        return "Member"
    low = rel_path.lower()
    if "functionblocks" in low:
        return "FunctionBlock"
    if "interfaces" in low:
        return "Interface"
    if "duts" in low:
        return "DUT"
    if "functions" in low:
        return "Function"
    return "Symbol"


def split_markdown_sections(md_body: str) -> list[dict]:
    """Split markdown body into sections by headings (ignoring fenced code blocks)."""
    lines = md_body.splitlines()
    sections: list[dict] = []
    cur_heading = "Overview"
    cur_level = 1
    cur_anchor = ""
    cur_lines: list[str] = []
    heading_stack: list[tuple[int, str]] = []
    in_fence = False

    def flush() -> None:
        text = "\n".join(cur_lines).strip()
        if text or cur_heading != "Overview":
            path_str = " > ".join(h[1] for h in heading_stack) if heading_stack else cur_heading
            sections.append({
                "heading": cur_heading,
                "heading_path": path_str,
                "level": cur_level,
                "anchor": cur_anchor or slugify_heading(cur_heading),
                "text": text,
            })

    for ln in lines:
        if ln.startswith("```"):
            in_fence = not in_fence
            cur_lines.append(ln)
            continue
        if not in_fence:
            m = re.match(r"^(#{1,6})\s+(.*)$", ln)
            if m:
                flush()
                lvl = len(m.group(1))
                title = m.group(2).strip()
                while heading_stack and heading_stack[-1][0] >= lvl:
                    heading_stack.pop()
                heading_stack.append((lvl, title))
                cur_heading = title
                cur_level = lvl
                cur_anchor = slugify_heading(title)
                cur_lines = []
                continue
        cur_lines.append(ln)
    flush()
    return sections


def extract_symbols_from_sections(
    sections: list[dict], rel_md_path: str, category: str
) -> list[dict]:
    symbols: list[dict] = []
    seen: set[tuple[str, str]] = set()
    is_api_page = any(
        k in rel_md_path.lower()
        for k in (
            "functionblocks.md", "interfaces.md", "duts.md", "functions.md",
            "globals.md", "cylinders.md", "sensors.md", "solenoidbankbase.md",
            "modbusrtu.md", "motioncontrol.md", "examplestations.md",
            "packmlevent.md",
        )
    )
    generic_headings = {
        "properties", "methods", "inputs", "outputs", "var_in_out", "overview",
        "interfaces", "function blocks", "functions", "duts", "data types",
        "globals/parameters", "parameters", "example", "examples", "notes",
        "changelog", "table of contents", "references", "usage", "summary",
        "interface properties (ip)", "framework base", "packml", "alarms",
        "structures", "enumerations", "enums", "type definitions",
        "structs", "gvls", "declaration", "initialization", "initialize",
        "function block", "configuration", "setup", "description", "details",
        "constants", "variables", "events", "diagnostics", "simulation",
    }

    for sec in sections:
        h = sec["heading"].strip()
        clean_h = h.strip("`").split("(")[0].strip()
        matched = bool(SYMBOL_PREFIX_RE.match(clean_h) or SYMBOL_DOTTED_RE.match(clean_h))
        if not matched and is_api_page and sec["level"] in (2, 3):
            if (
                clean_h.lower() not in generic_headings
                and re.match(r"^[A-Za-z][A-Za-z0-9_]+$", clean_h)
                and ("_" in clean_h or clean_h == "Tracing")
            ):
                matched = True
        if not matched:
            continue
        key = (clean_h, rel_md_path)
        if key in seen:
            continue
        seen.add(key)

        signature = ""
        summary = ""
        in_fence = False
        for raw_ln in sec["text"].splitlines():
            ln = raw_ln.strip()
            if ln.startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence or not ln:
                continue
            if not signature and ln.startswith("(") and ln.endswith(")"):
                signature = ln
                continue
            if ln.startswith(("|", ">", "#", "---", "![", "**[")):
                continue
            if ln.startswith("TYPE ") or ln.startswith("{attribute "):
                continue
            summary = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", ln)
            summary = summary.replace("`", "")[:240]
            break

        symbols.append({
            "name": clean_h,
            "kind": classify_symbol(clean_h, rel_md_path),
            "category": category,
            "path": rel_md_path,
            "anchor": sec["anchor"],
            "signature": signature,
            "summary": summary,
        })
    return symbols


def extract_nav_order(index_html_path: Path) -> list[str]:
    if not index_html_path.exists():
        return []
    s = index_html_path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'<nav class="md-nav md-nav--primary[^>]*>.*?</nav>\s*</div>\s*</div>\s*</div>', s, re.S)
    if not m:
        return []
    hrefs = re.findall(r'href="([^"#?]+\.html)"', m.group(0))
    ordered: list[str] = []
    for h in hrefs:
        u = posixpath.normpath(unquote(h))
        if u not in ordered and u not in SKIP_HTML:
            ordered.append(u)
    return ordered


def summarize_page(sections: list[dict], title: str) -> str:
    for sec in sections:
        in_fence = False
        for ln in sec["text"].splitlines():
            s = ln.strip()
            if s.startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence or not s or s.startswith(("#", "|", ">", "---", "![", "{attribute", "TYPE ")):
                continue
            s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
            s = s.replace("`", "").strip()
            if len(s) >= 20:
                return (s[:180] + "...") if len(s) > 180 else s
    return title


def yaml_quote(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def build() -> None:
    html_files = sorted(
        p.relative_to(DOCS_ROOT).as_posix()
        for p in DOCS_ROOT.rglob("*.html")
        if not p.relative_to(DOCS_ROOT).as_posix().startswith("llm-docs/")
    )
    valid_html_set = {p for p in html_files if p not in SKIP_HTML}

    nav_order = extract_nav_order(DOCS_ROOT / "index.html")
    ordered_html = [p for p in nav_order if p in valid_html_set]
    for p in sorted(valid_html_set):
        if p not in ordered_html:
            ordered_html.append(p)

    LLM_DOCS_DIR.mkdir(parents=True, exist_ok=True)

    catalog_pages: list[dict] = []
    all_symbols: list[dict] = []
    categories: dict[str, list[dict]] = {}

    for rel_html in ordered_html:
        html_path = DOCS_ROOT / rel_html
        raw_html = html_path.read_text(encoding="utf-8", errors="replace")
        article_html = extract_article(raw_html)
        if not article_html.strip():
            continue

        title = extract_page_title(raw_html, rel_html)
        category = rel_html.split("/", 1)[0] if "/" in rel_html else "General"
        rel_md = rel_html[:-5] + ".md"

        dom = parse_fragment(article_html)
        renderer = MarkdownRenderer(rel_html, valid_html_set)
        md_body = renderer.render_blocks(dom.children).strip()
        if not md_body:
            continue

        # Collapse 3+ consecutive newlines outside code fences
        md_body = re.sub(r"\n{3,}", "\n\n", md_body)
        sections = split_markdown_sections(md_body)
        symbols = extract_symbols_from_sections(sections, rel_md, category)
        all_symbols.extend(symbols)
        summary = summarize_page(sections, title)

        frontmatter_lines = [
            "---",
            f"title: {yaml_quote(title)}",
            f"category: {yaml_quote(category)}",
            f"source_html: {yaml_quote(rel_html)}",
        ]
        if symbols:
            sym_list = ", ".join(yaml_quote(s["name"]) for s in symbols[:40])
            frontmatter_lines.append(f"symbols: [{sym_list}]")
        frontmatter_lines.append("---")

        full_md = "\n".join(frontmatter_lines) + "\n\n" + md_body + "\n"

        out_path = LLM_DOCS_DIR / rel_md
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(full_md, encoding="utf-8")

        page_entry = {
            "path": rel_md,
            "title": title,
            "category": category,
            "source_html": rel_html,
            "summary": summary,
            "line_count": len(full_md.splitlines()),
            "char_count": len(full_md),
            "symbol_count": len(symbols),
            "symbols": [s["name"] for s in symbols],
            "headings": renderer.headings,
        }
        catalog_pages.append(page_entry)
        categories.setdefault(category, []).append(page_entry)

    # Sort categories nicely: nav order first
    cat_order: list[str] = []
    for p in catalog_pages:
        if p["category"] not in cat_order:
            cat_order.append(p["category"])

    # 1. Write docs/llms.txt (llmstxt.org standard)
    llms_lines = [
        "# SPT Application Framework Documentation (Beckhoff TwinCAT 3 / V4)",
        "",
        "> Clean LLM-optimized Markdown mirror of the Beckhoff USA Community SPT-Libraries V4 documentation. Covers PackML/ISA-TR88 architecture, SPT Base Types, Components, Motion Control, Kinematic, NCI, XTS, XPlanar, Vision, Diagnostic, Event Logger, Utilities, and Training.",
        "",
        f"Total pages: {len(catalog_pages)} | Indexed API symbols: {len(all_symbols)}",
        "",
        "## Quick Entry Points",
        "- [Documentation Index](llm-docs/INDEX.md): Categorized table of contents for all pages",
        "- [API Symbol Index](llm-docs/API_INDEX.md): Complete lookup table of Function Blocks, Interfaces, DUTs, Enums, and Functions",
        "",
    ]
    for cat in cat_order:
        desc = CATEGORY_DESCRIPTIONS.get(cat, "")
        llms_lines.append(f"## {cat}")
        if desc:
            llms_lines.append(f"_{desc}_")
            llms_lines.append("")
        for p in categories[cat]:
            llms_lines.append(f"- [{p['title']}](llm-docs/{p['path']}): {p['summary']}")
        llms_lines.append("")

    (DOCS_ROOT / "llms.txt").write_text("\n".join(llms_lines), encoding="utf-8")

    # 2. Write llm-docs/INDEX.md
    idx_lines = [
        "# SPT Application Framework — LLM Documentation Index",
        "",
        f"Compiled **{len(catalog_pages)}** pages and **{len(all_symbols)}** API symbols into clean Markdown.",
        "",
        "- See [API_INDEX.md](API_INDEX.md) for a symbol-by-symbol reference (`FB_*`, `I_*`, `ST_*`, `E_*`, `F_*`).",
        "",
    ]
    for cat in cat_order:
        idx_lines.append(f"## {cat}")
        desc = CATEGORY_DESCRIPTIONS.get(cat, "")
        if desc:
            idx_lines.append(f"\n{desc}\n")
        idx_lines.append("| Page | Lines | Symbols | Summary |")
        idx_lines.append("| --- | ---: | ---: | --- |")
        for p in categories[cat]:
            s_preview = ", ".join(f"`{s}`" for s in p["symbols"][:4])
            if len(p["symbols"]) > 4:
                s_preview += f" (+{len(p['symbols']) - 4})"
            summ = p["summary"].replace("|", "\\|")
            idx_lines.append(f"| [{p['title']}]({p['path']}) | {p['line_count']} | {s_preview or '-'} | {summ} |")
        idx_lines.append("")
    (LLM_DOCS_DIR / "INDEX.md").write_text("\n".join(idx_lines), encoding="utf-8")

    # 3. Write llm-docs/API_INDEX.md
    api_lines = [
        "# SPT Application Framework — API Symbol Index",
        "",
        f"Total indexed symbols: **{len(all_symbols)}**",
        "",
    ]
    sym_by_cat: dict[str, list[dict]] = {}
    for s in all_symbols:
        sym_by_cat.setdefault(s["category"], []).append(s)
    for cat in cat_order:
        syms = sym_by_cat.get(cat, [])
        if not syms:
            continue
        api_lines.append(f"## {cat} ({len(syms)})")
        api_lines.append("")
        api_lines.append("| Symbol | Kind | Signature / Inheritance | Source | Summary |")
        api_lines.append("| --- | --- | --- | --- | --- |")
        for s in syms:
            sig = s["signature"].replace("|", "\\|") or "-"
            summ = s["summary"].replace("|", "\\|") or "-"
            link = f"[{Path(s['path']).name}]({s['path']}#{s['anchor']})"
            api_lines.append(f"| `{s['name']}` | {s['kind']} | {sig} | {link} | {summ} |")
        api_lines.append("")
    (LLM_DOCS_DIR / "API_INDEX.md").write_text("\n".join(api_lines), encoding="utf-8")

    # 4. Write llm-docs/catalog.json
    catalog = {
        "framework": "Beckhoff SPT Application Framework (V4)",
        "page_count": len(catalog_pages),
        "symbol_count": len(all_symbols),
        "categories": [
            {
                "name": cat,
                "description": CATEGORY_DESCRIPTIONS.get(cat, ""),
                "page_count": len(categories[cat]),
            }
            for cat in cat_order
        ],
        "pages": catalog_pages,
        "symbols": all_symbols,
    }
    (LLM_DOCS_DIR / "catalog.json").write_text(
        json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(f"Built {len(catalog_pages)} Markdown pages and {len(all_symbols)} API symbols in {LLM_DOCS_DIR}")


if __name__ == "__main__":
    build()
