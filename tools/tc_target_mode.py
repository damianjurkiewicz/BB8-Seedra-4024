#!/usr/bin/env python3
"""Manual target-mode switcher between dev PC (simulation/tests) and real PLC.

INTENDED FOR MANUAL USE ONLY — never invoked automatically by tc_run.py.

Switches the minimal set of project/config knobs that differ between working on
a dev/simulation PC and deploying to the real Beckhoff PLC:
  1. .tsproj <Project>: TargetNetId & Target64Bit (optional via --no-netid)
  2. .tsproj IO device (e.g. Device 3 (EtherCAT)): Disabled="true" vs enabled
  3. .tsproj SafetyTask: Disabled="true" + AutoStart="false" vs enabled + AutoStart
  4. Visualization Manager.TcVMO: StartTargetvisu false vs true
  5. MAIN.TcPOU: TESTS(); uncommented vs //TESTS(); commented out
  6. .tcdevloop.json: target.devOnly true (PC) vs false (PLC safety guard)

Usage:
  python tools/tc_target_mode.py                # toggle PC <-> PLC (same as 'toggle')
  python tools/tc_target_mode.py toggle [--dry-run]
  python tools/tc_target_mode.py status [--json]
  python tools/tc_target_mode.py pc [--dry-run] [--no-netid] [--netid ID]
  python tools/tc_target_mode.py plc [--dry-run] [--no-netid] [--netid ID]

Exit codes:
  0  ok (for status: always 0 unless config/files are unreadable)
  1  error (missing file, XML validation failed, invalid arguments)
"""

import argparse
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config, repo_path


DEFAULT_TARGET_MODES = {
    "ioDeviceName": "Device 3 (EtherCAT)",
    "safetyTaskName": "SafetyTask",
    "pc": {
        "targetNetId": "127.0.0.1.1.1",
        "target64Bit": True,
        "ioDeviceDisabled": True,
        "safetyTaskDisabled": True,
        "safetyTaskAutoStart": False,
        "startTargetVisu": False,
        "testsEnabled": True,
        "devOnly": True,
    },
    "plc": {
        "targetNetId": None,
        "target64Bit": None,
        "ioDeviceDisabled": False,
        "safetyTaskDisabled": False,
        "safetyTaskAutoStart": True,
        "startTargetVisu": True,
        "testsEnabled": False,
        "devOnly": False,
    },
}


def _read_text_with_meta(path):
    raw = open(path, "rb").read()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    has_crlf = b"\r\n" in raw
    txt = raw.decode("utf-8-sig")
    return txt, has_bom, has_crlf


def _write_text_with_meta(path, txt, has_bom, has_crlf, validate_xml=False):
    if has_crlf:
        txt = txt.replace("\r\n", "\n").replace("\n", "\r\n")
    if validate_xml:
        ET.fromstring(txt)
    data = txt.encode("utf-8")
    if has_bom:
        data = b"\xef\xbb\xbf" + data
    with open(path, "wb") as f:
        f.write(data)


def _is_xae_running():
    if os.name != "nt":
        return False
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq TcXaeShell.exe", "/NH"],
            text=True,
            errors="replace",
            stderr=subprocess.DEVNULL,
        )
        return "tcxaeshell.exe" in out.lower()
    except Exception:
        return False


def _get_mode_cfg(cfg):
    merged = json.loads(json.dumps(DEFAULT_TARGET_MODES))
    user = cfg.get("targetModes") or {}
    for k, v in user.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k].update(v)
        else:
            merged[k] = v
    return merged


def _resolve_paths(cfg, mode_cfg):
    tsproj = repo_path("tsproj", cfg)
    plc_dir = repo_path("plcDir", cfg)
    vmo = os.path.join(plc_dir, "Visualization Manager.TcVMO") if plc_dir else None
    main_rel = (
        mode_cfg.get("mainPou")
        or (cfg.get("plcAudit") or {}).get("mainPou")
        or (os.path.join(cfg.get("plcDir", ""), "POUs", "MAIN.TcPOU") if cfg.get("plcDir") else None)
    )
    main_pou = os.path.join(REPO, main_rel) if main_rel else None
    cfg_path = cfg.get("_configPath") or os.path.join(REPO, ".tcdevloop.json")
    return {
        "tsproj": tsproj,
        "vmo": vmo,
        "mainPou": main_pou,
        "config": cfg_path,
    }


def _find_named_tag(xml_txt, tag_name, child_name):
    r"""Find (<Tag ...>)(\s*<Name>child_name</Name>) match in XML text."""
    pat = re.compile(
        r'(<%s\b[^>]*>)(\s*<Name>%s</Name>)' % (re.escape(tag_name), re.escape(child_name))
    )
    return pat.search(xml_txt), pat


def _set_xml_attr(open_tag, attr, value):
    """Set or remove an XML attribute on a single opening tag string.

    value=None removes the attribute; otherwise sets attr="value".
    """
    attr_pat = re.compile(r'\s+%s="[^"]*"' % re.escape(attr))
    if value is None:
        return attr_pat.sub("", open_tag)
    if attr_pat.search(open_tag):
        return attr_pat.sub(' %s="%s"' % (attr, value), open_tag, count=1)
    # Insert right before closing '>' (or '/>')
    if open_tag.endswith("/>"):
        return open_tag[:-2] + ' %s="%s"/>' % (attr, value)
    return open_tag[:-1] + ' %s="%s">' % (attr, value)


def _get_xml_attr(open_tag, attr):
    m = re.search(r'\b%s="([^"]*)"' % re.escape(attr), open_tag)
    return m.group(1) if m else None


def _inspect_state(cfg, mode_cfg, paths):
    state = {}
    test_prog = cfg.get("testProgram", "TESTS")
    io_dev = mode_cfg["ioDeviceName"]
    safety_task = mode_cfg["safetyTaskName"]

    # 1. .tsproj
    ts_txt, _, _ = _read_text_with_meta(paths["tsproj"])
    m_proj = re.search(r'<Project\b[^>]*>', ts_txt)
    if not m_proj:
        raise RuntimeError("Could not locate <Project ...> tag in %s" % paths["tsproj"])
    proj_tag = m_proj.group(0)
    state["targetNetId"] = _get_xml_attr(proj_tag, "TargetNetId")
    state["target64Bit"] = (_get_xml_attr(proj_tag, "Target64Bit") or "").lower() == "true"

    m_dev, _ = _find_named_tag(ts_txt, "Device", io_dev)
    if m_dev:
        dev_tag = m_dev.group(1)
        state["ioDeviceFound"] = True
        state["ioDeviceDisabled"] = (_get_xml_attr(dev_tag, "Disabled") or "").lower() == "true"
    else:
        state["ioDeviceFound"] = False
        state["ioDeviceDisabled"] = None

    m_task, _ = _find_named_tag(ts_txt, "Task", safety_task)
    if m_task:
        task_tag = m_task.group(1)
        state["safetyTaskFound"] = True
        state["safetyTaskDisabled"] = (_get_xml_attr(task_tag, "Disabled") or "").lower() == "true"
        auto_attr = _get_xml_attr(task_tag, "AutoStart")
        # TwinCAT omits AutoStart when true, sets AutoStart="false" when false
        state["safetyTaskAutoStart"] = (auto_attr is None) or (auto_attr.lower() != "false")
    else:
        state["safetyTaskFound"] = False
        state["safetyTaskDisabled"] = None
        state["safetyTaskAutoStart"] = None

    # 2. Visualization Manager.TcVMO
    if paths["vmo"] and os.path.isfile(paths["vmo"]):
        vmo_txt, _, _ = _read_text_with_meta(paths["vmo"])
        m_visu = re.search(r'<v n="StartTargetvisu">(true|false)</v>', vmo_txt, re.I)
        state["startTargetVisu"] = (m_visu.group(1).lower() == "true") if m_visu else None
    else:
        state["startTargetVisu"] = None

    # 3. MAIN.TcPOU
    if paths["mainPou"] and os.path.isfile(paths["mainPou"]):
        main_txt, _, _ = _read_text_with_meta(paths["mainPou"])
        m_impl = re.search(
            r'(<Implementation>\s*<ST><!\[CDATA\[)(.*?)(\]\]></ST>\s*</Implementation>)',
            main_txt,
            re.S,
        )
        if m_impl:
            body = m_impl.group(2)
            active_pat = re.compile(r'^[ \t]*%s\s*\(\s*\)\s*;' % re.escape(test_prog), re.M)
            commented_pat = re.compile(r'^[ \t]*//[ \t]*%s\s*\(\s*\)\s*;' % re.escape(test_prog), re.M)
            if active_pat.search(body):
                state["testsEnabled"] = True
            elif commented_pat.search(body):
                state["testsEnabled"] = False
            else:
                state["testsEnabled"] = None
        else:
            state["testsEnabled"] = None
    else:
        state["testsEnabled"] = None

    # 4. .tcdevloop.json target.devOnly
    state["devOnly"] = bool((cfg.get("target") or {}).get("devOnly", False))

    return state


def _classify_mode(state, mode_cfg):
    keys = [
        "ioDeviceDisabled",
        "safetyTaskDisabled",
        "safetyTaskAutoStart",
        "startTargetVisu",
        "testsEnabled",
        "devOnly",
    ]
    matches_pc = all(state.get(k) == mode_cfg["pc"][k] for k in keys if state.get(k) is not None)
    matches_plc = all(state.get(k) == mode_cfg["plc"][k] for k in keys if state.get(k) is not None)
    if matches_pc and not matches_plc:
        return "PC"
    if matches_plc and not matches_pc:
        return "PLC"
    return "MIXED"


def _apply_tsproj(path, profile, mode_cfg, change_netid, netid_override, dry_run):
    txt, has_bom, has_crlf = _read_text_with_meta(path)
    new_txt = txt
    changes = []

    # 1. <Project ...> TargetNetId / Target64Bit
    if change_netid:
        want_netid = netid_override if netid_override is not None else profile.get("targetNetId")
        want_64 = profile.get("target64Bit")
        m_proj = re.search(r'<Project\b[^>]*>', new_txt)
        if not m_proj:
            raise RuntimeError("Missing <Project> tag in %s" % path)
        old_tag = m_proj.group(0)
        new_tag = old_tag
        if want_netid:
            cur_netid = _get_xml_attr(new_tag, "TargetNetId")
            if cur_netid != want_netid:
                new_tag = _set_xml_attr(new_tag, "TargetNetId", want_netid)
                changes.append("Project.TargetNetId: %s -> %s" % (cur_netid, want_netid))
        if want_64 is not None:
            cur_64 = (_get_xml_attr(new_tag, "Target64Bit") or "").lower() == "true"
            if cur_64 != bool(want_64):
                new_tag = _set_xml_attr(new_tag, "Target64Bit", "true" if want_64 else None)
                changes.append("Project.Target64Bit: %s -> %s" % (cur_64, bool(want_64)))
        if new_tag != old_tag:
            new_txt = new_txt[:m_proj.start()] + new_tag + new_txt[m_proj.end():]

    # 2. EtherCAT IO Device
    io_dev = mode_cfg["ioDeviceName"]
    m_dev, pat_dev = _find_named_tag(new_txt, "Device", io_dev)
    if not m_dev:
        raise RuntimeError("IO device '%s' not found in %s" % (io_dev, path))
    old_dev_tag, dev_tail = m_dev.group(1), m_dev.group(2)
    want_dev_dis = bool(profile["ioDeviceDisabled"])
    cur_dev_dis = (_get_xml_attr(old_dev_tag, "Disabled") or "").lower() == "true"
    if cur_dev_dis != want_dev_dis:
        new_dev_tag = _set_xml_attr(old_dev_tag, "Disabled", "true" if want_dev_dis else None)
        new_txt = pat_dev.sub(lambda _: new_dev_tag + dev_tail, new_txt, count=1)
        changes.append("%s.Disabled: %s -> %s" % (io_dev, cur_dev_dis, want_dev_dis))

    # 3. SafetyTask (both Disabled AND AutoStart!)
    safety_task = mode_cfg["safetyTaskName"]
    m_task, pat_task = _find_named_tag(new_txt, "Task", safety_task)
    if not m_task:
        raise RuntimeError("Task '%s' not found in %s" % (safety_task, path))
    old_task_tag, task_tail = m_task.group(1), m_task.group(2)
    new_task_tag = old_task_tag
    want_task_dis = bool(profile["safetyTaskDisabled"])
    cur_task_dis = (_get_xml_attr(old_task_tag, "Disabled") or "").lower() == "true"
    if cur_task_dis != want_task_dis:
        new_task_tag = _set_xml_attr(new_task_tag, "Disabled", "true" if want_task_dis else None)
        changes.append("%s.Disabled: %s -> %s" % (safety_task, cur_task_dis, want_task_dis))

    want_auto = bool(profile["safetyTaskAutoStart"])
    cur_auto_attr = _get_xml_attr(old_task_tag, "AutoStart")
    cur_auto = (cur_auto_attr is None) or (cur_auto_attr.lower() != "false")
    if cur_auto != want_auto:
        # TwinCAT omits AutoStart when true and writes AutoStart="false" when false
        new_task_tag = _set_xml_attr(new_task_tag, "AutoStart", None if want_auto else "false")
        changes.append("%s.AutoStart: %s -> %s" % (safety_task, cur_auto, want_auto))

    if new_task_tag != old_task_tag:
        new_txt = pat_task.sub(lambda _: new_task_tag + task_tail, new_txt, count=1)

    if new_txt != txt and not dry_run:
        _write_text_with_meta(path, new_txt, has_bom, has_crlf, validate_xml=True)
    return changes


def _apply_vmo(path, profile, dry_run):
    if not path or not os.path.isfile(path):
        raise RuntimeError("Visualization Manager file not found: %s" % path)
    txt, has_bom, has_crlf = _read_text_with_meta(path)
    want_str = "true" if profile["startTargetVisu"] else "false"
    pat = re.compile(r'(<v n="StartTargetvisu">)(true|false)(</v>)', re.I)
    m = pat.search(txt)
    if not m:
        raise RuntimeError("StartTargetvisu tag not found in %s" % path)
    cur_str = m.group(2).lower()
    if cur_str == want_str:
        return []
    new_txt = pat.sub(r'\g<1>%s\g<3>' % want_str, txt, count=1)
    if not dry_run:
        _write_text_with_meta(path, new_txt, has_bom, has_crlf, validate_xml=True)
    return ["Visualization Manager.StartTargetvisu: %s -> %s" % (cur_str, want_str)]


def _apply_main_pou(path, test_prog, profile, dry_run):
    if not path or not os.path.isfile(path):
        raise RuntimeError("MAIN POU file not found: %s" % path)
    txt, has_bom, has_crlf = _read_text_with_meta(path)
    impl_pat = re.compile(
        r'(<Implementation>\s*<ST><!\[CDATA\[)(.*?)(\]\]></ST>\s*</Implementation>)',
        re.S,
    )
    m_impl = impl_pat.search(txt)
    if not m_impl:
        raise RuntimeError("Implementation CDATA not found in %s" % path)

    prefix, body, suffix = m_impl.groups()
    want_tests = bool(profile["testsEnabled"])
    active_pat = re.compile(r'^([ \t]*)(%s\s*\(\s*\)\s*;)' % re.escape(test_prog), re.M)
    commented_pat = re.compile(r'^([ \t]*)//[ \t]*(%s\s*\(\s*\)\s*;)' % re.escape(test_prog), re.M)

    new_body = body
    changes = []
    if want_tests:
        if active_pat.search(body):
            return []
        if commented_pat.search(body):
            new_body = commented_pat.sub(r'\1\2', body, count=1)
            changes.append("MAIN.%s(): commented -> active" % test_prog)
        else:
            sep = "" if (not body or body.endswith("\n")) else "\n"
            new_body = body + sep + "%s();\n" % test_prog
            changes.append("MAIN.%s(): absent -> added" % test_prog)
    else:
        if active_pat.search(body):
            new_body = active_pat.sub(r'\1//\2', body, count=1)
            changes.append("MAIN.%s(): active -> commented" % test_prog)
        else:
            return []

    new_txt = txt[:m_impl.start()] + prefix + new_body + suffix + txt[m_impl.end():]
    if not dry_run:
        _write_text_with_meta(path, new_txt, has_bom, has_crlf, validate_xml=True)
    return changes


def _apply_devloop_config(path, profile, dry_run):
    if not path or not os.path.isfile(path):
        return []
    txt, has_bom, has_crlf = _read_text_with_meta(path)
    want_str = "true" if profile["devOnly"] else "false"
    # Surgically update "devOnly" inside the "target" object without touching comments/layout
    pat = re.compile(r'("target"\s*:\s*\{[^{}]*?"devOnly"\s*:\s*)(true|false)', re.S)
    m = pat.search(txt)
    if not m:
        return []
    cur_str = m.group(2)
    if cur_str == want_str:
        return []
    new_txt = pat.sub(r'\g<1>%s' % want_str, txt, count=1)
    # Validate JSON before writing
    json.loads(new_txt)
    if not dry_run:
        _write_text_with_meta(path, new_txt, has_bom, has_crlf, validate_xml=False)
    return [".tcdevloop.json target.devOnly: %s -> %s" % (cur_str, want_str)]


def _print_status(state, mode_cfg, as_json=False):
    overall = _classify_mode(state, mode_cfg)
    if as_json:
        print(json.dumps({"mode": overall, "state": state}, indent=2))
        return
    io_dev = mode_cfg["ioDeviceName"]
    safety_task = mode_cfg["safetyTaskName"]
    print("Target mode: %s" % overall)
    print("  Project.TargetNetId           : %s (64-bit=%s)" % (state["targetNetId"], state["target64Bit"]))
    print("  %-30s: %s" % (
        io_dev,
        "DISABLED (PC)" if state["ioDeviceDisabled"] else "ENABLED (PLC)",
    ))
    print("  %-30s: %s, AutoStart=%s" % (
        safety_task,
        "DISABLED (PC)" if state["safetyTaskDisabled"] else "ENABLED (PLC)",
        state["safetyTaskAutoStart"],
    ))
    print("  TargetVisu StartTargetvisu    : %s (%s)" % (
        state["startTargetVisu"],
        "PLC auto-start" if state["startTargetVisu"] else "PC manual/integrated",
    ))
    print("  MAIN TESTS() call             : %s" % (
        "ACTIVE (PC)" if state["testsEnabled"] else ("COMMENTED (PLC)" if state["testsEnabled"] is False else "NOT FOUND"),
    ))
    print("  .tcdevloop.json devOnly       : %s (%s)" % (
        state["devOnly"],
        "PC full runner allowed" if state["devOnly"] else "PLC safety guard active",
    ))


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "mode",
        nargs="?",
        default="toggle",
        choices=["toggle", "status", "pc", "plc"],
        help="toggle (default: flip PC <-> PLC), status (read-only), pc, or plc",
    )
    ap.add_argument("--dry-run", action="store_true", help="preview changes without modifying files")
    ap.add_argument("--no-netid", action="store_true", help="do not change Project TargetNetId / Target64Bit")
    ap.add_argument("--netid", default=None, help="override TargetNetId (e.g. 5.141.80.204.1.1)")
    ap.add_argument("--json", action="store_true", help="JSON output (status mode)")
    args = ap.parse_args()

    cfg = load_config()
    mode_cfg = _get_mode_cfg(cfg)
    paths = _resolve_paths(cfg, mode_cfg)

    try:
        if args.mode == "status":
            state = _inspect_state(cfg, mode_cfg, paths)
            _print_status(state, mode_cfg, as_json=args.json)
            return 0

        target_mode = args.mode
        if target_mode == "toggle":
            cur_state = _inspect_state(cfg, mode_cfg, paths)
            cur_mode = _classify_mode(cur_state, mode_cfg)
            if cur_mode == "PC":
                target_mode = "plc"
            elif cur_mode == "PLC":
                target_mode = "pc"
            else:
                _print_status(cur_state, mode_cfg, as_json=False)
                print("")
                if sys.stdin.isatty():
                    choice = input("Current state is MIXED. Switch to [1] PLC or [2] PC? (Enter to cancel): ").strip().lower()
                    if choice in ("1", "plc"):
                        target_mode = "plc"
                    elif choice in ("2", "pc"):
                        target_mode = "pc"
                    else:
                        print("Cancelled.")
                        return 0
                else:
                    print("ERROR: Current state is MIXED; specify 'pc' or 'plc' explicitly.", file=sys.stderr)
                    return 1

        profile = mode_cfg[target_mode]
        xae_open = _is_xae_running()
        if xae_open and not args.dry_run:
            print("WARNING: TcXaeShell.exe is running — reload the solution in XAE (or close XAE first) so XAE does not overwrite switched files on save.")

        all_changes = []
        all_changes += _apply_tsproj(
            paths["tsproj"],
            profile,
            mode_cfg,
            change_netid=not args.no_netid,
            netid_override=args.netid,
            dry_run=args.dry_run,
        )
        all_changes += _apply_vmo(paths["vmo"], profile, dry_run=args.dry_run)
        all_changes += _apply_main_pou(
            paths["mainPou"], cfg.get("testProgram", "TESTS"), profile, dry_run=args.dry_run
        )
        all_changes += _apply_devloop_config(paths["config"], profile, dry_run=args.dry_run)

        prefix = "[DRY-RUN] " if args.dry_run else ""
        if all_changes:
            print("%sSwitched to %s mode (%d change(s)):" % (prefix, target_mode.upper(), len(all_changes)))
            for ch in all_changes:
                print("  - " + ch)
        else:
            print("%sAlready in %s mode (0 changes)." % (prefix, target_mode.upper()))

        if not args.dry_run:
            state = _inspect_state(load_config(), mode_cfg, paths)
            _print_status(state, mode_cfg, as_json=False)
            if target_mode == "plc":
                print("\nReminder for real PLC:")
                print("  1. Reload solution in TwinCAT XAE if it was open.")
                if state.get("targetNetId") == "127.0.0.1.1.1":
                    print("  2. Select your PLC route in XAE (Choose Target System) — TargetNetId is still 127.0.0.1.1.1.")
                    print("  3. Verify MAIN.Seedra.ConfigManager._bSimulationMode = FALSE on PLC.")
                    print("  4. Activate Configuration -> Run Mode.")
                else:
                    print("  2. Verify MAIN.Seedra.ConfigManager._bSimulationMode = FALSE on PLC.")
                    print("  3. Activate Configuration -> Run Mode.")
            else:
                print("\nReminder for dev PC:")
                print("  1. Reload solution in TwinCAT XAE if it was open.")
                print("  2. Ensure MAIN.Seedra.ConfigManager._bSimulationMode = TRUE on local runtime.")
            print("")
            print("========================================")
            print("              %s READY" % target_mode.upper())
            print("========================================")
        return 0
    except Exception as ex:
        print("ERROR: %s" % ex, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
