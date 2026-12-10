#!/usr/bin/env python3
"""Inspector and static integrity checker for TwinCAT .TcVIS / .TcVMO files.

Generic and config-driven: all paths come from .tcdevloop.json (plcDir, tmc)
or CLI arguments; no project-specific names are hardcoded. The numeric
member Ids below are Beckhoff visualization platform constants.

Usage:
  python tools/tc_visu.py list [--json]
      List every .TcVIS under plcDir with its root <Visu Name> and Id GUID,
      plus a duplicate-GUID check (root and element GUIDs) across files.
  python tools/tc_visu.py inspect <file-or-visu-name> [--json]
      Summarize one visualization: VAR_IN_OUT declarations, all visual
      elements (text, tap variable, STSnippet, DeactivateInput bindings),
      and VisuFbFrame elements (contained visualizations + reference
      bindings, null BasicTypeNodeValue highlighted).
  python tools/tc_visu.py grep <pattern> [--json]
      Regex-search expressions (BasicTypeNodeValue / STSnippet / Value)
      across all .TcVIS files; prints file : elementId : tag : value.
  python tools/tc_visu.py check [--tmc PATH] [--json]
      Run static integrity checks on all .TcVIS and .TcVMO files:
        - XML well-formedness and closing </TcPlcObject>
        - GeneratedVisuFbDescription/FbGuid is DISTINCT from root <Visu Id>
          (TwinCAT 3.1.4024.65 rejects FbGuid == Visu Id as "The object GUID
          '...' is not valid")
        - every VisualElementOwningObjectGuid matches the file's
          GeneratedVisuFbDescription/FbGuid
        - for Dialog screens (<v n="VisuUsageType">1</v>),
          GeneratedVisuFbDescription/FbMethods includes all 6 TwinCAT 4024.65
          dialog methods (GetDialogInterface, GetDialogInterfaceSize,
          GetInstance, GetResult, SetDialogInterface, SetResult); regular
          visualizations (VisuUsageType=0) intentionally omit these 6 methods
        - unique root <Visu Id>, FbGuid, LMGuids, and generated global/dialog
          GUIDs across files
        - no null <n n="BasicTypeNodeValue" /> frame bindings
        - frame references (VisNodeRefs33 / ContainedVisualizations33), dual
          iCount parity, child VAR_IN_OUT interface parity, and TcVMO
          StartVisu / StartVisu33 resolve to existing visualizations
        - m_bStaticElement=false when dynamic bindings exist; VisuFbLabel not
          bound to TextVariable (2477733581L)
        - DataVariableInformation/DataArrayType parity against live ST array
          declarations (VisuFbComboBoxArray / VisuFbElemTable)
        - advisory warning when VisuId XOR FbGuid != PLC_Project_GUID
        - no InputBoxInputAction with UseTextOutputVariable=true and empty
          TextVariable
        - dotted PLC symbol paths resolve against live .Tc* sources + PLC.tmc
      Exit 0 = pass (warnings allowed), 1 = errors found.
  python tools/tc_visu.py fix-guids [--dry-run] [--include-elements] [--sync-xor] [TARGET ...]
      Upgrade / repair .TcVIS files for TwinCAT 3.1.4024.65:
        - if GeneratedVisuFbDescription/FbGuid equals root <Visu Id> (GUID
          collision), or with --sync-xor when FbGuid != VisuId XOR PLC_Project_GUID,
          derive FbGuid = VisuId XOR PLC_Project_GUID (fallback: UUIDv4) and
          update all VisualElementOwningObjectGuid entries (never alters <Visu Id>)
        - sync any mismatched VisualElementOwningObjectGuid to FbGuid
        - for Dialog screens (VisuUsageType=1), insert any missing TwinCAT
          4024.65 dialog FbMethods with fresh UUIDv4 GUIDs (alphabetical order)
        - with --include-elements, also regenerate duplicate
          VisualElementIdentification GUIDs across files
      Optional TARGET args restrict edits to specific files/visu names.
      Preserves UTF-8 BOM and CRLF.

  <file-or-visu-name> may be a repo-relative path
  (BB-Seedra-4024/PLC/VISUs/Modes/V_ManualMode.TcVIS), a path relative to
  plcDir, or a short visu name (V_ManualMode).
"""

import argparse
import json
import os
import re
import sys
import uuid
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config, repo_path

# Beckhoff visualization member Ids (platform constants).
ID_TEXT = "390574330L"            # element text
ID_TEXT_ID = "823443203L"         # GlobalTextList TextID
ID_TEXT_VARIABLE = "2477733581L"  # element text output variable
ID_TAP_VARIABLE = "1186196937L"   # toggle/tap input variable
ID_DEACTIVATE_INPUT = "2496894244L"  # DeactivateInput (disable) binding
ID_INVISIBLE = "2880254039L"      # Invisible state binding
ID_COLOR_TOGGLE = "1999528970L"   # ColorToggle (normal vs alarm color) binding
ID_FB_REFERENCE = "6236693L"      # FB instance reference of a frame/input
ID_POS_X = "1649127785L"          # TopLeft X
ID_POS_Y = "357335551L"           # TopLeft Y
ID_WIDTH = "2422045748L"          # Width
ID_HEIGHT = "2134141914L"         # Height

GUID_RE = re.compile(
    r"\{[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\}"
)
DOTTED_PATH_RE = re.compile(
    r"\b([A-Za-z_][A-Za-z0-9_]*(?:\[[^\]]*\])?(?:\.[A-Za-z_][A-Za-z0-9_]*(?:\[[^\]]*\])?)+)\b"
)

INTERESTING_MEMBER_IDS = (ID_TEXT, ID_TAP_VARIABLE, ID_DEACTIVATE_INPUT)

# Dialog methods required in GeneratedVisuFbDescription/FbMethods by TwinCAT
# 3.1.4024.65 ONLY for Dialog visualizations (<v n="VisuUsageType">1</v>).
# Regular visualizations (VisuUsageType=0) have 31 methods and XAE intentionally
# strips these 6 dialog methods on save.
REQUIRED_DIALOG_FB_METHODS_4024_65 = (
    "GetDialogInterface",
    "GetDialogInterfaceSize",
    "GetInstance",
    "GetResult",
    "SetDialogInterface",
    "SetResult",
)
REQUIRED_FB_METHODS_4024_65 = REQUIRED_DIALOG_FB_METHODS_4024_65


def _is_dialog_visu(root):
    """Return True iff the .TcVIS ObjectProperties declare VisuUsageType == 1 (Dialog)."""
    op = root.find("Visu/ObjectProperties")
    if op is None:
        return False
    for v in op.iter("v"):
        if v.get("n") == "VisuUsageType":
            return (v.text or "").strip() == "1"
    return False


def visu_files(cfg):
    """All .TcVIS files under plcDir, sorted, as repo-relative paths."""
    plc_dir = repo_path("plcDir", cfg)
    if not plc_dir or not os.path.isdir(plc_dir):
        return []
    out = []
    for dirpath, _dirnames, filenames in os.walk(plc_dir):
        for fn in filenames:
            if fn.lower().endswith(".tcvis"):
                out.append(os.path.relpath(os.path.join(dirpath, fn), REPO))
    return sorted(out)


def resolve_visu(cfg, arg):
    """Accept repo-relative path, plcDir-relative path, absolute path, or
    a visu name (file stem or root <Visu Name>). Returns abs path or None."""
    candidates = [arg]
    if not os.path.isabs(arg):
        candidates.append(os.path.join(REPO, arg))
        plc_dir = repo_path("plcDir", cfg)
        if plc_dir:
            candidates.append(os.path.join(plc_dir, arg))
    for c in candidates:
        if os.path.isfile(c):
            return c
    # short name: match file stem or root Visu Name
    needle = arg[:-6] if arg.lower().endswith(".tcvis") else arg
    for rel in visu_files(cfg):
        path = os.path.join(REPO, rel)
        if os.path.splitext(os.path.basename(rel))[0] == needle:
            return path
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError:
            continue
        visu = root.find("Visu")
        if visu is not None and visu.get("Name") == needle:
            return path
    return None


def parse_visu(path):
    return ET.parse(path).getroot()


def iter_elements(root):
    """Yield (index, <o>) for every visual element: an <o> node with a direct
    <v n="VisualElementIdentifier"> child. Document order."""
    idx = 0
    for o in root.iter("o"):
        for v in o.findall("v"):
            if v.get("n") == "VisualElementIdentifier":
                yield idx, o
                idx += 1
                break


def field(elem, name):
    for v in elem.findall("v"):
        if v.get("n") == name:
            return v.text or ""
    return None


def elem_id(elem):
    return unq(field(elem, "VisualElementIdentifier")) or "?"


def unq(val):
    """Strip the surrounding double quotes TwinCAT puts on string values."""
    if val is None:
        return None
    if len(val) >= 2 and val.startswith('"') and val.endswith('"'):
        return val[1:-1]
    return val


def own_subtree(elem):
    """Yield elem and its descendants, but do not descend into nested visual
    elements (so members of a frame do not include members of child frames)."""
    stack = [elem]
    while stack:
        e = stack.pop()
        yield e
        for ch in e:
            if ch.tag == "o" and any(
                    v.get("n") == "VisualElementIdentifier"
                    for v in ch.findall("v")):
                continue  # nested visual element, handled separately
            stack.append(ch)


def members(elem):
    """Collect {member Id: value} of a visual element (excluding nested
    elements). Complex members (lists/structs) are marked '<...>'."""
    out = {}
    for e in own_subtree(elem):
        if e.tag != "o":
            continue
        vs = e.findall("v")
        d = {v.get("n"): (v.text or "") for v in vs}
        if d.get("Id") and "Value" in d:
            out[d["Id"]] = d["Value"]
        elif d.get("Id"):
            out.setdefault(d["Id"], "<complex>")
    return out


def complex_inputs(elem):
    """ConfiguredComplexInputs of an element: list of dicts with
    name/signature, fb reference, and tap variable."""
    out = []
    for a in own_subtree(elem):
        if a.tag != "a" or a.get("n") != "ConfiguredComplexInputs":
            continue
        for ci in a.findall("o"):
            info = {
                "input": field(ci, "Name") or "?",
                "signature": field(ci, "SignatureName") or "",
                "fbReference": None,
                "tapVariable": None,
            }
            for e in own_subtree(ci):
                if e.tag == "o":
                    d = {v.get("n"): v for v in e.findall("v")}
                    mid = d.get("Id")
                    if mid is not None and mid.text == ID_FB_REFERENCE \
                            and "Value" in d:
                        info["fbReference"] = unq(d["Value"].text or "")
                    elif mid is not None and mid.text == ID_TAP_VARIABLE \
                            and "Value" in d:
                        info["tapVariable"] = unq(d["Value"].text or "")
            out.append(info)
    return out


def references(elem, parent):
    """All variable reference bindings of an element: pairs of
    TypeNodeName (PLC member) and BasicTypeNodeValue (expression).
    A <n n="BasicTypeNodeValue" /> null binding is reported as null."""
    out = []
    for e in own_subtree(elem):
        if e.tag != "v" or e.get("n") != "TypeNodeName":
            continue
        member = unq(e.text or "")
        node = e
        value = None
        null = False
        while node is not None:
            for d in node.iter():
                if d.tag == "v" and d.get("n") == "BasicTypeNodeValue":
                    value = unq(d.text or "")
                    break
                if d.tag == "n" and d.get("n") == "BasicTypeNodeValue":
                    null = True
                    break
            if value is not None or null:
                break
            node = parent.get(node)
        if value is not None or null:
            out.append({"member": member, "value": value, "null": null})
    # drop TwinCAT dynamic-array internal nodes and duplicates
    seen = set()
    uniq = []
    for r in out:
        m = r["member"] or ""
        if not m or m.startswith("[") or m in ("iCount", "m_References",
                                               "pReferences"):
            continue
        key = (m, r["value"], r["null"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(r)
    return uniq


def st_snippets(elem):
    out = []
    for e in own_subtree(elem):
        if e.tag == "v" and e.get("n") == "STSnippet":
            out.append(e.text or "")
    return out


def var_in_out(root):
    """VAR_IN_OUT block lines from the TextDocument, if present."""
    for td in root.iter("o"):
        if td.get("n") == "TextDocument" and td.get("t") == "TextDocument":
            lines = []
            for v in td.iter("v"):
                if v.get("n") == "Text":
                    lines.append((v.text or "").strip('"'))
            if not lines:
                return []
            start = next((i for i, l in enumerate(lines)
                          if "VAR_IN_OUT" in l), None)
            if start is None:
                return []
            block = [lines[start]]
            for l in lines[start + 1:]:
                block.append(l)
                if "END_VAR" in l:
                    break
            return block
    return []


def cmd_list(cfg, as_json):
    rows = []
    guids = {}  # guid -> [ (file, kind) ]
    for rel in visu_files(cfg):
        path = os.path.join(REPO, rel)
        try:
            root = parse_visu(path)
        except ET.ParseError as exc:
            rows.append({"file": rel, "name": None, "id": None,
                         "error": str(exc)})
            continue
        visu = root.find("Visu")
        name = visu.get("Name") if visu is not None else None
        vid = visu.get("Id") if visu is not None else None
        rows.append({"file": rel, "name": name, "id": vid})
        if vid:
            guids.setdefault(vid, []).append((rel, "root"))
        for v in root.iter("v"):
            if v.get("n") == "VisualElementIdentification" and v.text:
                guids.setdefault(v.text, []).append((rel, "element"))
    dupes = {g: locs for g, locs in guids.items()
             if len({f for f, _k in locs}) > 1 or len(locs) > 1}
    if as_json:
        print(json.dumps({"files": rows, "duplicateGuids": dupes}, indent=2))
        return 0
    for r in rows:
        if r.get("error"):
            print("%-70s ERROR: %s" % (r["file"], r["error"]))
        else:
            print("%-70s %-30s %s" % (r["file"], r["name"], r["id"]))
    if dupes:
        print("\nDUPLICATE GUIDs across .TcVIS files:")
        for g, locs in sorted(dupes.items()):
            print("  %s" % g)
            for f, kind in locs:
                print("    - %s (%s)" % (f, kind))
    else:
        print("\nNo duplicate root/element GUIDs across .TcVIS files.")
    return 0


def inspect_one(cfg, arg):
    path = resolve_visu(cfg, arg)
    if not path:
        print("tc_visu: visualization not found: %s" % arg)
        return 1
    rel = os.path.relpath(path, REPO)
    root = parse_visu(path)
    visu = root.find("Visu")
    name = visu.get("Name") if visu is not None else os.path.basename(path)
    vid = visu.get("Id") if visu is not None else None

    vio = var_in_out(root)
    parent = {c: p for p in root.iter() for c in p}
    elements = []
    for idx, o in iter_elements(root):
        tname = unq(field(o, "VisualElementTypeName")) or ""
        ename = unq(field(o, "VisualElementName")) or ""
        mem = members(o)
        color_tog = unq(mem.get(ID_COLOR_TOGGLE))
        if color_tog == "<toggle/tap variable>":
            color_tog = None
        rect = None
        if all(k in mem for k in (ID_POS_X, ID_POS_Y, ID_WIDTH, ID_HEIGHT)):
            rect = {
                "x": unq(mem.get(ID_POS_X)),
                "y": unq(mem.get(ID_POS_Y)),
                "w": unq(mem.get(ID_WIDTH)),
                "h": unq(mem.get(ID_HEIGHT)),
            }
        entry = {
            "index": idx,
            "id": elem_id(o),
            "type": tname,
            "name": ename,
            "rect": rect,
            "text": unq(mem.get(ID_TEXT)),
            "textId": unq(mem.get(ID_TEXT_ID)),
            "textVariable": unq(mem.get(ID_TEXT_VARIABLE)),
            "invisible": unq(mem.get(ID_INVISIBLE)),
            "colorToggle": color_tog,
            "deactivateInput": unq(mem.get(ID_DEACTIVATE_INPUT)),
            "fbReference": unq(mem.get(ID_FB_REFERENCE)),
            "stSnippets": [unq(s) for s in st_snippets(o)],
            "inputs": complex_inputs(o),
            "references": references(o, parent),
        }
        if tname == "VisuFbFrame":
            contained = []
            for e in own_subtree(o):
                if e.tag == "a" and e.get("n") == "ContainedVisualizations33":
                    contained = [unq(v.text or "") for v in e.findall("v")]
            entry["containedVisualizations"] = contained
        elements.append(entry)
    return rel, name, vid, vio, elements


def cmd_inspect(cfg, arg, as_json):
    rel, name, vid, vio, elements = inspect_one(cfg, arg)
    if as_json:
        print(json.dumps({
            "file": rel, "visu": name, "id": vid,
            "varInOut": vio, "elements": elements,
        }, indent=2))
        return 0
    print("file: %s" % rel)
    print("visu: %s  id: %s" % (name, vid))
    print("\nVAR_IN_OUT:")
    if vio:
        for l in vio:
            print("  " + l)
    else:
        print("  <none>")
    print("\nElements (%d):" % len(elements))
    for e in elements:
        rect_s = ""
        if e.get("rect"):
            r = e["rect"]
            rect_s = "  rect=(%s,%s %sx%s)" % (r["x"], r["y"], r["w"], r["h"])
        print("  [%d] %s  type=%s name=%s%s" % (
            e["index"], e["id"], e["type"], e["name"], rect_s))
        if e["text"] is not None:
            extras = []
            if e.get("textId"):
                extras.append("textId=%s" % e["textId"])
            if e.get("textVariable"):
                extras.append("textVar=%s" % e["textVariable"])
            ext_s = ("  (%s)" % ", ".join(extras)) if extras else ""
            print("       text: %s%s" % (e["text"], ext_s))
        elif e.get("textVariable"):
            print("       textVar: %s" % e["textVariable"])
        if e.get("invisible"):
            print("       invisible: %s" % e["invisible"])
        if e.get("colorToggle"):
            print("       colorToggle: %s" % e["colorToggle"])
        if e["deactivateInput"] is not None:
            print("       deactivateInput: %s" % e["deactivateInput"])
        if e["fbReference"]:
            print("       fbReference: %s" % e["fbReference"])
        for s in e["stSnippets"]:
            for line in s.strip().splitlines():
                if line.strip():
                    print("       stSnippet: %s" % line)
        for ci in e["inputs"]:
            line = "       input: %s (%s)" % (ci["input"], ci["signature"])
            if ci["fbReference"]:
                line += " fb=%s" % ci["fbReference"]
            if ci["tapVariable"]:
                line += " tap=%s" % ci["tapVariable"]
            print(line)
        for ref in e["references"]:
            if ref["null"]:
                print("       ref: %s = <null BasicTypeNodeValue>"
                      % ref["member"])
            else:
                print("       ref: %s = %s" % (ref["member"], ref["value"]))
        if "containedVisualizations" in e:
            print("       containedVisualizations: %s"
                  % ", ".join(e["containedVisualizations"]))
    return 0


def cmd_grep(cfg, pattern, as_json):
    try:
        rx = re.compile(pattern, re.I)
    except re.error:
        rx = re.compile(re.escape(pattern), re.I)
    hits = []
    for rel in visu_files(cfg):
        path = os.path.join(REPO, rel)
        try:
            root = parse_visu(path)
        except ET.ParseError:
            continue
        for _idx, o in iter_elements(root):
            eid = elem_id(o)
            for e in own_subtree(o):
                if e.tag != "v":
                    continue
                tag = e.get("n")
                if tag not in ("BasicTypeNodeValue", "STSnippet", "Value"):
                    continue
                val = unq(e.text or "")
                if val and rx.search(val):
                    hits.append({"file": rel, "element": eid,
                                 "tag": tag, "value": val})
    if as_json:
        print(json.dumps(hits, indent=2))
        return 0
    for h in hits:
        v = h["value"].replace("\r", " ").replace("\n", "\\n")
        if len(v) > 160:
            v = v[:157] + "..."
        print("%s : %s : %s : %s" % (h["file"], h["element"], h["tag"], v))
    print("(%d hits)" % len(hits))
    return 0


def _vmo_files(cfg):
    """All .TcVMO files under plcDir, sorted, as repo-relative paths."""
    plc_dir = repo_path("plcDir", cfg)
    if not plc_dir or not os.path.isdir(plc_dir):
        return []
    out = []
    for dirpath, _dirnames, filenames in os.walk(plc_dir):
        for fn in filenames:
            if fn.lower().endswith(".tcvmo"):
                out.append(os.path.relpath(os.path.join(dirpath, fn), REPO))
    return sorted(out)


def _load_tmc_index(tmc_path):
    """Build a lightweight symbol & datatype lookup table from PLC.tmc."""
    if not tmc_path or not os.path.isfile(tmc_path):
        return None
    try:
        root = ET.parse(tmc_path).getroot()
    except ET.ParseError:
        return None
    symbols = {}
    roots = set()
    for sym in root.iter("Symbol"):
        nm = sym.findtext("Name")
        bt = sym.findtext("BaseType")
        if nm and bt:
            symbols[nm.lower()] = bt
            if "." in nm:
                roots.add(nm.split(".", 1)[0].lower())
    dtypes = {}
    for dt in root.iter("DataType"):
        nm = dt.findtext("Name")
        if not nm:
            continue
        ext = dt.findtext("ExtendsType")
        base = dt.findtext("BaseType")
        is_arr = dt.find("ArrayInfo") is not None
        fields = {}
        for si in dt.findall("SubItem"):
            fn = si.findtext("Name")
            ft = si.findtext("Type")
            if fn:
                fields[fn.lower()] = ft
        methods = set()
        for meth in dt.findall("Method"):
            mn = meth.findtext("Name")
            if mn:
                low = mn.lower()
                methods.add(low)
                if low.startswith("get_"):
                    methods.add(low[4:])
                elif low.startswith("set_"):
                    methods.add(low[4:])
        info = {
            "extends": ext, "base": base, "is_array": is_arr,
            "fields": fields, "methods": methods,
        }
        dtypes[nm.lower()] = info
        if "." in nm:
            dtypes.setdefault(nm.split(".")[-1].lower(), info)
    return {"symbols": symbols, "roots": roots, "dtypes": dtypes}


def _lookup_tmc_field(dtypes, dtype_name, field_name):
    """Resolve field_name on dtype_name via SubItem / ExtendsType / ArrayInfo.
    Returns (found, next_type, type_is_known)."""
    seen = set()
    cur = dtype_name
    any_known = False
    fl = field_name.lower()
    while cur and cur.lower() not in seen:
        seen.add(cur.lower())
        dt = dtypes.get(cur.lower())
        if dt is None and "." in cur:
            dt = dtypes.get(cur.split(".")[-1].lower())
        if dt is None:
            break
        any_known = True
        if dt["is_array"] and dt["base"]:
            cur = dt["base"]
            continue
        if fl in dt["fields"]:
            return True, dt["fields"][fl], True
        if fl in dt["methods"]:
            return True, None, True
        cur = dt["extends"]
    return False, None, any_known


def _check_tmc_path(tmc_idx, path):
    """Validate a dotted PLC symbol path against the TMC index.
    Non-TMC roots (e.g. VisuDialogs.*, GlobalImages.*, local VAR_IN_OUT) pass."""
    if tmc_idx is None:
        return True, None
    clean = re.sub(r"\[[^\]]*\]", "", path)
    parts = clean.split(".")
    if len(parts) < 2 or parts[0].lower() not in tmc_idx["roots"]:
        return True, None
    symbols = tmc_idx["symbols"]
    dtypes = tmc_idx["dtypes"]
    for k in range(len(parts), 0, -1):
        pref = ".".join(parts[:k]).lower()
        if pref in symbols:
            cur_type = symbols[pref]
            for seg in parts[k:]:
                if not cur_type:
                    return True, None
                ok, nxt, known = _lookup_tmc_field(dtypes, cur_type, seg)
                if not known:
                    return True, None
                if not ok:
                    return False, "member '%s' not found on type '%s'" % (seg, cur_type)
                cur_type = nxt
            return True, None
    return False, "symbol '%s' not found in PLC.tmc" % clean


def _load_source_index(cfg):
    """Build a fresh symbol & datatype lookup table from project .Tc* sources
    (via tc_map.parse_tc_file) so newly added struct/FB fields validate BEFORE
    PLC.tmc is regenerated by the compiler."""
    try:
        import tc_map
    except ImportError:
        return None
    plc_dir = repo_path("plcDir", cfg)
    if not plc_dir or not os.path.isdir(plc_dir):
        return None
    types = {}
    roots = set()
    for dirpath, dirnames, filenames in os.walk(plc_dir):
        dirnames[:] = [d for d in dirnames if d not in tc_map.EXCLUDE_DIRS]
        for fn in filenames:
            if not fn.lower().endswith(tc_map.CODE_EXTS):
                continue
            ti = tc_map.parse_tc_file(os.path.join(dirpath, fn))
            if ti is None:
                continue
            low = ti.name.lower()
            if ti.kind in ("program", "gvl"):
                roots.add(low)
            fields = {}
            raw_fields = {}
            for _sec, mname, mtype in ti.members:
                fields[mname.lower()] = tc_map.base_type(mtype)
                raw_fields[mname.lower()] = mtype
            props = {}
            raw_props = {}
            for p in ti.properties:
                props[p["name"].lower()] = tc_map.base_type(p["type"])
                raw_props[p["name"].lower()] = p["type"]
            methods = {m["name"].lower() for m in ti.methods}
            enum_vals = {ev.lower() for ev in ti.enum_values}
            types[low] = {
                "name": ti.name,
                "kind": ti.kind,
                "extends": [e.lower() for e in ti.extends],
                "fields": fields,
                "raw_fields": raw_fields,
                "props": props,
                "raw_props": raw_props,
                "methods": methods,
                "enum_values": enum_vals,
            }
    if not types:
        return None
    return {"types": types, "roots": roots, "primitives": tc_map.PRIMITIVES}


def _load_gtlo_text_ids(cfg):
    """Collect all TextID strings defined in *.TcGTLO files under plcDir."""
    plc_dir = repo_path("plcDir", cfg)
    if not plc_dir or not os.path.isdir(plc_dir):
        return set()
    ids = set()
    for dirpath, _dirnames, filenames in os.walk(plc_dir):
        for fn in filenames:
            if not fn.lower().endswith(".tcgtlo"):
                continue
            path = os.path.join(dirpath, fn)
            try:
                root = ET.parse(path).getroot()
            except ET.ParseError:
                continue
            for row in root.iter("o"):
                tid = unq(field(row, "TextID"))
                if tid:
                    ids.add(tid)
    return ids


def _check_tmc_from_type(tmc_idx, start_type, segs):
    """Validate remaining path segments starting from a known type name in TMC."""
    if tmc_idx is None:
        return True, None
    dtypes = tmc_idx["dtypes"]
    cur_type = start_type
    for seg in segs:
        if not cur_type:
            return True, None
        ok, nxt, known = _lookup_tmc_field(dtypes, cur_type, seg)
        if not known:
            return True, None
        if not ok:
            return False, "member '%s' not found on type '%s'" % (seg, cur_type)
        cur_type = nxt
    return True, None


def _lookup_source_field(src_idx, dtype_name, field_name):
    """Resolve field_name on a project-local type in src_idx, walking EXTENDS.
    Returns (status, next_type_or_ext_base, owner_name) where status is
    'found' | 'external_base' | 'missing'."""
    types = src_idx["types"]
    seen = set()
    cur = dtype_name.lower()
    fl = field_name.lower()
    ext_base = None
    first_owner = None
    while cur and cur not in seen:
        seen.add(cur)
        ti = types.get(cur)
        if ti is None:
            ext_base = cur
            break
        if first_owner is None:
            first_owner = ti["name"]
        if fl in ti["fields"]:
            return "found", ti["fields"][fl], ti["name"]
        if fl in ti["props"]:
            return "found", ti["props"][fl], ti["name"]
        if fl in ti["methods"] or fl in ti["enum_values"]:
            return "found", None, ti["name"]
        if ti["extends"]:
            nxt = ti["extends"][0]
            if nxt in types:
                cur = nxt
            else:
                ext_base = nxt
                break
        else:
            break
    if ext_base:
        return "external_base", ext_base, first_owner
    return "missing", None, first_owner or dtype_name


def _check_symbol_path(tmc_idx, src_idx, path):
    """Validate a dotted PLC symbol path against live .Tc* sources first (avoiding
    stale PLC.tmc false-negatives before build), falling back to PLC.tmc for
    library types/base classes and non-source roots."""
    clean = re.sub(r"\[[^\]]*\]", "", path)
    parts = clean.split(".")
    if len(parts) < 2:
        return True, None
    r0 = parts[0].lower()
    if src_idx is not None and r0 in src_idx["roots"]:
        types = src_idx["types"]
        prims = src_idx["primitives"]
        cur_type = r0
        for i, seg in enumerate(parts[1:], start=1):
            if not cur_type or cur_type.upper() in prims:
                return True, None
            if cur_type.lower() not in types:
                return _check_tmc_from_type(tmc_idx, cur_type, parts[i:])
            status, nxt, owner = _lookup_source_field(src_idx, cur_type, seg)
            if status == "found":
                cur_type = nxt
                continue
            if status == "external_base":
                return _check_tmc_from_type(tmc_idx, nxt, parts[i:])
            return False, "member '%s' not found on type '%s'" % (seg, owner)
        return True, None
    return _check_tmc_path(tmc_idx, path)


def _strip_st_comments_and_strings(snippet):
    """Strip // comments and '...' string literals from STSnippet text."""
    lines = []
    for line in snippet.splitlines():
        line = re.sub(r"'[^']*'", "''", line)
        idx = line.find("//")
        if idx != -1:
            line = line[:idx]
        lines.append(line)
    return "\n".join(lines)


ZERO_GUID = "{00000000-0000-0000-0000-000000000000}"
GEN_GLOBAL_GUID_TAGS = (
    "GeneratedGlobalVisuVarsGuid",
    "GeneratedGlobalTheVisuVarlistGuid",
    "GeneratedGlobalVisuConstants",
    "VisuRegisterGvl",
    "DialogDut",
)
ARRAY_DECL_RE = re.compile(
    r"^\s*ARRAY\s*\[\s*([^.\s\]]+)\s*\.\.\s*([^\s\]]+)\s*\]\s*OF\s+(.+?)\s*$",
    re.I,
)


def _parse_vio_names(root):
    """Extract declared VAR_IN_OUT parameter names from a .TcVIS root."""
    lines = var_in_out(root)
    if not lines:
        return []
    text = "\n".join(lines)
    text = re.sub(r"\(\*.*?\*\)", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    text = re.sub(r"\bVAR_IN_OUT\b|\bEND_VAR\b", " ", text, flags=re.I)
    names = []
    for stmt in text.split(";"):
        stmt = stmt.strip()
        if ":" not in stmt:
            continue
        lhs = stmt.split(":", 1)[0]
        for nm in lhs.split(","):
            nm = nm.strip()
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", nm):
                names.append(nm)
    return names


def _resolve_source_raw_type(src_idx, path):
    """Resolve a dotted PLC symbol path to its raw ST type declaration string
    (e.g. 'ARRAY[0..30] OF STRING(50)') from project sources, or None."""
    if src_idx is None or not path:
        return None
    clean = re.sub(r"\[[^\]]*\]", "", path.strip())
    parts = clean.split(".")
    if len(parts) < 2 or parts[0].lower() not in src_idx["roots"]:
        return None
    types = src_idx["types"]
    cur_type = parts[0].lower()
    last_raw = None
    for seg in parts[1:]:
        if not cur_type:
            return None
        fl = seg.lower()
        seen = set()
        found = False
        cur = cur_type.lower()
        while cur and cur not in seen:
            seen.add(cur)
            ti = types.get(cur)
            if ti is None:
                return None
            if fl in ti["fields"]:
                last_raw = ti["raw_fields"][fl]
                cur_type = ti["fields"][fl]
                found = True
                break
            if fl in ti["props"]:
                last_raw = ti["raw_props"][fl]
                cur_type = ti["props"][fl]
                found = True
                break
            cur = ti["extends"][0] if ti["extends"] else None
        if not found:
            return None
    return last_raw


def _norm_elem_type(elem_str):
    """Normalize an IEC array element type for DataArrayType parity checks."""
    s = re.sub(r"\s+", "", elem_str.strip()).upper()
    tail = s.split(".")[-1]
    if tail == "T_MAXSTRING":
        return "STRING(255)"
    if tail == "STRING":
        return "STRING(80)"
    if tail == "WSTRING":
        return "WSTRING(80)"
    m = re.fullmatch(r"(W?STRING)\((\d+)\)", tail)
    if m:
        return "%s(%s)" % (m.group(1), m.group(2))
    return tail


def _array_types_compatible(visu_type, st_type):
    """Compare Visu DataArrayType against raw ST ARRAY declaration.
    Numeric bounds are compared when both sides are integer literals;
    symbolic bounds (e.g. GVL constants) are allowed. Element types must match."""
    m1 = ARRAY_DECL_RE.match(visu_type or "")
    m2 = ARRAY_DECL_RE.match(st_type or "")
    if not m1 or not m2:
        return True
    lo1, hi1, el1 = m1.groups()
    lo2, hi2, el2 = m2.groups()
    int_re = re.compile(r"^-?\d+$")
    if int_re.match(lo1) and int_re.match(lo2) and int(lo1) != int(lo2):
        return False
    if int_re.match(hi1) and int_re.match(hi2) and int(hi1) != int(hi2):
        return False
    return _norm_elem_type(el1) == _norm_elem_type(el2)


def check_all(cfg, tmc_override=None):
    """Run static integrity checks across all .TcVIS and .TcVMO files.
    Returns dict with keys: errors, warnings, filesChecked."""
    errors = []
    warnings = []
    files = visu_files(cfg)
    tmc_path = tmc_override or repo_path("tmc", cfg)
    tmc_idx = _load_tmc_index(tmc_path)
    src_idx = _load_source_index(cfg)
    gtlo_ids = _load_gtlo_text_ids(cfg)
    plc_proj_guid = _read_plc_project_guid(cfg)

    visu_names = set()
    visu_vio = {}     # visu_name -> [VAR_IN_OUT param names]
    parsed = []
    root_guids = {}   # lower_guid -> [rel]
    fb_guids = {}     # lower_guid -> [(rel, section)]
    elem_guids = {}   # lower_guid -> [rel]
    lm_guids = {}     # lower_guid -> [rel]
    gen_global_guids = {}  # (tag_name, lower_guid) -> [rel]

    for rel in files:
        path = os.path.join(REPO, rel)
        raw = open(path, "rb").read()
        if not raw.rstrip().endswith(b"</TcPlcObject>"):
            errors.append("%s: truncated XML (does not end with </TcPlcObject>)" % rel)
            continue
        try:
            root = ET.fromstring(raw.decode("utf-8-sig", errors="replace"))
        except ET.ParseError as exc:
            errors.append("%s: XML parse error: %s" % (rel, exc))
            continue
        visu = root.find("Visu")
        if visu is None:
            errors.append("%s: missing root <Visu> element" % rel)
            continue
        name = visu.get("Name") or ""
        vid = visu.get("Id") or ""
        if name:
            visu_names.add(name)
            visu_vio[name] = _parse_vio_names(root)
        if not GUID_RE.fullmatch(vid):
            errors.append("%s: malformed root <Visu Id=\"%s\">" % (rel, vid))
        else:
            root_guids.setdefault(vid.lower(), []).append(rel)
        parsed.append((rel, name, vid, root))

    # Duplicate root <Visu Id>
    for g, locs in sorted(root_guids.items()):
        if len(locs) > 1:
            errors.append("duplicate root <Visu Id> %s in: %s" % (g, ", ".join(locs)))

    # Per-file deep checks
    for rel, name, vid, root in parsed:
        vid_low = vid.lower()
        parent = {c: p for p in root.iter() for c in p}

        # 1. Extract GeneratedVisuFbDescription FbGuid & FbMethods, and check
        #    all GenericFbDescription FbGuids across files.
        #    TwinCAT 3.1.4024.65 rule:
        #      - GeneratedVisuFbDescription/FbGuid MUST be distinct from root <Visu Id>
        #        (equal GUIDs collide -> "The object GUID '...' is not valid.")
        #      - every VisualElementOwningObjectGuid MUST match GeneratedVisuFbDescription/FbGuid
        #      - for Dialog screens (VisuUsageType=1), GeneratedVisuFbDescription/FbMethods
        #        must contain the 6 TwinCAT 4024.65 dialog methods
        is_dialog = _is_dialog_visu(root)
        gen_fb_guid = None
        for o in root.iter("o"):
            if o.get("t") != "GenericFbDescription":
                continue
            sec = o.get("n") or "?"
            fg = field(o, "FbGuid")
            if not fg:
                continue
            if not GUID_RE.fullmatch(fg):
                errors.append("%s: malformed FbGuid in %s: %s" % (rel, sec, fg))
                continue
            if sec == "GeneratedVisuFbDescription":
                gen_fb_guid = fg
                if fg.lower() == vid_low:
                    errors.append(
                        "%s: GeneratedVisuFbDescription FbGuid %s collides with root <Visu Id> "
                        "(TwinCAT 4024.65 requires a distinct FbGuid; run 'tc_visu.py fix-guids')"
                        % (rel, fg)
                    )
                d_meth = o.find("d")
                if is_dialog and d_meth is not None and d_meth.get("n") == "FbMethods":
                    vals = [v.text for v in d_meth.findall("v")]
                    present = {vals[i] for i in range(0, len(vals), 2) if vals[i]}
                    missing_m = [m for m in REQUIRED_DIALOG_FB_METHODS_4024_65 if m not in present]
                    if missing_m:
                        errors.append(
                            "%s: GeneratedVisuFbDescription (Dialog) missing %d TwinCAT 4024.65 FbMethods: %s "
                            "(run 'tc_visu.py fix-guids')"
                            % (rel, len(missing_m), ", ".join(missing_m))
                        )
            fb_guids.setdefault(fg.lower(), []).append((rel, sec))

        # 2. Every VisualElementOwningObjectGuid must match GeneratedVisuFbDescription/FbGuid
        expected_owning = gen_fb_guid or vid
        bad_owning = sorted({
            (v.text or "").strip()
            for v in root.iter("v")
            if v.get("n") == "VisualElementOwningObjectGuid"
            and (v.text or "").strip().lower() != expected_owning.lower()
        })
        if bad_owning:
            errors.append(
                "%s: VisualElementOwningObjectGuid mismatch %s (expected FbGuid %s)"
                % (rel, ", ".join(bad_owning), expected_owning)
            )

        # 3. Element GUID collection (duplicates reported as warning)
        for v in root.iter("v"):
            if v.get("n") == "VisualElementIdentification" and v.text:
                elem_guids.setdefault(v.text.strip().lower(), []).append(rel)

        # 4. Null BasicTypeNodeValue check (skip static polygon point nodes
        # serialized by TwinCAT XAE inside m_StaticPositionPolygon when
        # BasicTypeNodeAcceptsExpression=false, e.g. VisuFbElemLine)
        for n in root.iter("n"):
            if n.get("n") != "BasicTypeNodeValue":
                continue
            p = parent.get(n)
            if p is not None and (field(p, "BasicTypeNodeAcceptsExpression") or "").strip().lower() == "false":
                anc = p
                in_static_poly = False
                while anc is not None:
                    if unq(field(anc, "TypeNodeName")) == "m_StaticPositionPolygon":
                        in_static_poly = True
                        break
                    anc = parent.get(anc)
                if in_static_poly:
                    continue
            tn = unq(field(p, "TypeNodeName")) if p is not None else "?"
            errors.append("%s: null <n n=\"BasicTypeNodeValue\" /> on parameter '%s'" % (rel, tn))

        # 5. Frame target visualization references must exist
        bad_refs = set()
        for v in root.iter("v"):
            if v.get("n") == "VisNodeRefs33":
                ref_name = unq(v.text or "")
                if ref_name and ref_name not in visu_names:
                    bad_refs.add(ref_name)
        for a in root.iter("a"):
            if a.get("n") == "ContainedVisualizations33":
                for v in a.findall("v"):
                    ref_name = unq(v.text or "")
                    if ref_name and ref_name not in visu_names:
                        bad_refs.add(ref_name)
        for ref_name in sorted(bad_refs):
            errors.append("%s: references non-existent visualization '%s'" % (rel, ref_name))

        # 6. Broken InputBoxInputAction (UseTextOutputVariable=true with empty TextVariable)
        for _idx, o in iter_elements(root):
            eid = elem_id(o)
            mem = members(o)
            txt_var = unq(mem.get(ID_TEXT_VARIABLE)) or ""
            for d in o.findall("d"):
                if d.get("n") != "VisualElementInputActions":
                    continue
                for sub in d.iter("o"):
                    use_txt = field(sub, "UseTextOutputVariable")
                    box_var = unq(field(sub, "InputBoxVariable")) or ""
                    if use_txt == "true" and not box_var and not txt_var:
                        errors.append(
                            "%s: element %s has InputBoxInputAction with "
                            "UseTextOutputVariable=true but empty TextVariable"
                            % (rel, eid)
                        )

        # 7. Dead PLC symbol paths against live .Tc* sources + PLC.tmc
        if src_idx is not None or tmc_idx is not None:
            reported_syms = set()
            for v in root.iter("v"):
                vn = v.get("n")
                if vn not in ("BasicTypeNodeValue", "Value", "STSnippet") or not v.text:
                    continue
                if vn == "Value":
                    p = parent.get(v)
                    if p is not None and field(p, "Id") == ID_TEXT:
                        continue  # skip display caption text
                val = unq(v.text) or ""
                if vn == "STSnippet":
                    val = _strip_st_comments_and_strings(val)
                for expr in DOTTED_PATH_RE.findall(val):
                    ok, msg = _check_symbol_path(tmc_idx, src_idx, expr)
                    if not ok and expr not in reported_syms:
                        reported_syms.add(expr)
                        errors.append("%s: dead PLC symbol '%s' (%s)" % (rel, expr, msg))

        # 8. XmlArchive TypeList completeness (every t/cet/ckt/cvt/et in <Data>
        #    must be declared in the sibling <TypeList> or XAE fails to deserialize)
        for arch in root.iter("XmlArchive"):
            data_el = arch.find("Data")
            tlist_el = arch.find("TypeList")
            if data_el is None or tlist_el is None:
                continue
            declared = {t.get("n") for t in tlist_el.findall("Type") if t.get("n")}
            used = set()
            for el in data_el.iter():
                for attr in ("t", "cet", "ckt", "cvt", "et"):
                    av = el.get(attr)
                    if av:
                        used.add(av)
            missing_types = sorted(used - declared)
            if missing_types:
                errors.append(
                    "%s: XmlArchive <TypeList> missing referenced type(s): %s"
                    % (rel, ", ".join(missing_types))
                )

        # 9. Intra-file duplicate VisualElementIdentifier / VisualElementId and
        #    GlobalTextList TextID validation
        seen_idents = {}
        seen_vids = {}
        bad_text_ids = set()
        for _idx, o in iter_elements(root):
            ident = elem_id(o)
            seen_idents[ident] = seen_idents.get(ident, 0) + 1
            veid = field(o, "VisualElementId")
            if veid is not None:
                seen_vids[veid] = seen_vids.get(veid, 0) + 1
            if gtlo_ids:
                tid = unq(members(o).get(ID_TEXT_ID))
                if tid and tid not in gtlo_ids:
                    bad_text_ids.add(tid)
        for ident, cnt in sorted(seen_idents.items()):
            if cnt > 1:
                errors.append("%s: duplicate VisualElementIdentifier '%s' (%dx)" % (rel, ident, cnt))
        for veid, cnt in sorted(seen_vids.items()):
            if cnt > 1:
                errors.append("%s: duplicate VisualElementId %s (%dx)" % (rel, veid, cnt))
        for tid in sorted(bad_text_ids):
            errors.append("%s: TextId '%s' not found in GlobalTextList (.TcGTLO)" % (rel, tid))

        # 10. VisuFbFrame iCount consistency (stale BasicTypeNode iCount causes
        #     NULL dereference 0xc0000005 in VisuFbFrameBase.Initialize on VISU_TASK)
        # 11. m_bStaticElement (2597686782L) must be false whenever dynamic member
        #     bindings are present; VisuFbLabel does not support TextVariable (2477733581L)
        # 12. Collect cross-file LMGuids and generated global/dialog GUIDs
        # 13. VisuFbFrame child VAR_IN_OUT interface parity
        # 14. DataVariableInformation/DataArrayType parity vs live ST declarations
        # 15. Advisory warning when VisuId XOR FbGuid != PLC_Project_GUID
        for a in root.iter("a"):
            if a.get("n") == "LMGuids":
                for v in a.findall("v"):
                    gv = (v.text or "").strip().lower()
                    if gv and gv != ZERO_GUID and GUID_RE.fullmatch(gv):
                        lm_guids.setdefault(gv, []).append(rel)
        for v in root.iter("v"):
            vn = v.get("n")
            if vn in GEN_GLOBAL_GUID_TAGS:
                gv = (v.text or "").strip().lower()
                if gv and gv != ZERO_GUID and GUID_RE.fullmatch(gv):
                    gen_global_guids.setdefault((vn, gv), []).append(rel)

        if plc_proj_guid is not None and gen_fb_guid and GUID_RE.fullmatch(vid) and GUID_RE.fullmatch(gen_fb_guid):
            expected_fb = uuid.UUID(int=uuid.UUID(vid.strip("{}")).int ^ plc_proj_guid.int)
            if uuid.UUID(gen_fb_guid.strip("{}")) != expected_fb:
                warnings.append(
                    "%s: GeneratedVisuFbDescription/FbGuid %s != VisuId XOR PLC_Project_GUID ({%s}) "
                    "(XAE Designer click may throw InvalidObjectGuidException)"
                    % (rel, gen_fb_guid, expected_fb)
                )

        dyn_member_ids = {
            "84334746L", "2477733581L", "2880254039L", "2496894244L",
            "1999528970L", "743958181L", "1311860368L", "72808681L", "397264524L",
        }
        for _idx, o in iter_elements(root):
            ident = elem_id(o)
            etyp = unq(field(o, "VisualElementTypeName")) or ""
            mems = members(o)
            if etyp == "VisuFbFrame":
                fi = o.find("./o[@n='VisualElementFrameInformation']")
                c33 = len(fi.findall("./a[@n='ContainedVisualizations33']/v")) if fi is not None else -1
                ml = o.find("./o[@n='VisualElemMemberList']/l[@n='VisualElemMemberList']")
                if ml is not None:
                    for m in ml:
                        if len(m) >= 2 and m[0].text == "363316305L":
                            dan = m[1].find(".//o[@t='DynamicArrayNode']")
                            children_nodes = dan.findall("./l[@n='TypeNodeChildren']/o") if dan is not None else []
                            n_ch = len(children_nodes) if dan is not None else -1
                            if c33 >= 0 and n_ch >= 0 and c33 != n_ch:
                                errors.append(
                                    "%s: Frame %s ContainedVisualizations33 (%d) != DynamicArrayNode children (%d)"
                                    % (rel, ident, c33, n_ch)
                                )
                            for btn in m[1].iter("o"):
                                if btn.findtext("./v[@n='TypeNodeName']") == '"iCount"':
                                    bv = btn.findtext("./v[@n='BasicTypeNodeValue']")
                                    if bv is not None and bv.isdigit() and n_ch >= 0 and int(bv) != n_ch:
                                        errors.append(
                                            "%s: Frame %s stale iCount=%s (expected %d; causes VISU_TASK 0xc0000005)"
                                            % (rel, ident, bv, n_ch)
                                        )
                            # 13. Child VAR_IN_OUT interface parity
                            for ch in children_nodes:
                                ref_name = unq(field(ch, "VisNodeRefs33"))
                                if not ref_name or ref_name not in visu_vio:
                                    continue
                                f_params = [
                                    unq(field(pn, "TypeNodeName"))
                                    for pn in ch.findall("./l[@n='TypeNodeChildren']/o")
                                    if unq(field(pn, "TypeNodeName"))
                                ]
                                t_params = visu_vio[ref_name]
                                if len(f_params) == 0 and len(t_params) > 0:
                                    errors.append(
                                        "%s: Frame %s passes 0 VAR_IN_OUT params to '%s', "
                                        "which declares VAR_IN_OUT (%s)"
                                        % (rel, ident, ref_name, ", ".join(t_params))
                                    )
                                elif len(f_params) > 0 and len(t_params) == 0:
                                    errors.append(
                                        "%s: Frame %s passes VAR_IN_OUT (%s) to '%s', "
                                        "which declares empty VAR_IN_OUT"
                                        % (rel, ident, ", ".join(f_params), ref_name)
                                    )
                                elif {p.lower() for p in f_params} != {p.lower() for p in t_params}:
                                    warnings.append(
                                        "%s: Frame %s VAR_IN_OUT drift on '%s' "
                                        "(frame=[%s], target=[%s])"
                                        % (rel, ident, ref_name, ", ".join(f_params), ", ".join(t_params))
                                    )
            # 14. DataVariableInformation/DataArrayType parity for ComboBoxArray / Table
            if etyp in ("VisuFbComboBoxArray", "VisuFbElemTable") and src_idx is not None:
                arr_var = unq(mems.get("72808681L"))
                arr_type = None
                for sub in own_subtree(o):
                    if sub.tag == "o" and sub.get("t") == "DataVariableInformation":
                        arr_type = unq(field(sub, "DataArrayType"))
                        break
                if arr_var and arr_type:
                    st_raw = _resolve_source_raw_type(src_idx, arr_var)
                    if st_raw and not _array_types_compatible(arr_type, st_raw):
                        errors.append(
                            "%s: %s (%s) DataArrayType '%s' does not match PLC symbol '%s' type '%s'"
                            % (rel, ident, etyp, arr_type, arr_var, st_raw)
                        )
            is_static = (mems.get("2597686782L") or "").strip().lower() == "true"
            has_dyn = [
                k for k in dyn_member_ids
                if k in mems and (unq(mems[k]) or "") not in ("", "<toggle/tap variable>")
            ]
            if is_static and has_dyn:
                errors.append(
                    "%s: %s (%s) has m_bStaticElement=true with dynamic member(s) %s"
                    % (rel, ident, etyp, ", ".join(sorted(has_dyn)))
                )
            if etyp == "VisuFbLabel" and "2477733581L" in has_dyn:
                errors.append(
                    "%s: %s (VisuFbLabel) uses TextVariable 2477733581L (use VisuFbElemTextfield instead)"
                    % (rel, ident)
                )

    # Duplicate FbGuid across files
    for g, locs in sorted(fb_guids.items()):
        if len({f for f, _s in locs}) > 1:
            desc = ", ".join("%s(%s)" % (f, s) for f, s in locs)
            errors.append("duplicate FbGuid %s across files: %s" % (g, desc))

    # 12. Duplicate LMGuids and generated global/dialog GUIDs across files
    for g, locs in sorted(lm_guids.items()):
        uniq_files = sorted(set(locs))
        if len(uniq_files) > 1:
            errors.append(
                "duplicate LMGuids %s across files: %s "
                "(causes Unknown type '__Visu_ComplexInitialization_...')"
                % (g, ", ".join(uniq_files))
            )
    for (tag_n, g), locs in sorted(gen_global_guids.items()):
        uniq_files = sorted(set(locs))
        if len(uniq_files) > 1:
            errors.append(
                "duplicate %s GUID %s across files: %s"
                % (tag_n, g, ", ".join(uniq_files))
            )

    # Duplicate VisualElementIdentification (warning only)
    dup_elem = {g: locs for g, locs in elem_guids.items() if len(locs) > 1}
    if dup_elem:
        warnings.append(
            "%d duplicate VisualElementIdentification GUIDs across .TcVIS files "
            "(run 'tc_visu.py list' for details or 'tc_visu.py fix-guids --include-elements')"
            % len(dup_elem)
        )

    # Check Visualization Manager .TcVMO StartVisu / StartVisu33
    vmo_list = _vmo_files(cfg)
    for rel in vmo_list:
        path = os.path.join(REPO, rel)
        raw = open(path, "rb").read()
        if not raw.rstrip().endswith(b"</TcPlcObject>"):
            errors.append("%s: truncated XML (does not end with </TcPlcObject>)" % rel)
            continue
        try:
            root = ET.fromstring(raw.decode("utf-8-sig", errors="replace"))
        except ET.ParseError as exc:
            errors.append("%s: XML parse error: %s" % (rel, exc))
            continue
        for v in root.iter("v"):
            vn = v.get("n")
            if vn in ("StartVisu", "StartVisu33") and v.text:
                sv = unq(v.text) or ""
                if sv and sv not in visu_names:
                    errors.append(
                        "%s: %s references non-existent visualization '%s'"
                        % (rel, vn, sv)
                    )

    return {
        "errors": errors,
        "warnings": warnings,
        "filesChecked": len(files) + len(vmo_list),
    }


def cmd_check(cfg, as_json, tmc_override):
    res = check_all(cfg, tmc_override=tmc_override)
    if as_json:
        print(json.dumps(res, indent=2))
        return 1 if res["errors"] else 0
    print("tc_visu check: scanned %d visualization files" % res["filesChecked"])
    for w in res["warnings"]:
        print("WARNING: " + w)
    if res["errors"]:
        print("FAIL (%d):" % len(res["errors"]))
        for e in res["errors"]:
            print("  - " + e)
        return 1
    print("PASS: all .TcVIS / .TcVMO integrity checks passed")
    return 0


def _patch_fb_methods(text, changes):
    """For Dialog visualizations (<v n="VisuUsageType">1</v>), ensure
    GeneratedVisuFbDescription/FbMethods contains all
    REQUIRED_DIALOG_FB_METHODS_4024_65 entries in alphabetical order with fresh GUIDs.
    Regular visualizations (VisuUsageType=0) are left untouched because XAE omits
    dialog methods on them."""
    if not re.search(r'<v n="VisuUsageType">\s*1\s*</v>', text):
        return text
    pat = re.compile(
        r'(<o n="GeneratedVisuFbDescription"[^>]*>\s*'
        r'<d n="FbMethods"[^>]*>)(.*?)(</d>)',
        re.S,
    )
    m = pat.search(text)
    if not m:
        return text
    prefix, body, suffix = m.group(1), m.group(2), m.group(3)
    pairs = re.findall(r'<v>([^<]+)</v>\s*<v>([^<]+)</v>', body)
    existing = {k: v for k, v in pairs}
    missing = [mn for mn in REQUIRED_DIALOG_FB_METHODS_4024_65 if mn not in existing]
    if not missing:
        return text
    indent_m = re.search(r'^([ \t]*)<v>', body, re.M)
    indent = indent_m.group(1) if indent_m else "                "
    close_indent = indent[:-2] if len(indent) >= 2 else ""
    for mn in missing:
        existing[mn] = str(uuid.uuid4())
        changes.append("added FbMethod '%s' (%s)" % (mn, existing[mn]))
    lines = [""]
    for mn in sorted(existing.keys(), key=lambda s: s.lower()):
        lines.append("%s<v>%s</v>" % (indent, mn))
        lines.append("%s<v>%s</v>" % (indent, existing[mn]))
    new_body = "\n".join(lines) + "\n" + close_indent
    return text[:m.start()] + prefix + new_body + suffix + text[m.end():]


def _read_plc_project_guid(cfg):
    """Read PLC <Project GUID="{...}"> from .tsproj (used by TwinCAT 3.1.4024.65
    for VisuId XOR PLC_Project_GUID == FbGuid / ObjectManager GUID)."""
    tsproj = repo_path("tsproj", cfg)
    if not tsproj or not os.path.isfile(tsproj):
        return None
    try:
        txt = open(tsproj, encoding="utf-8-sig", errors="replace").read()
        m = re.search(r'<Plc>[\s\S]*?<Project\s+GUID="(\{[^"]+\})"', txt)
        if m:
            return uuid.UUID(m.group(1).strip("{}"))
    except (OSError, ValueError):
        pass
    return None


def cmd_fix_guids(cfg, dry_run, include_elements, targets=None, sync_xor=False):
    """Upgrade/repair .TcVIS files for TwinCAT 3.1.4024.65:
      1. If GeneratedVisuFbDescription/FbGuid collides with root <Visu Id>
         (or with --sync-xor when FbGuid != VisuId XOR PLC_Project_GUID),
         derive FbGuid = VisuId XOR PLC_Project_GUID (exact TwinCAT XAE
         ObjectManager mapping; falls back to UUIDv4 if tsproj GUID unavailable)
         and update FbGuid + all VisualElementOwningObjectGuid entries.
      2. Sync any mismatched VisualElementOwningObjectGuid to FbGuid.
      3. For Dialog screens (VisuUsageType=1), add any missing TwinCAT 4024.65
         dialog GeneratedVisuFbDescription/FbMethods entries in alphabetical
         order with fresh UUIDv4 GUIDs.
      4. With --include-elements, also regenerate duplicate
         VisualElementIdentification GUIDs across files.
    Preserves UTF-8 BOM + CRLF and validates XML before writing."""
    plc_proj_guid = _read_plc_project_guid(cfg)
    all_files = visu_files(cfg)
    if targets:
        wanted = set()
        for t in targets:
            rp = resolve_visu(cfg, t)
            if not rp:
                print("tc_visu fix-guids: visualization not found: %s" % t)
                return 1
            wanted.add(os.path.relpath(rp, REPO))
    else:
        wanted = set(all_files)

    seen_elem_guids = set()
    changed_files = 0

    for rel in all_files:
        path = os.path.join(REPO, rel)
        raw = open(path, "rb").read()
        has_bom = raw[:3] == b"\xef\xbb\xbf"
        text = raw.decode("utf-8-sig", errors="replace")

        if rel not in wanted:
            # Still record element GUIDs from untouched files for deduplication
            if include_elements:
                for m in re.finditer(r'<v n="VisualElementIdentification">(\{[^"]+\})</v>', text):
                    seen_elem_guids.add(m.group(1).lower())
            continue

        m_root = re.search(r'<Visu\s+Name="([^"]+)"\s+Id="(\{[^"]+\})"', text)
        if not m_root:
            continue
        vid = m_root.group(2)
        if not GUID_RE.fullmatch(vid):
            print("SKIP %s: malformed root Id %s" % (rel, vid))
            continue

        m_fb = re.search(
            r'(<o n="GeneratedVisuFbDescription"[^>]*>.*?<v n="FbGuid">)(\{[^"]+\})(</v>)',
            text, flags=re.S,
        )
        cur_fb_guid = m_fb.group(2) if m_fb else None
        new_text = text
        changes = []

        # 1. Ensure GeneratedVisuFbDescription/FbGuid matches VisuId XOR PLC_Project_GUID
        target_fb_guid = cur_fb_guid
        xor_fb_guid = None
        if plc_proj_guid is not None:
            xor_fb_guid = "{%s}" % uuid.UUID(
                int=uuid.UUID(vid.strip("{}")).int ^ plc_proj_guid.int
            )
        if cur_fb_guid and (
            cur_fb_guid.lower() == vid.lower()
            or (sync_xor and xor_fb_guid and cur_fb_guid.lower() != xor_fb_guid.lower())
        ):
            target_fb_guid = xor_fb_guid if xor_fb_guid else ("{%s}" % uuid.uuid4())
            changes.append(
                "GeneratedVisuFbDescription.FbGuid %s -> %s (derived from root <Visu Id>)"
                % (cur_fb_guid, target_fb_guid)
            )
            new_text = (
                new_text[:m_fb.start()]
                + m_fb.group(1) + target_fb_guid + m_fb.group(3)
                + new_text[m_fb.end():]
            )

        # 2. Sync all VisualElementOwningObjectGuid entries to target_fb_guid
        if target_fb_guid:
            def _fix_owning(m):
                old = m.group(1)
                if old.lower() != target_fb_guid.lower():
                    changes.append("VisualElementOwningObjectGuid %s -> %s" % (old, target_fb_guid))
                    return '<v n="VisualElementOwningObjectGuid">%s</v>' % target_fb_guid
                return m.group(0)

            new_text = re.sub(
                r'<v n="VisualElementOwningObjectGuid">(\{[^"]+\})</v>',
                _fix_owning, new_text
            )

        # 3. For Dialog screens (VisuUsageType=1), add any missing dialog FbMethods
        new_text = _patch_fb_methods(new_text, changes)

        # 4. Optionally deduplicate VisualElementIdentification across files
        if include_elements:
            def _fix_elem_guid(m):
                old = m.group(1)
                low = old.lower()
                if low in seen_elem_guids:
                    fresh = "{%s}" % uuid.uuid4()
                    seen_elem_guids.add(fresh.lower())
                    changes.append("VisualElementIdentification %s -> %s" % (old, fresh))
                    return '<v n="VisualElementIdentification">%s</v>' % fresh
                seen_elem_guids.add(low)
                return m.group(0)

            new_text = re.sub(
                r'<v n="VisualElementIdentification">(\{[^"]+\})</v>',
                _fix_elem_guid, new_text
            )

        if not changes:
            continue

        changed_files += 1
        print("%s%s (%d changes):" % ("[DRY-RUN] " if dry_run else "", rel, len(changes)))
        for ch in changes:
            print("  - " + ch)
        if not dry_run:
            ET.fromstring(new_text)
            out_bytes = new_text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")
            if has_bom:
                out_bytes = b"\xef\xbb\xbf" + out_bytes
            with open(path, "wb") as f:
                f.write(out_bytes)

    if changed_files == 0:
        print("tc_visu fix-guids: nothing to fix.")
    else:
        print("tc_visu fix-guids: %s %d file(s)." % (
            "would update" if dry_run else "updated", changed_files))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("list", "inspect", "grep", "check"):
        sp = sub.add_parser(name)
        sp.add_argument("--json", action="store_true",
                        help="machine-readable JSON output")
        if name == "inspect":
            sp.add_argument("target", help=".TcVIS path or visu name")
        if name == "grep":
            sp.add_argument("pattern", help="regex searched in visu expressions")
        if name == "check":
            sp.add_argument("--tmc", default=None,
                            help="override .tmc path for symbol validation")
    sp_fix = sub.add_parser("fix-guids")
    sp_fix.add_argument("--dry-run", action="store_true",
                        help="preview changes without modifying files")
    sp_fix.add_argument("--include-elements", action="store_true",
                        help="also regenerate duplicate VisualElementIdentification GUIDs")
    sp_fix.add_argument("--sync-xor", action="store_true",
                        help="also derive FbGuid = VisuId XOR PLC_Project_GUID when mismatched")
    sp_fix.add_argument("targets", nargs="*",
                        help="optional .TcVIS paths or visu names to limit fixes to")
    args = ap.parse_args()

    cfg = load_config()
    if args.cmd == "list":
        return cmd_list(cfg, args.json)
    if args.cmd == "inspect":
        return cmd_inspect(cfg, args.target, args.json)
    if args.cmd == "grep":
        return cmd_grep(cfg, args.pattern, args.json)
    if args.cmd == "check":
        return cmd_check(cfg, args.json, args.tmc)
    if args.cmd == "fix-guids":
        return cmd_fix_guids(cfg, args.dry_run, args.include_elements, args.targets, args.sync_xor)
    return 1


if __name__ == "__main__":
    sys.exit(main())
