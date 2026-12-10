#!/usr/bin/env python3
"""Pre-build guard for TwinCAT 3.1.4024 PLC source files.

Catches, BEFORE the TwinCAT compiler/runtime ever sees the files, the
file-level problems that previously caused hours of debugging:

  1. missing UTF-8 BOM or CRLF line endings in .Tc* files
  2. truncated XML (missing closing </TcPlcObject>) -> cascade of
     "Unknown type: 'FB_...'" + NullReferenceException in the compiler
  3. malformed GUIDs in Id="{...}" attributes -> whole .TcIO silently
     rejected -> "No definition found for interface 'X'"
  4. new .TcPOU/.TcIO files not registered in PLC.plcproj
  5. removed GUID lines in the diff vs the base ref (never touch GUIDs)
  6. forbidden POINTER TO / ADR() / REF= in added lines
  7. TEST('...') blocks without TEST_FINISHED() in changed test POUs

Usage:
  python tools/tc_guard.py check [--base REF] [--fix]
  python tools/tc_guard.py clean

Exit code 0 = safe to build, 1 = problems found (or fixed with --fix).
"""

import argparse
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config, repo_path, git
import tc_visu

TC_EXTS = (".TcPOU", ".TcIO", ".TcDUT", ".TcGVL")
VISU_EXTS = (".TcVIS", ".TcVMO")

GUID_RE = re.compile(
    r"\{[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\}"
)
ID_ATTR_RE = re.compile(r'Id="(\{[^"]*\})"')
FORBIDDEN_RE = re.compile(r"POINTER TO|ADR\(|REF=")
ALLOWED_LIB_ADR_RE = re.compile(r"(?:pReadBuff|pWriteBuff|pInitEvent)\s*:=\s*ADR\(")
TEST_RE = re.compile(r"TEST\('")
TEST_FINISHED_RE = re.compile(r"TEST_FINISHED\(")


def iter_tc_files(plc_dir):
    for root, _dirs, files in os.walk(plc_dir):
        for name in files:
            if name.endswith(TC_EXTS):
                yield os.path.join(root, name)


def check_one_file(path, fix, enforce_bom_crlf):
    """Return list of problem strings for one .Tc* file."""
    problems = []
    rel = os.path.relpath(path, REPO)
    raw = open(path, "rb").read()
    has_bom = raw[:3] == b"\xef\xbb\xbf"
    body = raw[3:] if has_bom else raw
    has_crlf = b"\r\n" in body
    lone_lf = body.replace(b"\r\n", b"").find(b"\n") != -1
    # BOM/CRLF are enforced on files the agent touched (changed vs base);
    # untouched repo files are accepted as committed.
    if enforce_bom_crlf and not has_bom:
        problems.append("missing UTF-8 BOM")
    if enforce_bom_crlf and (not has_crlf or lone_lf):
        problems.append("line endings are not CRLF")
    if not raw.rstrip().endswith(b"</TcPlcObject>"):
        problems.append("truncated XML: file does not end with </TcPlcObject>")
    # GUID validation (all Id="{...}" attributes must be well-formed)
    text = raw.decode("utf-8-sig", errors="replace")
    for g in ID_ATTR_RE.findall(text):
        if not GUID_RE.fullmatch(g):
            problems.append("malformed GUID: %s" % g)
    # XML well-formedness
    try:
        ET.fromstring(text)
    except ET.ParseError as e:
        problems.append("XML parse error: %s" % e)
    if fix and enforce_bom_crlf and (not has_bom or not has_crlf or lone_lf):
        nb = body.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        open(path, "wb").write(b"\xef\xbb\xbf" + nb)
        problems.append("FIXED bom/crlf")
    return ["%s: %s" % (rel, p) for p in problems]


def plcproj_includes(plc_proj):
    text = open(plc_proj, encoding="utf-8-sig", errors="replace").read()
    return set(re.findall(r'Include="([^"]+\.(?:TcPOU|TcIO|TcDUT|TcGVL))"', text))


def _extract_named_guids(xml_text):
    """Map (tag, Name) -> Id GUID for root objects and members in a .Tc* file."""
    out = {}
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return out
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        gid = elem.attrib.get("Id")
        name = elem.attrib.get("Name")
        if gid and name and tag in ("POU", "DUT", "Itf", "GVL", "Method", "Property", "Action", "Get", "Set"):
            # Disambiguate Get/Set under Property by including parent? Keep tag+name for top-level
            if tag in ("Get", "Set"):
                continue
            out[(tag, name)] = gid
    return out


def check_diff(base, plc_dir, plc_proj):
    """Diff-level checks vs base ref. Returns (problems, warnings)."""
    problems = []
    warnings = []
    # Check GUID integrity ONLY on modified existing files (not deleted files):
    # - Changing an existing object/method/property's Id GUID -> FAIL.
    # - Removing a root object's Id GUID -> FAIL.
    # - Intentionally deleting obsolete files or removing obsolete methods/properties -> WARNING.
    mod_files = [
        l.strip() for l in git(
            "diff", "--name-only", "--diff-filter=M", base,
            "--", "*.TcPOU", "*.TcIO", "*.TcDUT", "*.TcGVL"
        ).splitlines() if l.strip()
    ]
    del_files = [
        l.strip() for l in git(
            "diff", "--name-only", "--diff-filter=D", base,
            "--", "*.TcPOU", "*.TcIO", "*.TcDUT", "*.TcGVL"
        ).splitlines() if l.strip()
    ]
    if del_files:
        warnings.append("deleted .Tc* files vs %s: %d" % (base, len(del_files)))
    for rel in mod_files:
        cur_path = os.path.join(REPO, rel)
        if not os.path.isfile(cur_path):
            continue
        try:
            old_xml = git("show", "%s:%s" % (base, rel.replace("\\", "/")))
        except subprocess.CalledProcessError:
            continue
        cur_xml = open(cur_path, encoding="utf-8-sig", errors="replace").read()
        old_ids = _extract_named_guids(old_xml)
        cur_ids = _extract_named_guids(cur_xml)
        for key, old_guid in old_ids.items():
            tag, name = key
            if key in cur_ids:
                if cur_ids[key].lower() != old_guid.lower():
                    problems.append(
                        "%s: altered existing GUID on <%s Name=\"%s\"> (%s -> %s)"
                        % (rel, tag, name, old_guid, cur_ids[key])
                    )
            elif tag in ("POU", "DUT", "Itf", "GVL"):
                problems.append(
                    "%s: removed root GUID on <%s Name=\"%s\"> (%s)"
                    % (rel, tag, name, old_guid)
                )
            else:
                warnings.append(
                    "%s: removed member <%s Name=\"%s\"> (%s)"
                    % (rel, tag, name, old_guid)
                )

    diff = git("diff", base, "--", "*.TcPOU", "*.TcIO", "*.TcDUT", "*.TcGVL")
    for line in diff.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            if FORBIDDEN_RE.search(line) and not ALLOWED_LIB_ADR_RE.search(line):
                problems.append("forbidden pointer/ADR/REF= in added line: %s"
                                % line.strip()[:100])
    # new files must be registered in PLC.plcproj
    status = git("diff", "--name-status", base, "--", "*.TcPOU", "*.TcIO",
                 "*.TcDUT", "*.TcGVL")
    includes = plcproj_includes(plc_proj)
    for row in status.splitlines():
        parts = row.split("\t")
        if len(parts) < 2 or parts[0].startswith("D"):
            continue
        f = parts[-1]
        if not f.endswith(TC_EXTS):
            continue
        rel_plc = os.path.relpath(os.path.join(REPO, f), plc_dir)
        entry = rel_plc.replace("/", "\\")
        if entry not in includes:
            problems.append("new file not registered in PLC.plcproj: %s" % f)
    # TEST() blocks need TEST_FINISHED()
    for f in [p[-1] for p in status.splitlines() if p.endswith(TC_EXTS)]:
        path = os.path.join(REPO, f)
        if not os.path.isfile(path):
            continue
        text = open(path, encoding="utf-8-sig", errors="replace").read()
        n_test = len(TEST_RE.findall(text))
        n_fin = len(TEST_FINISHED_RE.findall(text))
        if n_test and n_test != n_fin:
            problems.append("%s: TEST( blocks=%d but TEST_FINISHED()=%d"
                            % (f, n_test, n_fin))
    return problems, warnings


def check_visu_rules(cfg, base, plc_dir, plc_proj, fix=False):
    """Generic TwinCAT visualization checks:
    1. StartVisu (from Visualization Manager.TcVMO) and TargetVisualization must
       NOT have ExcludeFromBuild=true (keep TargetVisualization in build and use
       StartTargetvisu=false in Visualization Manager.TcVMO for dev-PC XAE HMI).
    2. When TargetVisualization is included in build, VISU_TASK.TcTTO must exist
       and be registered in PLC.plcproj.
    3. Changed .TcVIS / .TcVMO files must preserve UTF-8 BOM, CRLF, valid XML.
    4. Changed .TcVIS files must not have non-assignment statements in STSnippet.
    5. Full static .TcVIS / .TcVMO integrity checks via tc_visu.check_all(cfg)
       (distinct FbGuid, owning GUID match, 4024.65 FbMethods, null
       BasicTypeNodeValue, frame/StartVisu targets, Numpad bindings, PLC.tmc
       symbol paths).
    Returns (problems, warnings).
    """
    problems = []
    warnings = []
    if not plc_proj or not os.path.isfile(plc_proj):
        return problems, warnings

    # 1. Discover StartVisu and TargetVisu presence from Visualization Manager.TcVMO
    start_visu = None
    has_target_visu = False
    vmo_path = os.path.join(plc_dir, "Visualization Manager.TcVMO")
    if os.path.isfile(vmo_path):
        vmo_txt = open(vmo_path, encoding="utf-8-sig", errors="replace").read()
        m_tv = re.search(r"<TargetVisu\b.*?</TargetVisu>", vmo_txt, re.S)
        if m_tv:
            has_target_visu = True
            m_sv = re.search(r'<v n="StartVisu">"([^"]+)"</v>', m_tv.group(0))
            if m_sv:
                start_visu = m_sv.group(1)

    target_visu_excluded = False
    has_visu_task_compile = False
    registered_visus = set()
    try:
        root = ET.parse(plc_proj).getroot()
        for elem in root.iter():
            tag = elem.tag.split("}")[-1]
            inc = elem.attrib.get("Include", "")
            if tag == "Compile" and inc.lower().endswith("visu_task.tctto"):
                has_visu_task_compile = True
            if tag == "Compile" and inc.lower().endswith(".tcvis"):
                registered_visus.add(inc.replace("/", "\\").lower())
            excl = None
            for child in elem:
                if child.tag.split("}")[-1] == "ExcludeFromBuild":
                    excl = (child.text or "").strip().lower()
            if excl != "true":
                continue
            if tag == "SubObject" and "TargetVisualization" in inc:
                target_visu_excluded = True
                problems.append(
                    "PLC.plcproj: %s has ExcludeFromBuild=true "
                    "(keep TargetVisualization in build and set StartTargetvisu=false "
                    "in Visualization Manager.TcVMO for interactive PC HMI)" % inc
                )
            elif tag == "Compile" and start_visu and inc.endswith("\\%s.TcVIS" % start_visu):
                problems.append(
                    "PLC.plcproj: StartVisu '%s' (%s) has ExcludeFromBuild=true"
                    % (start_visu, inc)
                )
    except ET.ParseError:
        pass

    # Every .TcVIS on disk under plc_dir must be registered in PLC.plcproj
    for vrel in tc_visu.visu_files(cfg):
        vabs = os.path.join(REPO, vrel)
        rel_plc = os.path.relpath(vabs, plc_dir).replace("/", "\\")
        if rel_plc.lower() not in registered_visus:
            problems.append(
                "%s: .TcVIS file not registered in %s (run 'python tools/tc_register.py %s')"
                % (vrel, os.path.basename(plc_proj), vrel)
            )

    if has_target_visu and not target_visu_excluded:
        visu_task_file = os.path.join(plc_dir, "VISU_TASK.TcTTO")
        if not os.path.isfile(visu_task_file) or not has_visu_task_compile:
            problems.append(
                "VISU_TASK.TcTTO missing on disk or unregistered in PLC.plcproj "
                "(required when TargetVisualization is included in build)"
            )

    # 2. Check changed/untracked .TcVIS / .TcVMO files for BOM/CRLF/XML and STSnippet rules
    changed_visus = []
    try:
        visu_status = git("diff", "--name-only", base, "--", "*.TcVIS", "*.TcVMO")
        visu_untracked = git("ls-files", "--others", "--exclude-standard", "--", "*.TcVIS", "*.TcVMO")
        seen_v = set()
        for l in visu_status.splitlines() + visu_untracked.splitlines():
            ls = l.strip()
            if ls and ls not in seen_v:
                seen_v.add(ls)
                changed_visus.append(os.path.join(REPO, ls))
    except subprocess.CalledProcessError:
        changed_visus = []

    for vpath in changed_visus:
        if not os.path.isfile(vpath):
            continue
        problems += check_one_file(vpath, fix, True)
        if not vpath.endswith(".TcVIS"):
            continue
        rel = os.path.relpath(vpath, REPO)
        txt = open(vpath, encoding="utf-8-sig", errors="replace").read()
        for m in re.finditer(r'<v n="STSnippet">"(.*?)"</v>', txt, re.S):
            snippet = m.group(1)
            for stmt in snippet.split(";"):
                s = stmt.strip()
                if not s or s.startswith("//"):
                    continue
                if ":=" not in s:
                    problems.append(
                        "%s: non-assignment statement in STSnippet (unsupported outside TargetVisu): %s"
                        % (rel, s[:80])
                    )

    # 3. Warn if root <Visu ... Id="{...}"> GUIDs changed in diff (can happen legitimately
    #    when recreating a screen in XAE, e.g. V_GCode.TcVIS, so emit a warning rather than FAIL)
    try:
        vdiff = git("diff", base, "--", "*.TcVIS")
        removed_visu_ids = [
            l for l in vdiff.splitlines()
            if l.startswith("-") and "<Visu " in l and 'Id="{' in l
        ]
        if removed_visu_ids:
            warnings.append(
                "changed root <Visu Id> lines vs %s: %d (expected only when recreating a screen in XAE)"
                % (base, len(removed_visu_ids))
            )
    except subprocess.CalledProcessError:
        pass

    # 4. Full static .TcVIS / .TcVMO integrity checks via tc_visu
    visu_res = tc_visu.check_all(cfg)
    problems += visu_res["errors"]
    warnings += visu_res["warnings"]

    return problems, warnings


def cmd_check(base, fix):
    cfg = load_config()
    plc_dir = repo_path("plcDir", cfg)
    plc_proj = repo_path("plcproj", cfg)
    problems = []
    n = 0
    changed = set()
    try:
        status = git("diff", "--name-only", base, "--", "*.TcPOU", "*.TcIO",
                     "*.TcDUT", "*.TcGVL")
        changed = {os.path.normpath(os.path.join(REPO, l)) for l in status.splitlines()}
        untracked = git("ls-files", "--others", "--exclude-standard",
                        "--", "*.TcPOU", "*.TcIO", "*.TcDUT", "*.TcGVL")
        changed |= {os.path.normpath(os.path.join(REPO, l)) for l in untracked.splitlines()}
    except subprocess.CalledProcessError:
        pass
    for path in iter_tc_files(plc_dir):
        n += 1
        problems += check_one_file(path, fix, os.path.normpath(path) in changed)
    diff_problems, diff_warnings = check_diff(base, plc_dir, plc_proj)
    problems += diff_problems
    visu_problems, visu_warnings = check_visu_rules(cfg, base, plc_dir, plc_proj, fix=fix)
    problems += visu_problems
    print("tc_guard: scanned %d .Tc* files, base=%s" % (n, base))
    for w in diff_warnings + visu_warnings:
        print("WARNING: " + w)
    if problems:
        print("FAIL (%d):" % len(problems))
        for p in problems:
            print("  - " + p)
        return 1
    print("PASS: BOM/CRLF/XML/GUIDs OK, plcproj registration OK, "
          "visu integrity OK, no removed GUIDs, no POINTER/ADR/REF= in diff, TEST_FINISHED OK")
    return 0


def cmd_clean():
    removed = []
    for root, dirs, files in os.walk(REPO):
        if ".git" in root.split(os.sep):
            continue
        for name in files:
            if (name.startswith("tcunit-") and name.endswith(".log")
                    or name == "TcUnit_xUnit_results.xml"
                    or name.endswith(".bisectbak") or name.endswith(".bak")):
                os.remove(os.path.join(root, name))
                removed.append(os.path.relpath(os.path.join(root, name), REPO))
        if ".tmpdiff" in dirs:
            import shutil
            shutil.rmtree(os.path.join(root, ".tmpdiff"))
            removed.append(os.path.relpath(os.path.join(root, ".tmpdiff"), REPO))
    print("tc_guard clean: removed %d artifacts" % len(removed))
    for r in removed:
        print("  - " + r)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "clean"])
    ap.add_argument("--base", default=None,
                    help="git ref to diff against (default: baseRef from .tcdevloop.json)")
    ap.add_argument("--fix", action="store_true")
    args = ap.parse_args()
    if args.cmd == "check":
        cfg = load_config()
        base = args.base or cfg.get("baseRef", "origin/main")
        return cmd_check(base, args.fix)
    return cmd_clean()


if __name__ == "__main__":
    sys.exit(main())
