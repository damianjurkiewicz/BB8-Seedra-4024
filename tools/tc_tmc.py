#!/usr/bin/env python3
"""Read-only inspector for the TwinCAT PLC.tmc module class file.

Generic and config-driven: the .tmc path comes from .tcdevloop.json (tmc)
or --tmc; no project-specific names are hardcoded. Single-pass
xml.etree.ElementTree parse, so even multi-megabyte .tmc files are queried
in well under a second.

Usage:
  python tools/tc_tmc.py symbols <pattern> [--tmc PATH] [--json]
      Search ADS-accessible symbols (Symbol names) by substring/regex and
      print full path + PLC base type + bit size. Symbols flagged with the
      'property' attribute are marked (property members are not directly
      ADS-readable). Also matches structure/FB members (DataType SubItems),
      reported as <DataType>.<member> with the instance symbols that use
      the data type.
  python tools/tc_tmc.py types <pattern> [--tmc PATH] [--json]
      Search <DataType> definitions (STRUCT / ENUM / FB / event class) and
      print their fields as Name : Type (plus enum values / event ids).
  python tools/tc_tmc.py events [pattern] [--tmc PATH] [--json]
      List TC_EVENTS event classes (DataTypes containing EventId entries)
      with event id, name, severity, and display text.
"""

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config, repo_path


def matcher(pattern):
    """Regex matcher; falls back to literal substring on invalid regex."""
    try:
        return re.compile(pattern, re.I), False
    except re.error:
        return re.compile(re.escape(pattern), re.I), True


def text_of(elem, tag):
    ch = elem.find(tag)
    if ch is None:
        return None
    t = ch.text or ""
    ns = ch.get("Namespace")
    return ("%s.%s" % (ns, t)) if ns else t


def symbol_flags(sym):
    props = sym.find("Properties")
    if props is None:
        return []
    out = []
    for p in props.findall("Property"):
        n = p.find("Name")
        if n is not None and n.text:
            out.append(n.text)
    return out


def dtype_kind(dt):
    if dt.find(".//EventId") is not None:
        return "event-class"
    if dt.find(".//EnumInfo") is not None or dt.find("Enum") is not None:
        return "enum"
    if dt.find(".//Method") is not None:
        return "function-block"
    if dt.find("SubItem") is not None:
        return "struct"
    return "simple"


def load_tmc(path):
    return ET.parse(path).getroot()


def cmd_symbols(root, pattern, as_json):
    rx, _lit = matcher(pattern)
    rows = []
    # data types by name, for ExtendsType resolution
    dtypes = {}
    for dt in root.iter("DataType"):
        name = text_of(dt, "Name")
        if name:
            dtypes[name] = dt

    def is_or_extends(base, dtname):
        """True when base type is dtname or a DataType extending it."""
        seen = set()
        while base and base not in seen:
            if base == dtname:
                return True
            seen.add(base)
            dt = dtypes.get(base)
            base = text_of(dt, "ExtendsType") if dt is not None else None
        return False

    # instance symbols by base type, for member -> instance mapping
    by_base = {}
    for sym in root.iter("Symbol"):
        name = text_of(sym, "Name")
        if not name:
            continue
        base = text_of(sym, "BaseType")
        by_base.setdefault(base, []).append(name)
        if rx.search(name):
            flags = symbol_flags(sym)
            rows.append({
                "kind": "symbol",
                "path": name,
                "type": base,
                "bits": (sym.findtext("BitSize") or "?"),
                "ads": "property" not in flags,
                "flags": flags,
            })
    # structure / FB members matching the pattern
    for dt in root.iter("DataType"):
        dtname = text_of(dt, "Name")
        if not dtname:
            continue
        for si in dt.findall("SubItem"):
            mname = text_of(si, "Name")
            if mname and rx.search(mname):
                instances = sorted(
                    inst for base, names in by_base.items()
                    if is_or_extends(base, dtname) for inst in names)
                rows.append({
                    "kind": "member",
                    "path": "%s.%s" % (dtname, mname),
                    "type": text_of(si, "Type"),
                    "bits": (si.findtext("BitSize") or "?"),
                    "instances": instances,
                })
    if as_json:
        print(json.dumps(rows, indent=2))
        return 0
    for r in rows:
        if r["kind"] == "symbol":
            tag = "" if r["ads"] else "  (property member, not ADS-readable)"
            fl = ("  flags: " + ",".join(r["flags"])) if r["flags"] else ""
            print("%s : %s (%s bits)%s%s" % (
                r["path"], r["type"], r["bits"], tag, fl))
        else:
            print("%s : %s (%s bits)" % (r["path"], r["type"], r["bits"]))
            for inst in r["instances"]:
                print("    instance: %s" % inst)
    print("(%d hits)" % len(rows))
    return 0


def cmd_types(root, pattern, as_json):
    rx, _lit = matcher(pattern)
    rows = []
    for dt in root.iter("DataType"):
        name = text_of(dt, "Name")
        if not name or not rx.search(name):
            continue
        kind = dtype_kind(dt)
        entry = {
            "name": name,
            "kind": kind,
            "bits": dt.findtext("BitSize"),
            "baseType": text_of(dt, "BaseType"),
            "extends": text_of(dt, "ExtendsType"),
            "fields": [],
            "enumValues": [],
            "events": [],
        }
        for si in dt.findall("SubItem"):
            entry["fields"].append({
                "name": text_of(si, "Name"),
                "type": text_of(si, "Type"),
                "bits": si.findtext("BitSize"),
            })
        for ei in dt.findall(".//EnumInfo"):
            entry["enumValues"].append({
                "text": ei.findtext("Text"),
                "value": ei.findtext("Enum"),
            })
        for ev in dt.findall(".//EventId"):
            en = ev.find("Name")
            entry["events"].append({
                "id": en.get("Id") if en is not None else None,
                "name": en.text if en is not None else None,
                "severity": ev.findtext("Severity"),
                "display": (ev.findtext("DisplayName") or "").strip(),
            })
        rows.append(entry)
    if as_json:
        print(json.dumps(rows, indent=2))
        return 0
    for e in rows:
        print("%s  [%s, %s bits]" % (e["name"], e["kind"], e["bits"]))
        if e["baseType"]:
            print("  base: %s" % e["baseType"])
        if e["extends"]:
            print("  extends: %s" % e["extends"])
        for f in e["fields"]:
            print("  field: %s : %s (%s bits)" % (
                f["name"], f["type"], f["bits"]))
        for ev in e["enumValues"]:
            print("  enum: %s = %s" % (ev["text"], ev["value"]))
        for ev in e["events"]:
            print("  event: id=%s %s [%s] %s" % (
                ev["id"], ev["name"], ev["severity"], ev["display"]))
    print("(%d hits)" % len(rows))
    return 0


def cmd_events(root, pattern, as_json):
    rx = None
    if pattern:
        rx, _lit = matcher(pattern)
    rows = []
    for dt in root.iter("DataType"):
        events = dt.findall(".//EventId")
        if not events:
            continue
        name = text_of(dt, "Name")
        if rx and not rx.search(name or ""):
            continue
        entry = {"class": name, "events": []}
        for ev in events:
            en = ev.find("Name")
            entry["events"].append({
                "id": en.get("Id") if en is not None else None,
                "name": en.text if en is not None else None,
                "severity": ev.findtext("Severity"),
                "display": (ev.findtext("DisplayName") or "").strip(),
            })
        rows.append(entry)
    if as_json:
        print(json.dumps(rows, indent=2))
        return 0
    total = 0
    for e in rows:
        print("TC_EVENTS.%s  (%d events)" % (e["class"], len(e["events"])))
        for ev in e["events"]:
            print("  id=%-3s %-28s [%s] %s" % (
                ev["id"], ev["name"], ev["severity"], ev["display"]))
            total += 1
    print("(%d event classes, %d events)" % (len(rows), total))
    return 0


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("symbols", "types", "events"):
        sp = sub.add_parser(name)
        sp.add_argument("pattern", nargs="?", default="",
                        help="substring/regex filter (events: optional)")
        sp.add_argument("--tmc", default=None,
                        help="override .tmc path (default: .tcdevloop.json tmc)")
        sp.add_argument("--json", action="store_true",
                        help="machine-readable JSON output")
    args = ap.parse_args()

    cfg = load_config()
    tmc = args.tmc or repo_path("tmc", cfg)
    if not tmc or not os.path.isfile(tmc):
        print("tc_tmc: PLC.tmc not found (set 'tmc' in .tcdevloop.json "
              "or pass --tmc)")
        return 1
    root = load_tmc(tmc)

    if args.cmd == "symbols":
        if not args.pattern:
            print("tc_tmc: symbols requires a <pattern>")
            return 1
        return cmd_symbols(root, args.pattern, args.json)
    if args.cmd == "types":
        if not args.pattern:
            print("tc_tmc: types requires a <pattern>")
            return 1
        return cmd_types(root, args.pattern, args.json)
    return cmd_events(root, args.pattern, args.json)


if __name__ == "__main__":
    sys.exit(main())
