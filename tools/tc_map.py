#!/usr/bin/env python3
"""LLM-friendly static map of a TwinCAT 3.1.4024 PLC project.

Parses the project-local .TcPOU/.TcIO/.TcDUT/.TcGVL sources (only the ST
inside CDATA, never the raw XML wholesale), the .TcVIS screens and the
.tsproj system configuration, and renders a compact plain-text digest:

  - type graph: EXTENDS / IMPLEMENTS / typed members (composition + DI),
  - HMI screen -> PLC symbol bindings (VAR_IN_OUT, element references),
  - tasks / NC axes / IO terminals / link summary from the .tsproj.

Library types (everything under _Libraries, Tc2_*, SPT framework, ...) are
treated as opaque external leaves: they appear as names only, never expanded.
The compiled PLC.tmc is intentionally NOT used here; it is a runtime symbol
database (see tc_tmc.py), not a source of architecture.

Generic and config-driven: all paths come from .tcdevloop.json or
auto-detection (tc_common.py); no project-specific names are hardcoded.

Usage:
  python tools/tc_map.py overview [--json]
      Whole-project digest: type one-liners, HMI screens, system summary.
  python tools/tc_map.py type <Name> [--json]
      Full detail of one POU/interface/DUT/GVL: header, members, method and
      property signatures (no method bodies).
  python tools/tc_map.py relations <Name> [--json]
      Outgoing and incoming graph edges of one type.
  python tools/tc_map.py search <pattern> [--max N] [--json]
      Regex-search the ST code inside CDATA; prints file:line: text.
  python tools/tc_map.py visu [NAME] [--json]
      All screens with bound PLC symbols, or one screen in detail.
  python tools/tc_map.py system [--json]
      Tasks, NC axes/channels, IO terminals, tsproj links, plcproj file list.

The same index backs the `tc-project` MCP server (tools/tc_project_mcp.py).
"""

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config, repo_path

CODE_EXTS = tuple(e.lower() for e in (".TcPOU", ".TcIO", ".TcDUT", ".TcGVL"))
EXCLUDE_DIRS = {"_Libraries", "_CompileInfo", "_Boot", ".git", ".vs"}

# IEC 61131-3 primitive / built-in types: never graph edges.
PRIMITIVES = {
    "BOOL", "BYTE", "WORD", "DWORD", "LWORD", "SINT", "USINT", "INT", "UINT",
    "DINT", "UDINT", "LINT", "ULINT", "REAL", "LREAL", "TIME", "LTIME",
    "DATE", "TIME_OF_DAY", "TOD", "DATE_AND_TIME", "DT", "LTOD", "CHAR",
    "WCHAR", "STRING", "WSTRING", "VOID", "ANY", "ANY_BIT", "ANY_DATE",
    "ANY_INT", "ANY_NUM", "ANY_REAL", "ANY_STRING", "ENUM", "STRUCT",
}

VAR_BLOCK_RE = re.compile(
    r"\bVAR(?:_INPUT|_OUTPUT|_IN_OUT|_GLOBAL)?"
    r"(?:\s+(?:RETAIN|PERSISTENT|CONSTANT))*\s*\n?(.*?)END_VAR",
    re.I | re.S,
)
HEADER_RE = re.compile(
    r"^(FUNCTION_BLOCK|PROGRAM|FUNCTION|INTERFACE|CLASS|INTERFACE)\s+"
    r"([A-Za-z_]\w*)\s*(.*)$",
    re.I | re.S,
)
EXTENDS_RE = re.compile(r"\bEXTENDS\s+([A-Za-z_][\w.]*)", re.I)
IMPLEMENTS_RE = re.compile(r"\bIMPLEMENTS\s+(.+?)(?:\n|$)", re.I | re.S)
METHOD_RE = re.compile(
    r"^\s*METHOD\s+(?:(?:PUBLIC|PROTECTED|PRIVATE|INTERNAL)\s+)?"
    r"([A-Za-z_]\w*)\s*(?::\s*([A-Za-z_]\w*))?",
    re.I,
)
PROPERTY_RE = re.compile(
    r"^\s*PROPERTY\s+([A-Za-z_]\w*)\s*:\s*([A-Za-z_][\w.\[\] ]*?)(?:\s|$)", re.I)
TYPE_RE = re.compile(
    r"^\s*TYPE\s+([A-Za-z_]\w*)\s*:\s*(STRUCT|ENUM|ALIAS|REFERENCE\s+TO|"
    r"POINTER\s+TO|ARRAY|STRING|SUBRANGE)?\s*(.*)$",
    re.I | re.S,
)
BASE_TYPE_RE = re.compile(
    r"(?:POINTER\s+TO\s+|REFERENCE\s+TO\s+)?"
    r"(?:ARRAY\s*\[[^\]]*\]\s*OF\s+)?"
    r"(?:STRING\s*\(\s*\d+\s*\)\s*|WSTRING\s*\(\s*\d+\s*\)\s*)?"
    r"([A-Za-z_]\w*)",
    re.I,
)


def strip_strings(text):
    """Blank out the contents of '...' and \"...\" literals (keeps quotes)."""
    return re.sub(r"'[^']*'|\"[^\"]*\"", lambda m: m.group(0)[0] + m.group(0)[1:-1] + m.group(0)[-1], text)


def strip_comments(text):
    """Remove (* ... *) (multi-line) and // ... comments from ST text."""
    text = re.sub(r"\(\*.*?\*\)", " ", strip_strings(text), flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def base_type(decl_type):
    """'ARRAY[0..3] OF ST_X' / 'REFERENCE TO I_A' -> 'ST_X' / 'I_A'."""
    t = decl_type.strip()
    m = BASE_TYPE_RE.match(t)
    return m.group(1) if m else t


def parse_members(block):
    """Parse one VAR ... END_VAR body into [(name, type, raw)]."""
    out = []
    for stmt in strip_comments(block).split(";"):
        stmt = stmt.strip()
        if not stmt:
            continue
        stmt = re.sub(r"\s+", " ", stmt)
        at = re.search(r"\bAT\s+(%[IQM]\S*)", stmt, re.I)
        if at:
            names = stmt[:at.start()].strip().rstrip(",")
            rest = stmt[at.end():]
            m = re.match(r"\s*:\s*(.+?)(?:\s*:=|$)", rest, re.S)
            typ = m.group(1).strip() if m else ""
            for n in re.split(r"\s*,\s*", names):
                if n.strip():
                    out.append((n.strip(), typ, stmt + " ;"))
            continue
        if ":" not in stmt:
            continue
        names, rest = stmt.split(":", 1)
        rest = rest.split(":=", 1)[0].strip()
        for n in re.split(r"\s*,\s*", names.strip()):
            n = n.strip()
            if re.match(r"^[A-Za-z_]\w*$", n):
                out.append((n, rest, stmt + " ;"))
    return out


def parse_var_sections(st_text):
    """All VAR blocks of a declaration: {section: [(name, type, raw)]}."""
    sections = {}
    for m in VAR_BLOCK_RE.finditer(st_text):
        header = st_text[max(0, m.start() - 40):m.start()]
        hm = re.findall(r"VAR(?:_INPUT|_OUTPUT|_IN_OUT|_GLOBAL)?", header, re.I)
        section = (hm[-1] if hm else "VAR").upper().replace("VAR_", "VAR ")
        sections.setdefault(section, []).extend(parse_members(m.group(1)))
    return sections


def parse_method_decl(decl_text):
    """'METHOD Foo : INT VAR_INPUT x : INT; END_VAR' -> signature dict."""
    lines = [l for l in decl_text.strip().splitlines() if l.strip()]
    head = lines[0] if lines else ""
    mm = METHOD_RE.match(head)
    if not mm:
        return None
    name, ret = mm.group(1), mm.group(2) or ""
    params = parse_var_sections(decl_text).get("VAR INPUT", [])
    return {
        "name": name,
        "returns": ret,
        "params": ["%s : %s" % (n, t) for n, t, _r in params],
    }


def parse_property_decl(decl_text):
    pm = PROPERTY_RE.match(decl_text.strip())
    if not pm:
        return None
    return {"name": pm.group(1), "type": pm.group(2).strip()}


class TypeInfo:
    def __init__(self, name, kind, rel_file):
        self.name = name
        self.kind = kind            # function-block | program | function | interface | struct | enum | alias | gvl
        self.rel_file = rel_file
        self.extends = []           # base type names
        self.implements = []        # interface names
        self.returns = ""           # function return type
        self.methods = []           # [{name, returns, params}]
        self.properties = []        # [{name, type}]
        self.sections = {}          # {section: [(name, type, raw)]}
        self.enum_values = []       # [names]
        self.blocks = []            # [(label, st_text)] for code search

    @property
    def members(self):
        out = []
        for sec, mems in self.sections.items():
            for n, t, raw in mems:
                out.append((sec, n, t))
        return out


def _decl_text(elem):
    d = elem.find("Declaration")
    if d is None or d.text is None:
        return ""
    return d.text


def _st_text(elem):
    st = elem.find("Implementation/ST")
    if st is not None and st.text:
        return st.text
    return ""


def parse_tc_file(path):
    """Parse one project-local .Tc* file into a TypeInfo (or None)."""
    rel = os.path.relpath(path, REPO)
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return None
    pou = root.find("POU")
    itf = root.find("Itf")
    dut = root.find("DUT")
    gvl = root.find("GVL")
    elem = next((e for e in (pou, itf, dut, gvl) if e is not None), None)
    if elem is None:
        return None
    name = elem.get("Name") or os.path.splitext(os.path.basename(path))[0]
    decl = _decl_text(elem)
    info = TypeInfo(name, "unknown", rel)

    if pou is not None:
        hm = HEADER_RE.match(strip_comments(decl).strip().lstrip("{").splitlines()[0]
                             if strip_comments(decl).strip() else "")
        first = ""
        for line in strip_comments(decl).splitlines():
            line = line.strip()
            if line and not line.startswith("{"):
                first = line
                break
        hm = HEADER_RE.match(first)
        if hm:
            kw = hm.group(1).upper()
            info.kind = {"FUNCTION_BLOCK": "function-block", "PROGRAM": "program",
                         "FUNCTION": "function"}.get(kw, kw.lower())
            rest = hm.group(3)
            em = EXTENDS_RE.search(rest)
            if em:
                info.extends = [em.group(1).split(".")[-1]]
            im = IMPLEMENTS_RE.search(rest)
            if im:
                info.implements = [x.strip().split(".")[-1]
                                   for x in im.group(1).split(",") if x.strip()]
            if kw == "FUNCTION":
                info.returns = rest.split(":", 1)[1].strip() if ":" in rest else ""
        info.sections = parse_var_sections(decl)
        for m in pou.findall("Method"):
            md = parse_method_decl(_decl_text(m))
            if md:
                info.methods.append(md)
            info.blocks.append((name + "." + (m.get("Name") or "?") + ".decl",
                                _decl_text(m)))
            info.blocks.append((name + "." + (m.get("Name") or "?"),
                                _st_text(m)))
        for p in pou.findall("Property"):
            pd = parse_property_decl(_decl_text(p))
            if pd:
                info.properties.append(pd)
            info.blocks.append((name + "." + (p.get("Name") or "?") + ".decl",
                                _decl_text(p)))
            for acc in ("Get", "Set"):
                a = p.find(acc)
                if a is not None:
                    info.blocks.append((name + "." + (p.get("Name") or "?")
                                        + "." + acc, _st_text(a)))
        info.blocks.append((name + ".decl", decl))
    elif itf is not None:
        info.kind = "interface"
        first = ""
        for line in strip_comments(decl).splitlines():
            line = line.strip()
            if line and not line.startswith("{"):
                first = line
                break
        hm = HEADER_RE.match(first)
        if hm:
            em = EXTENDS_RE.search(hm.group(3))
            if em:
                info.extends = [em.group(1).split(".")[-1]]
        for m in itf.findall("Method"):
            md = parse_method_decl(_decl_text(m))
            if md:
                info.methods.append(md)
        for p in itf.findall("Property"):
            pd = parse_property_decl(_decl_text(p))
            if pd:
                info.properties.append(pd)
        info.blocks.append((name + ".decl", decl))
    elif dut is not None:
        clean = strip_comments(decl)
        clean = re.sub(r"^\s*\{[^}]*\}", "", clean.strip(), flags=re.M)
        tm = TYPE_RE.match(clean)
        if tm:
            body_kind = (tm.group(2) or "").upper()
            rest = tm.group(3) or ""
            if not body_kind and rest.lstrip().startswith("("):
                body_kind = "ENUM"  # implicit enum: TYPE X : ( ... ); END_TYPE
            if body_kind == "STRUCT":
                info.kind = "struct"
                sm = re.search(r"\bSTRUCT\b(.*?)\bEND_STRUCT\b", clean, re.I | re.S)
                if sm:
                    info.sections = {"STRUCT": parse_members(sm.group(1))}
            elif body_kind == "ENUM":
                info.kind = "enum"
                em = re.search(r"\bENUM\b(.*?)\bEND_ENUM\b", clean, re.I | re.S)
                body = em.group(1) if em else rest
                vals = []
                for part in strip_comments(body).replace("(", " ").replace(")", " ").split(","):
                    part = part.strip()
                    if part:
                        vals.append(part.split(":=", 1)[0].strip())
                info.enum_values = vals
            else:
                info.kind = "alias"
                info.returns = base_type(rest)
        else:
            info.kind = "struct"
        info.blocks.append((name + ".decl", decl))
    elif gvl is not None:
        info.kind = "gvl"
        info.sections = parse_var_sections(decl)
        info.blocks.append((name + ".decl", decl))
    return info


class ProjectIndex:
    """Whole-project static index: PLC types + HMI screens + system config."""

    def __init__(self, cfg=None):
        self.cfg = cfg or load_config()
        self.types = {}          # name -> TypeInfo
        self.externals = set()   # library/built-in type names referenced
        self.visu = []           # screen summaries
        self.system = {}
        self._build_code()
        self._build_visu()
        self._build_system()

    # ---- code ------------------------------------------------------
    def _code_files(self):
        plc_dir = repo_path("plcDir", self.cfg)
        if not plc_dir or not os.path.isdir(plc_dir):
            return []
        out = []
        for dirpath, dirnames, filenames in os.walk(plc_dir):
            dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
            for fn in filenames:
                if fn.lower().endswith(CODE_EXTS):
                    out.append(os.path.join(dirpath, fn))
        return sorted(out)

    def _build_code(self):
        for path in self._code_files():
            info = parse_tc_file(path)
            if info is None:
                continue
            self.types[info.name] = info
            for base in info.extends + info.implements:
                if base not in self.types and base.upper() not in PRIMITIVES:
                    self.externals.add(base)
            for _sec, _n, t in info.members:
                b = base_type(t)
                if b in self.types or b.upper() in PRIMITIVES:
                    continue
                if re.match(r"^[A-Z][A-Z0-9_]*$", b) or b[:1].isupper():
                    self.externals.add(b)

    # ---- HMI -------------------------------------------------------
    def _build_visu(self):
        try:
            import tc_visu
        except ImportError:
            return
        for rel in tc_visu.visu_files(self.cfg):
            path = os.path.join(REPO, rel)
            try:
                root = tc_visu.parse_visu(path)
            except ET.ParseError:
                continue
            visu = root.find("Visu")
            name = visu.get("Name") if visu is not None else os.path.basename(rel)
            vio = tc_visu.var_in_out(root)
            vio_vars = []
            for line in vio:
                for n, t, _r in parse_members(line.replace("VAR_IN_OUT", "")):
                    vio_vars.append("%s : %s" % (n, t))
            parent = {c: p for p in root.iter() for c in p}
            symbols = set()
            n_elements = 0
            contained = set()
            for _idx, o in tc_visu.iter_elements(root):
                n_elements += 1
                tname = tc_visu.unq(tc_visu.field(o, "VisualElementTypeName")) or ""
                for ref in tc_visu.references(o, parent):
                    v = ref.get("value")
                    if v and "." in v and not v.startswith(("Visu", "GlobalImages")):
                        symbols.add(v)
                mem = tc_visu.members(o)
                for key in (tc_visu.ID_TAP_VARIABLE, tc_visu.ID_DEACTIVATE_INPUT,
                            tc_visu.ID_FB_REFERENCE):
                    v = tc_visu.unq(mem.get(key))
                    if v and "." in v:
                        symbols.add(v)
                for ci in tc_visu.complex_inputs(o):
                    for k in ("tapVariable", "fbReference"):
                        v = ci.get(k)
                        if v and "." in v:
                            symbols.add(v)
                if tname == "VisuFbFrame":
                    for e in tc_visu.own_subtree(o):
                        if e.tag == "a" and e.get("n") == "ContainedVisualizations33":
                            for v in e.findall("v"):
                                contained.add(tc_visu.unq(v.text or ""))
            self.visu.append({
                "name": name, "file": rel, "elements": n_elements,
                "varInOut": vio_vars, "symbols": sorted(symbols),
                "contained": sorted(c for c in contained if c),
            })

    # ---- system (tsproj / plcproj) ---------------------------------
    def _build_system(self):
        sysd = {"tasks": [], "nc": [], "ioTerminals": [], "links": 0,
                "plcFiles": 0}
        tsproj = repo_path("tsproj", self.cfg)
        if tsproj and os.path.isfile(tsproj):
            try:
                root = ET.parse(tsproj).getroot()
            except ET.ParseError:
                root = None
            if root is not None:
                for t in root.iter("Task"):
                    nm = t.find("Name")
                    sysd["tasks"].append({
                        "name": nm.text if nm is not None else "?",
                        "id": t.get("Id"), "priority": t.get("Priority"),
                        "cycleTimeNs": t.get("CycleTime"),
                        "amsPort": t.get("AmsPort"),
                        "disabled": t.get("Disabled") == "true",
                    })
                owners = set()
                for ob in root.iter("OwnerB"):
                    if ob.get("Name"):
                        owners.add(ob.get("Name"))
                for o in sorted(owners):
                    if o.startswith("TINC^"):
                        sysd["nc"].append(o.split("^")[-1])
                    elif o.startswith("TIID^"):
                        sysd["ioTerminals"].append(o.split("^", 1)[1])
            try:
                import tc_links
                with open(tsproj, encoding="utf-8-sig", errors="replace") as f:
                    text = f.read().replace("\r\n", "\n")
                links = tc_links.extract_ownerb_links(text)
                sysd["links"] = sum(len(v) for v in links.values())
                sysd["linkOwners"] = len(links)
            except Exception:
                pass
        plcproj = repo_path("plcproj", self.cfg)
        if plcproj and os.path.isfile(plcproj):
            with open(plcproj, encoding="utf-8-sig", errors="replace") as f:
                sysd["plcFiles"] = len(re.findall(r"<Compile Include=", f.read()))
        self.system = sysd

    # ---- edges -----------------------------------------------------
    def outgoing(self, name):
        """[(edge_kind, target, detail)] for one type."""
        info = self.types.get(name)
        if info is None:
            return []
        edges = []
        for b in info.extends:
            edges.append(("extends", b, ""))
        for i in info.implements:
            edges.append(("implements", i, ""))
        for sec, n, t in info.members:
            b = base_type(t)
            if b in self.types:
                edges.append(("has-member", b, "%s : %s (%s)" % (n, t, sec)))
        return edges

    def incoming(self, name):
        edges = []
        for other in self.types.values():
            for kind, target, detail in self.outgoing(other.name):
                if target == name:
                    edges.append((kind, other.name, detail))
        return edges

    # ---- code search -----------------------------------------------
    def search(self, pattern, max_hits=100):
        try:
            rx = re.compile(pattern, re.I)
        except re.error:
            rx = re.compile(re.escape(pattern), re.I)
        hits = []
        for info in self.types.values():
            for label, text in info.blocks:
                if not text:
                    continue
                for i, line in enumerate(text.splitlines(), 1):
                    if rx.search(line):
                        hits.append({"file": info.rel_file,
                                     "block": label, "line": i,
                                     "text": line.strip()[:200]})
                        if len(hits) >= max_hits:
                            return hits
        return hits

    # ---- rendering ---------------------------------------------------
    def _type_oneline(self, info):
        parts = ["%s  [%s]  %s" % (info.name, info.kind, info.rel_file)]
        if info.extends:
            parts.append("extends " + ", ".join(info.extends))
        if info.implements:
            parts.append("implements " + ", ".join(info.implements))
        if info.kind == "function" and info.returns:
            parts.append(": " + info.returns)
        proj_members = ["%s:%s" % (n, base_type(t))
                        for _s, n, t in info.members
                        if base_type(t) in self.types]
        if proj_members:
            parts.append("members-> " + ", ".join(proj_members))
        if info.methods:
            parts.append("methods(%d): %s" % (
                len(info.methods), ", ".join(m["name"] for m in info.methods)))
        if info.properties:
            parts.append("props: " + ", ".join(
                "%s:%s" % (p["name"], p["type"]) for p in info.properties))
        return "\n    ".join([parts[0]] + parts[1:]) if len(parts) > 1 else parts[0]

    def render_overview(self):
        lines = []
        kinds = {}
        for info in self.types.values():
            kinds.setdefault(info.kind, []).append(info)
        lines.append("# TwinCAT project map (source-digest, no XML)")
        lines.append("plcDir: %s" % self.cfg.get("plcDir"))
        lines.append("types: %d  (%s)   visu screens: %d   external(lib) refs: %d"
                     % (len(self.types),
                        ", ".join("%s=%d" % (k, len(v))
                                  for k, v in sorted(kinds.items())),
                        len(self.visu), len(self.externals)))
        lines.append("")
        for kind in ("function-block", "program", "function", "interface",
                     "struct", "enum", "alias", "gvl"):
            infos = kinds.get(kind, [])
            if not infos:
                continue
            lines.append("## %s (%d)" % (kind, len(infos)))
            for info in sorted(infos, key=lambda x: x.name):
                lines.append(self._type_oneline(info))
            lines.append("")
        lines.append("## External (library) type references (black boxes)")
        lines.append("  " + ", ".join(sorted(self.externals)))
        lines.append("")
        lines.append("## HMI screens (%d)" % len(self.visu))
        for v in sorted(self.visu, key=lambda x: x["name"]):
            lines.append("- %s  (%s, %d elements, %d contained)"
                         % (v["name"], v["file"], v["elements"],
                            len(v["contained"])))
            if v["varInOut"]:
                lines.append("    VAR_IN_OUT: " + "; ".join(v["varInOut"]))
            if v["symbols"]:
                lines.append("    binds: " + ", ".join(v["symbols"][:20])
                             + (" ..." if len(v["symbols"]) > 20 else ""))
        lines.append("")
        lines.append(self.render_system())
        return "\n".join(lines)

    def render_type(self, name):
        info = self.types.get(name)
        if info is None:
            known = ", ".join(sorted(self.types))
            return "type not found: %s\nknown types: %s" % (name, known)
        lines = ["%s  [%s]  %s" % (info.name, info.kind, info.rel_file)]
        if info.extends:
            lines.append("extends: " + ", ".join(info.extends))
        if info.implements:
            lines.append("implements: " + ", ".join(info.implements))
        if info.kind == "function" and info.returns:
            lines.append("returns: " + info.returns)
        if info.enum_values:
            lines.append("enum values: " + ", ".join(info.enum_values))
        for sec, mems in info.sections.items():
            lines.append("")
            lines.append("%s:" % sec)
            for n, t, raw in mems:
                b = base_type(t)
                tag = ""
                if b in self.types:
                    tag = "  -> project type"
                elif b.upper() not in PRIMITIVES:
                    tag = "  [external/library]"
                lines.append("  %s : %s%s" % (n, t, tag))
        if info.methods:
            lines.append("")
            lines.append("METHODS:")
            for m in info.methods:
                sig = "%s(%s)" % (m["name"], ", ".join(m["params"]))
                if m["returns"]:
                    sig += " : " + m["returns"]
                lines.append("  " + sig)
        if info.properties:
            lines.append("")
            lines.append("PROPERTIES:")
            for p in info.properties:
                lines.append("  %s : %s" % (p["name"], p["type"]))
        lines.append("")
        lines.append(self.render_relations(name))
        return "\n".join(lines)

    def render_relations(self, name):
        out = ["relations of %s:" % name, "  outgoing:"]
        edges = self.outgoing(name)
        if not edges:
            out.append("    <none>")
        for kind, target, detail in edges:
            out.append("    %s -> %s   %s" % (kind, target, detail))
        out.append("  incoming:")
        inc = self.incoming(name)
        if not inc:
            out.append("    <none>")
        for kind, src, detail in inc:
            out.append("    %s <- %s   %s" % (kind, src, detail))
        return "\n".join(out)

    def render_search(self, pattern, max_hits):
        hits = self.search(pattern, max_hits)
        lines = ["search %r: %d hit(s) (max %d)" % (pattern, len(hits), max_hits)]
        for h in hits:
            lines.append("%s : %s:%d : %s"
                         % (h["file"], h["block"], h["line"], h["text"]))
        return "\n".join(lines)

    def render_visu(self, name=None):
        if name is None:
            lines = ["HMI screens (%d):" % len(self.visu)]
            for v in sorted(self.visu, key=lambda x: x["name"]):
                lines.append("- %s  (%s)  elements=%d varInOut=%d symbols=%d"
                             % (v["name"], v["file"], v["elements"],
                                len(v["varInOut"]), len(v["symbols"])))
                for s in v["symbols"]:
                    lines.append("    binds: " + s)
                for c in v["contained"]:
                    lines.append("    contains: " + c)
            return "\n".join(lines)
        for v in self.visu:
            if v["name"] == name or os.path.splitext(
                    os.path.basename(v["file"]))[0] == name:
                lines = ["%s  (%s)  elements=%d"
                         % (v["name"], v["file"], v["elements"])]
                if v["varInOut"]:
                    lines.append("VAR_IN_OUT:")
                    for x in v["varInOut"]:
                        lines.append("  " + x)
                if v["contained"]:
                    lines.append("contained visualizations: "
                                 + ", ".join(v["contained"]))
                if v["symbols"]:
                    lines.append("bound PLC symbols:")
                    for s in v["symbols"]:
                        lines.append("  " + s)
                return "\n".join(lines)
        return "visu not found: %s" % name

    def render_system(self):
        s = self.system
        lines = ["## System (.tsproj)"]
        lines.append("tasks:")
        for t in s.get("tasks", []):
            lines.append("  - %s (id=%s priority=%s cycle=%sns amsPort=%s%s)"
                         % (t["name"], t["id"], t["priority"],
                            t["cycleTimeNs"], t["amsPort"],
                            " DISABLED" if t["disabled"] else ""))
        if s.get("nc"):
            lines.append("NC axes/channels: " + ", ".join(s["nc"]))
        if s.get("ioTerminals"):
            lines.append("IO terminals (%d): %s"
                         % (len(s["ioTerminals"]), "; ".join(s["ioTerminals"][:12]))
                         + (" ..." if len(s["ioTerminals"]) > 12 else ""))
        lines.append("tsproj links: %d across %d OwnerB groups"
                     % (s.get("links", 0), s.get("linkOwners", 0)))
        lines.append("plcproj Compile entries: %d" % s.get("plcFiles", 0))
        return "\n".join(lines)

    # ---- json --------------------------------------------------------
    def to_jsonable(self):
        def tinfo(info):
            return {
                "name": info.name, "kind": info.kind, "file": info.rel_file,
                "extends": info.extends, "implements": info.implements,
                "returns": info.returns, "methods": info.methods,
                "properties": info.properties,
                "sections": {k: [[n, t] for n, t, _r in v]
                             for k, v in info.sections.items()},
                "enumValues": info.enum_values,
            }
        return {
            "types": {n: tinfo(i) for n, i in sorted(self.types.items())},
            "externals": sorted(self.externals),
            "visu": self.visu,
            "system": self.system,
        }


def main():
    ap = argparse.ArgumentParser(description="LLM-friendly TwinCAT project map")
    ap.add_argument("command",
                    choices=["overview", "type", "relations", "search",
                             "visu", "system"])
    ap.add_argument("arg", nargs="?", default=None)
    ap.add_argument("--max", type=int, default=100)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    idx = ProjectIndex()
    if args.command == "overview":
        print(idx.render_overview() if not args.json
              else json.dumps(idx.to_jsonable(), indent=2))
    elif args.command == "type":
        if not args.arg:
            print("tc_map: type requires a name"); return 1
        print(idx.render_type(args.arg) if not args.json else json.dumps(
            idx.to_jsonable()["types"].get(args.arg, {}), indent=2))
    elif args.command == "relations":
        if not args.arg:
            print("tc_map: relations requires a name"); return 1
        print(idx.render_relations(args.arg) if not args.json else json.dumps(
            {"outgoing": idx.outgoing(args.arg),
             "incoming": idx.incoming(args.arg)}, indent=2,
            default=str))
    elif args.command == "search":
        if not args.arg:
            print("tc_map: search requires a pattern"); return 1
        print(idx.render_search(args.arg, args.max) if not args.json else
              json.dumps(idx.search(args.arg, args.max), indent=2))
    elif args.command == "visu":
        print(idx.render_visu(args.arg) if not args.json else
              json.dumps(idx.visu, indent=2))
    elif args.command == "system":
        print(idx.render_system() if not args.json else
              json.dumps(idx.system, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
