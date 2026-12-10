#!/usr/bin/env python3
"""Register new .Tc* files in the PLC project (.plcproj) — idempotent.

TwinCAT XAE ignores .TcPOU/.TcIO/.TcDUT/.TcGVL/.TcVIS files that are not listed
under <Compile Include="..."><SubType>Code</SubType></Compile> in the
.plcproj (for .TcVIS, also <DependentUpon>Visualization Manager.TcVMO</DependentUpon>).
This tool adds them (path relative to the plcproj dir, backslash separated),
preserving BOM/CRLF and validating the XML afterwards.

Usage:
  python tools/tc_register.py POUs/Foo/FB_Bar.TcPOU [VISUs/V_Baz.TcVIS ...]
  python tools/tc_register.py --check POUs/Foo/FB_Bar.TcPOU   # report only

Exit 0 = all given files are registered (added or already present).
"""

import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config, repo_path

TC_EXTS = (".TcPOU", ".TcIO", ".TcDUT", ".TcGVL", ".TcVIS")


def _find_vmo_rel(plc_dir):
    """Find the .TcVMO file relative to plc_dir (for .TcVIS <DependentUpon>)."""
    if plc_dir and os.path.isdir(plc_dir):
        for root, _dirs, files in os.walk(plc_dir):
            for name in sorted(files):
                if name.lower().endswith(".tcvmo"):
                    return os.path.relpath(os.path.join(root, name), plc_dir).replace("/", "\\")
    return "Visualization Manager.TcVMO"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    plcproj = repo_path("plcproj", cfg)
    plc_dir = repo_path("plcDir", cfg)
    if not plcproj or not os.path.isfile(plcproj):
        print("tc_register: plcproj not found (set 'plcproj' in .tcdevloop.json)")
        return 1

    raw = open(plcproj, "rb").read()
    has_bom = raw[:3] == b"\xef\xbb\xbf"
    text = raw.decode("utf-8-sig" if has_bom else "utf-8").replace("\r\n", "\n")
    existing = {
        m.lower() for m in re.findall(
            r'<Compile Include="([^"]+\.(?:TcPOU|TcIO|TcDUT|TcGVL|TcVIS))"', text, re.I
        )
    }

    to_add = []
    for f in args.files:
        if not f.lower().endswith(tuple(e.lower() for e in TC_EXTS)):
            print("tc_register: skipped (not a .Tc* file): " + f)
            continue
        apath = f if os.path.isabs(f) else os.path.join(REPO, f)
        if not os.path.isfile(apath):
            print("tc_register: FAIL file not found: " + f)
            return 1
        rel = os.path.relpath(apath, plc_dir).replace("/", "\\")
        if rel.lower() in existing:
            print("tc_register: already registered: " + rel)
        else:
            to_add.append(rel)

    if args.check:
        for rel in to_add:
            print("tc_register: MISSING: " + rel)
        return 1 if to_add else 0

    if not to_add:
        print("tc_register: nothing to add")
        return 0

    # insert into the FIRST <ItemGroup> that holds <Compile> entries
    # (XAE schema rejects <Compile> directly beneath <Project>)
    vmo_rel = _find_vmo_rel(plc_dir)
    entry_lines = []
    for rel in to_add:
        if rel.lower().endswith(".tcvis"):
            entry_lines.append(
                '\t<Compile Include="%s">\n'
                '\t\t<SubType>Code</SubType>\n'
                '\t\t<DependentUpon>%s</DependentUpon>\n'
                '\t</Compile>\n' % (rel, vmo_rel)
            )
        else:
            entry_lines.append(
                '\t<Compile Include="%s">\n\t\t<SubType>Code</SubType>\n\t</Compile>\n' % rel
            )
    entries = "".join(entry_lines)
    m = re.search(r'<ItemGroup>\s*(?=<Compile )', text)
    if not m:
        print("tc_register: FAIL no <ItemGroup> with <Compile> entries found in plcproj")
        return 1
    text = text[:m.end()] + entries + text[m.end():]

    # compute full content FIRST, validate, only then write (never truncate)
    out = text.replace("\n", "\r\n")
    data = (b"\xef\xbb\xbf" if has_bom else b"") + out.encode("utf-8")
    ET.fromstring(data.decode("utf-8-sig" if has_bom else "utf-8"))
    open(plcproj, "wb").write(data)
    for rel in to_add:
        print("tc_register: added: " + rel)
    print("tc_register: OK (%d added, BOM=%s, CRLF, XML valid)"
          % (len(to_add), has_bom))
    return 0


if __name__ == "__main__":
    sys.exit(main())
