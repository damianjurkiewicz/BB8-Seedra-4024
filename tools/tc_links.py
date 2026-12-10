#!/usr/bin/env python3
"""Restore tsproj NC/IO link mappings that TwinCAT XAE strips on activation.

Generic, no hardcoded symbol names: the desired links are taken from the
last committed tsproj (git show HEAD:<tsproj>). A link is re-added only if
its PLC-side symbol still exists in the current PLC.tmc (so links to
deleted symbols are not resurrected).

Usage:
  python tools/tc_links.py           # re-add missing links (if any)
  python tools/tc_links.py --check   # report only; exit 1 if required links missing
"""

import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config, repo_path, git, git_bytes

LINK_RE = re.compile(r'<Link VarA="([^"]+)" VarB="([^"]+)"[^>]*/>')
OWNERB_RE = re.compile(
    r'<OwnerB Name="([^"]+)">\n((?:[^\n]*\n)*?)\t\t\t</OwnerB>')


def extract_ownerb_links(text):
    """Return {ownerB_name: [(varA, varB, full_link_xml_line), ...]}."""
    out = {}
    for m in OWNERB_RE.finditer(text):
        name, body = m.group(1), m.group(2)
        links = []
        for lm in LINK_RE.finditer(body):
            links.append((lm.group(1), lm.group(2), lm.group(0)))
        if links:
            out[name] = links
    return out


def plc_symbol_of(varA):
    """'PlcTask Inputs^MAIN.Seedra.X' -> 'MAIN.Seedra.X' (None if not PLC-side)."""
    if "^" not in varA:
        return None
    sym = varA.split("^", 1)[1]
    if sym.startswith("MAIN.") or sym.startswith("TESTS.") or sym.startswith("GVL_"):
        return sym
    return None


def symbol_in_tmc(tmc_path, symbol):
    try:
        with open(tmc_path, encoding="utf-8-sig", errors="replace") as f:
            return ('<Name>%s' % symbol) in f.read()
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    tsproj = repo_path("tsproj", cfg)
    tmc = repo_path("tmc", cfg)
    if not tsproj or not os.path.isfile(tsproj):
        print("tc_links: tsproj not found (set 'tsproj' in .tcdevloop.json)")
        return 1

    head_text = git_bytes("show", "HEAD:" + os.path.relpath(tsproj, REPO).replace(os.sep, "/")).decode("utf-8-sig")
    head_links = extract_ownerb_links(head_text.replace("\r\n", "\n"))

    raw = open(tsproj, "rb").read()
    has_bom = raw[:3] == b"\xef\xbb\xbf"
    text = raw.decode("utf-8-sig" if has_bom else "utf-8").replace("\r\n", "\n")

    present = set(LINK_RE.findall(text))
    missing = []   # (ownerB, varA, varB, link_xml) whose PLC symbol still exists
    missing_dead = 0  # links to deleted symbols - skipped silently
    for ownerB, links in head_links.items():
        for varA, varB, xml in links:
            if (varA, varB) in present:
                continue
            sym = plc_symbol_of(varA)
            if sym and tmc and symbol_in_tmc(tmc, sym):
                missing.append((ownerB, varA, varB, xml))
            elif sym:
                missing_dead += 1
            else:
                missing.append((ownerB, varA, varB, xml))  # IO-side links: restore as-is

    if args.check:
        total = sum(len(v) for v in head_links.values())
        print("tc_links --check: %d/%d committed links present, %d restorable missing, %d dead skipped"
              % (total - len(missing) - missing_dead, total, len(missing), missing_dead))
        for ownerB, varA, _varB, _x in missing:
            print("  - MISSING: [%s] %s" % (ownerB, varA))
        return 1 if missing else 0

    if not missing:
        print("tc_links: all committed links present, nothing to do")
        return 0

    for ownerB, varA, varB, xml in missing:
        pat = re.compile(r'(<OwnerB Name="' + re.escape(ownerB) +
                         r'">\n(?:[^\n]*\n)*?)\t\t\t</OwnerB>')
        m = pat.search(text)
        if not m:
            print("tc_links: WARN OwnerB not found in working tsproj, skipped: " + ownerB)
            continue
        text = text[:m.start()] + m.group(1) + "\t\t\t\t" + xml + "\n\t\t\t</OwnerB>" + text[m.end():]
        present.add((varA, varB))

    out = text.replace("\n", "\r\n")
    data = (b"\xef\xbb\xbf" if has_bom else b"") + out.encode("utf-8")
    ET.fromstring(data.decode("utf-8-sig" if has_bom else "utf-8"))  # validate
    open(tsproj, "wb").write(data)
    print("tc_links: restored %d links from HEAD into %s (BOM=%s, CRLF, XML valid)"
          % (len(missing), os.path.relpath(tsproj, REPO), has_bom))
    return 0


if __name__ == "__main__":
    sys.exit(main())
