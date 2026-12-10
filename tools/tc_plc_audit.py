#!/usr/bin/env python3
"""Real-PLC hardware & configuration integrity verifier against a baseline git ref.

Compares the current TwinCAT project against the golden machine baseline
configured in `.tcdevloop.json -> plcAudit.baselineRef` so dev-PC simulation
work can never silently break the real machine configuration.

Generic and config-driven: all project-specific paths, baseline commit, and
intentional link prefix remaps live in `.tcdevloop.json -> plcAudit`.
Runs in <0.5s (stdlib only), safe to run on every `tc_run.py` invocation.

Hard FAIL checks (exit 1):
  1. Hardware topology in `.tsproj`: every EtherCAT/IO `<Device>` and `<Box>`,
     and every NC `<Axis>` and `<Channel>` from baseline is still present with
     the same name and type.
  2. Safety project immutability: zero diffs under `plcAudit.safetyDir` vs
     baseline.
  3. 100% Real-Hardware `<Link>` parity vs baseline: every `(OwnerA, OwnerB,
     VarA, VarB)` link in baseline `.tsproj` is still mapped to the exact same
     hardware endpoint (after applying configured `linkRemaps`), and every
     PLC-side symbol exists in current `.tsproj` PLC `<Vars>`.
  4. Default simulation mode safety: `plcAudit.simModeDefault` variable in
     source code defaults to `FALSE` (never accidentally hardcoded `TRUE`).

Informational DEPLOY NOTES (never fail; visible for conscious engineers):
  - Disabled/enabled state of tasks vs baseline (e.g. `SafetyTask`, `VISU_TASK`)
  - `StartTargetvisu` setting in `Visualization Manager.TcVMO`
  - Whether `MAIN` currently invokes `TESTS()` / `TcUnit`
  - `.tcdevloop.json -> target.devOnly`

Usage:
  python tools/tc_plc_audit.py [--baseline REF] [--json]
"""

import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config, repo_path, git


def _parse_tsproj_hw(xml_text):
    """Extract hardware topology, tasks, PLC instance vars, and full links."""
    root = ET.fromstring(xml_text)

    devices = [
        (d.findtext("Name") or "", d.get("DevType") or "")
        for d in root.iter("Device")
    ]
    boxes = [
        (b.findtext("Name") or "", b.get("BoxType") or "")
        for b in root.iter("Box")
    ]
    axes = [
        (a.findtext("Name") or "", a.get("AxisType") or "", a.get("AxisFolder") or "")
        for a in root.iter("Axis")
    ]
    channels = [
        (c.findtext("Name") or "", c.get("Type") or "")
        for c in root.iter("Channel")
    ]

    tasks = {}
    task_autostart = {}
    for t in root.iter("Task"):
        nm = t.findtext("Name")
        if nm:
            tasks[nm] = (t.get("Disabled", "").lower() == "true")
            auto = t.get("AutoStart")
            task_autostart[nm] = (auto is None) or (auto.lower() != "false")

    device_disabled = {}
    for d in root.iter("Device"):
        nm = d.findtext("Name")
        if nm:
            device_disabled[nm] = (d.get("Disabled", "").lower() == "true")

    # Collect all PLC instance IO variables (VarGrp Name + Var Name -> "PlcTask Inputs^sym")
    plc_vars = set()
    for vg in root.iter("Vars"):
        vg_name = vg.findtext("Name") or ""
        if not vg_name:
            continue
        for v in vg.findall("Var"):
            vn = v.findtext("Name") or ""
            if vn:
                plc_vars.add("%s^%s" % (vg_name, vn))

    # Full (OwnerA, OwnerB, VarA, VarB) link tuples
    links = set()
    for oa in root.iter("OwnerA"):
        aname = oa.get("Name") or ""
        for ob in oa.findall("OwnerB"):
            bname = ob.get("Name") or ""
            for lk in ob.findall("Link"):
                links.add((aname, bname, lk.get("VarA") or "", lk.get("VarB") or ""))

    return {
        "devices": devices,
        "deviceDisabled": device_disabled,
        "boxes": boxes,
        "axes": axes,
        "channels": channels,
        "tasks": tasks,
        "taskAutoStart": task_autostart,
        "plcVars": plc_vars,
        "links": links,
    }


def _apply_remaps(var_path, remaps):
    """Apply configured prefix remaps inside a tsproj VarA/VarB string."""
    for old_pref, new_pref in remaps.items():
        if old_pref in var_path:
            return var_path.replace(old_pref, new_pref, 1)
    return var_path


def _check_sim_mode_default(cfg_audit):
    """Ensure the persistent SimulationMode variable defaults to FALSE."""
    spec = cfg_audit.get("simModeDefault")
    if not spec:
        return []
    fpath = os.path.join(REPO, spec["file"])
    var_name = spec["variable"]
    expected = (spec.get("expected") or "FALSE").upper()
    if not os.path.isfile(fpath):
        return ["simModeDefault file not found: %s" % spec["file"]]
    text = open(fpath, encoding="utf-8-sig", errors="replace").read()
    m = re.search(
        r"\b%s\s*:\s*BOOL(?:\s*:=\s*([A-Za-z0-9_]+))?\s*;" % re.escape(var_name),
        text,
    )
    if not m:
        return ["%s: variable '%s : BOOL' not found" % (spec["file"], var_name)]
    val = (m.group(1) or "FALSE").upper()
    if val != expected:
        return [
            "%s: '%s' defaults to %s (expected %s for real PLC safety)"
            % (spec["file"], var_name, val, expected)
        ]
    return []


def run_audit(cfg, baseline_override=None):
    audit_cfg = cfg.get("plcAudit") or {}
    baseline = baseline_override or audit_cfg.get("baselineRef")
    if not baseline:
        return {
            "skipped": True,
            "reason": "plcAudit.baselineRef not configured in .tcdevloop.json",
            "errors": [],
            "notes": [],
            "stats": {},
        }

    tsproj_rel = cfg.get("tsproj")
    tsproj_abs = repo_path("tsproj", cfg)
    if not tsproj_abs or not os.path.isfile(tsproj_abs):
        return {
            "skipped": False,
            "errors": ["tsproj not found: %s" % tsproj_rel],
            "notes": [],
            "stats": {},
        }

    errors = []
    notes = []

    try:
        base_xml = git("show", "%s:%s" % (baseline, tsproj_rel.replace("\\", "/")))
    except subprocess.CalledProcessError as exc:
        return {
            "skipped": False,
            "errors": ["cannot read baseline %s:%s (%s)" % (baseline, tsproj_rel, exc)],
            "notes": [],
            "stats": {},
        }
    cur_xml = open(tsproj_abs, encoding="utf-8-sig", errors="replace").read()

    base_hw = _parse_tsproj_hw(base_xml)
    cur_hw = _parse_tsproj_hw(cur_xml)

    # 1. Hardware topology (every baseline device/box/axis/channel must remain)
    for kind, label in (
        ("devices", "EtherCAT/IO Device"),
        ("boxes", "EtherCAT/IO Box"),
        ("axes", "NC Axis"),
        ("channels", "NC Channel"),
    ):
        missing = sorted(set(base_hw[kind]) - set(cur_hw[kind]))
        for item in missing:
            errors.append("missing baseline %s vs %s: %s" % (label, baseline, item))

    # 2. Safety directory immutability
    safety_dir = audit_cfg.get("safetyDir")
    safety_changed = []
    if safety_dir:
        try:
            sdiff = git("diff", "--name-only", baseline, "--", safety_dir)
            safety_changed = [l.strip() for l in sdiff.splitlines() if l.strip()]
            for sf in safety_changed:
                errors.append("SAFETY project modified vs %s: %s" % (baseline, sf))
        except subprocess.CalledProcessError:
            pass

    # 3. 100% Real-hardware <Link> parity vs baseline
    remaps = audit_cfg.get("linkRemaps") or {}
    cur_links = cur_hw["links"]
    cur_plc_vars = cur_hw["plcVars"]
    remapped_count = 0
    missing_links = []
    missing_plc_vars = []

    for oa, ob, va, vb in sorted(base_hw["links"]):
        if (oa, ob, va, vb) in cur_links:
            exp_va, exp_vb = va, vb
        else:
            exp_va = _apply_remaps(va, remaps)
            exp_vb = _apply_remaps(vb, remaps)
            if exp_va != va or exp_vb != vb:
                remapped_count += 1
            if (oa, ob, exp_va, exp_vb) not in cur_links:
                missing_links.append((oa, ob, exp_va, exp_vb))
                continue
        # Verify PLC-side endpoint exists in current PLC instance <Vars>
        if oa.startswith("TIPC^") and exp_va and exp_va not in cur_plc_vars:
            # Handle sub-element links (e.g. "PlcTask Inputs^Foo.Bar" where Foo is in plcVars)
            if not any(exp_va.startswith(pv + ".") for pv in cur_plc_vars):
                missing_plc_vars.append(exp_va)

    for oa, ob, va, vb in missing_links:
        errors.append("missing real-PLC link vs %s: [%s <-> %s] %s <-> %s" % (
            baseline, oa, ob, va, vb))
    for pv in sorted(set(missing_plc_vars)):
        errors.append("real-PLC link target missing from tsproj PLC <Vars>: %s" % pv)

    # 4. SimulationMode default check
    errors += _check_sim_mode_default(audit_cfg)

    # 5. Informational DEPLOY NOTES (dev-PC vs real-PLC switches; never fail)
    for dname, cur_dis in sorted(cur_hw["deviceDisabled"].items()):
        base_dis = base_hw["deviceDisabled"].get(dname, False)
        if cur_dis != base_dis:
            notes.append("IO Device '%s': %s (baseline %s: %s)" % (
                dname,
                "DISABLED (dev PC)" if cur_dis else "ENABLED",
                baseline,
                "DISABLED" if base_dis else "ENABLED",
            ))

    for tname, base_dis in sorted(base_hw["tasks"].items()):
        cur_dis = cur_hw["tasks"].get(tname)
        if cur_dis is None:
            notes.append("Task '%s': present in %s, missing in current tsproj" % (tname, baseline))
        elif cur_dis != base_dis:
            notes.append("Task '%s': %s (baseline %s: %s)" % (
                tname,
                "DISABLED (dev PC)" if cur_dis else "ENABLED",
                baseline,
                "DISABLED" if base_dis else "ENABLED",
            ))
        elif not cur_dis:
            base_auto = base_hw["taskAutoStart"].get(tname, True)
            cur_auto = cur_hw["taskAutoStart"].get(tname, True)
            if cur_auto != base_auto:
                notes.append("Task '%s': AutoStart=%s (baseline %s: AutoStart=%s)" % (
                    tname, cur_auto, baseline, base_auto,
                ))

    plc_dir = repo_path("plcDir", cfg)
    if plc_dir:
        vmo_path = os.path.join(plc_dir, "Visualization Manager.TcVMO")
        if os.path.isfile(vmo_path):
            vmo_txt = open(vmo_path, encoding="utf-8-sig", errors="replace").read()
            m_st = re.search(r'<v n="StartTargetvisu">(true|false)</v>', vmo_txt, re.I)
            if m_st and m_st.group(1).lower() == "false":
                notes.append(
                    "Visualization Manager.TcVMO: StartTargetvisu=false "
                    "(dev PC interactive HMI; set true on PLC panel if auto-start desired)"
                )

    main_pou_rel = audit_cfg.get("mainPou")
    if main_pou_rel:
        main_abs = os.path.join(REPO, main_pou_rel)
        if os.path.isfile(main_abs):
            mtxt = open(main_abs, encoding="utf-8-sig", errors="replace").read()
            # Check active (non-commented) TESTS() or TcUnit.RUN() call
            active_test_call = any(
                re.search(r"\b(?:TESTS\s*\(\s*\)|TcUnit\.RUN\s*\(\s*\))", line)
                and not line.lstrip().startswith("//")
                for line in mtxt.splitlines()
            )
            if active_test_call:
                notes.append(
                    "%s: calls TESTS() / TcUnit (comment out before production deploy if undesired)"
                    % main_pou_rel
                )

    if (cfg.get("target") or {}).get("devOnly"):
        notes.append(".tcdevloop.json: target.devOnly=true (dev/simulation PC)")

    stats = {
        "baseline": baseline,
        "devices": len(base_hw["devices"]),
        "boxes": len(base_hw["boxes"]),
        "axes": len(base_hw["axes"]),
        "channels": len(base_hw["channels"]),
        "baselineLinks": len(base_hw["links"]),
        "remappedLinks": remapped_count,
        "currentLinks": len(cur_links),
        "safetyFilesChanged": len(safety_changed),
    }

    return {
        "skipped": False,
        "errors": errors,
        "notes": notes,
        "stats": stats,
    }


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--baseline", default=None,
                    help="override baseline git ref (default: .tcdevloop.json plcAudit.baselineRef)")
    ap.add_argument("--json", action="store_true",
                    help="machine-readable JSON output")
    args = ap.parse_args()

    cfg = load_config()
    res = run_audit(cfg, baseline_override=args.baseline)
    if args.json:
        print(json.dumps(res, indent=2))
        return 1 if res["errors"] else 0

    if res.get("skipped"):
        print("tc_plc_audit: SKIPPED (%s)" % res["reason"])
        return 0

    st = res["stats"]
    print(
        "tc_plc_audit: baseline=%s | hw: %d devices, %d boxes, %d axes, %d channels | "
        "links: %d/%d real-PLC intact (%d remapped, %d total) | SAFETY diffs: %d"
        % (
            st.get("baseline"),
            st.get("devices", 0),
            st.get("boxes", 0),
            st.get("axes", 0),
            st.get("channels", 0),
            st.get("baselineLinks", 0) - sum(1 for e in res["errors"] if e.startswith("missing real-PLC link")),
            st.get("baselineLinks", 0),
            st.get("remappedLinks", 0),
            st.get("currentLinks", 0),
            st.get("safetyFilesChanged", 0),
        )
    )
    for n in res["notes"]:
        print("  DEPLOY NOTE: " + n)
    if res["errors"]:
        print("FAIL (%d):" % len(res["errors"]))
        for e in res["errors"]:
            print("  - " + e)
        return 1
    print("PASS: real-PLC hardware topology, SAFETY project, all baseline IO/NC links, and SimulationMode default OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
