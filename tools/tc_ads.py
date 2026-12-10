#!/usr/bin/env python3
"""ADS helper for the local TwinCAT runtime (wrapping tc_ads.ps1).

Aliases and logging paths come from .tcdevloop.json.

Usage:
  python tools/tc_ads.py state
  python tools/tc_ads.py read  simMode [--type BOOL|INT|UDINT|STRING|...]
  python tools/tc_ads.py read  MAIN.Seedra.HMI_Loader.sFlashButtonText --type STRING
  python tools/tc_ads.py batch-read simMode machineState MAIN.Seedra.HMI_Loader.bUsbPresent:BOOL [--json]
  python tools/tc_ads.py write simMode false
  python tools/tc_ads.py write debugLogEnabled true
  python tools/tc_ads.py logs   [--limit 20] [--source all|debug|events] [--json]
  python tools/tc_ads.py status [--limit 10] [--json]
  python tools/tc_ads.py spam   [--json]
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config

PS = os.path.join(REPO, "tools", "tc_ads.ps1")

SEVERITY_NAMES = {
    0: "Verbose",
    1: "Info",
    2: "Warning",
    3: "Error",
    4: "Critical",
}

PACKML_STATE_NAMES = {
    0: "Undefined",
    1: "Clearing",
    2: "Stopped",
    3: "Starting",
    4: "Idle",
    5: "Suspended",
    6: "Execute",
    7: "Stopping",
    8: "Aborting",
    9: "Aborted",
    10: "Holding",
    11: "Held",
    12: "Unholding",
    13: "Suspending",
    14: "Unsuspending",
    15: "Resetting",
    16: "Completing",
    17: "Complete",
}


def resolve(cfg, symbol_or_alias):
    """Alias (no dot) -> full symbol path from ads.symbols; full paths pass through."""
    if "." in symbol_or_alias:
        return symbol_or_alias
    syms = (cfg.get("ads") or {}).get("symbols") or {}
    return syms.get(symbol_or_alias, symbol_or_alias)


def run(args, capture=False):
    cfg = load_config()
    ads = cfg.get("ads") or {}
    netid = ads.get("netId", "127.0.0.1.1.1")
    port = str(ads.get("port", 851))
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
           "-File", PS, "-NetId", netid, "-Port", port] + args
    r = subprocess.run(cmd, capture_output=True, text=True)
    if capture:
        return r.returncode, r.stdout, r.stderr
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    return r.returncode


def batch_read(cfg, specs):
    """Read multiple PLC symbols in one ADS connection. Returns (ok, payload_dict)."""
    fd, spec_path = tempfile.mkstemp(prefix="tc_ads_batch_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(specs, f)
        rc, out, err = run(["batch-read", "-SpecFile", spec_path], capture=True)
        raw = (out or "").strip()
        if not raw:
            return False, {"ok": False, "error": (err or "empty ADS response").strip()}
        try:
            data = json.loads(raw.splitlines()[-1])
        except ValueError:
            return False, {"ok": False, "error": raw or err.strip()}
        return bool(data.get("ok")) and rc == 0, data
    finally:
        try:
            os.remove(spec_path)
        except OSError:
            pass


def _msg_type_label(mask):
    try:
        v = int(mask)
    except (TypeError, ValueError):
        return str(mask)
    if v & 4:
        return "ERROR"
    if v & 2:
        return "WARN"
    if v & 1:
        return "HINT"
    return "0x%X" % v


def _severity_label(val):
    try:
        return SEVERITY_NAMES.get(int(val), str(val))
    except (TypeError, ValueError):
        return str(val)


def _diag_specs(prefix, tag):
    return [
        {"key": f"{tag}.total", "symbol": f"{prefix}.stDiagnostics.nTotalCount", "type": "UDINT"},
        {"key": f"{tag}.suppressed", "symbol": f"{prefix}.stDiagnostics.nSuppressedCount", "type": "UDINT"},
        {"key": f"{tag}.window", "symbol": f"{prefix}.stDiagnostics.nWindowCount", "type": "UDINT"},
        {"key": f"{tag}.maxWindow", "symbol": f"{prefix}.stDiagnostics.nMaxWindowCount", "type": "UDINT"},
        {"key": f"{tag}.consecDup", "symbol": f"{prefix}.stDiagnostics.nConsecutiveDupCount", "type": "UDINT"},
        {"key": f"{tag}.maxConsecDup", "symbol": f"{prefix}.stDiagnostics.nMaxConsecutiveDup", "type": "UDINT"},
        {"key": f"{tag}.spam", "symbol": f"{prefix}.stDiagnostics.bSpamDetected", "type": "BOOL"},
        {"key": f"{tag}.lastSource", "symbol": f"{prefix}.stDiagnostics.sLastSpamSource", "type": "STRING"},
        {"key": f"{tag}.lastMessage", "symbol": f"{prefix}.stDiagnostics.sLastSpamMessage", "type": "STRING"},
    ]


def query_spam(cfg):
    """Query both debug logger and EventLogger listener anti-spam diagnostics."""
    log_cfg = cfg.get("logging") or {}
    dbg_sym = log_cfg.get("debugLogger")
    ev_sym = log_cfg.get("eventListener")
    if not dbg_sym and not ev_sym:
        return 2, {"ok": False, "error": "No 'logging' section configured in .tcdevloop.json"}

    specs = []
    if dbg_sym:
        specs += _diag_specs(dbg_sym, "dbg")
        specs.append({"key": "dbg.enabled", "symbol": f"{dbg_sym}.bDebugLogEnabled", "type": "BOOL"})
    if ev_sym:
        specs += _diag_specs(ev_sym, "ev")
        specs.append({"key": "ev.queueCount", "symbol": f"{ev_sym}.nQueueCount", "type": "INT"})
        specs.append({"key": "ev.overflow", "symbol": f"{ev_sym}.nQueueOverflowCount", "type": "UDINT"})
        specs.append({"key": "ev.historyCount", "symbol": f"{ev_sym}.nHistoryCount", "type": "INT"})

    ok, data = batch_read(cfg, specs)
    if not ok:
        return 2, {"ok": False, "error": data.get("error", "ADS read failed")}

    v = data.get("values") or {}
    max_dbg_sup = int(log_cfg.get("maxDebugSuppressed", 0))
    max_ev_sup = int(log_cfg.get("maxEventSuppressed", 0))
    max_ev_ovf = int(log_cfg.get("maxEventQueueOverflow", 0))

    offenders = []
    result = {"ok": True, "adsState": data.get("adsState"), "spamDetected": False, "offenders": offenders}

    if dbg_sym:
        dbg_info = {
            "enabled": bool(v.get("dbg.enabled")),
            "totalCount": int(v.get("dbg.total", 0)),
            "suppressedCount": int(v.get("dbg.suppressed", 0)),
            "maxWindowCount": int(v.get("dbg.maxWindow", 0)),
            "maxConsecutiveDup": int(v.get("dbg.maxConsecDup", 0)),
            "spamDetected": bool(v.get("dbg.spam")),
            "lastSpamSource": str(v.get("dbg.lastSource", "")),
            "lastSpamMessage": str(v.get("dbg.lastMessage", "")),
        }
        result["debugLogger"] = dbg_info
        if dbg_info["spamDetected"] or dbg_info["suppressedCount"] > max_dbg_sup:
            offenders.append("debugLogger")

    if ev_sym:
        ev_info = {
            "totalCount": int(v.get("ev.total", 0)),
            "suppressedCount": int(v.get("ev.suppressed", 0)),
            "maxWindowCount": int(v.get("ev.maxWindow", 0)),
            "maxConsecutiveDup": int(v.get("ev.maxConsecDup", 0)),
            "queueCount": int(v.get("ev.queueCount", 0)),
            "queueOverflowCount": int(v.get("ev.overflow", 0)),
            "historyCount": int(v.get("ev.historyCount", 0)),
            "spamDetected": bool(v.get("ev.spam")),
            "lastSpamSource": str(v.get("ev.lastSource", "")),
            "lastSpamMessage": str(v.get("ev.lastMessage", "")),
        }
        result["eventListener"] = ev_info
        if (ev_info["spamDetected"]
                or ev_info["suppressedCount"] > max_ev_sup
                or ev_info["queueOverflowCount"] > max_ev_ovf):
            offenders.append("eventListener")

    result["spamDetected"] = len(offenders) > 0
    return (1 if result["spamDetected"] else 0), result


def cmd_spam(cfg, as_json):
    code, res = query_spam(cfg)
    if as_json:
        print(json.dumps(res, indent=2))
        return code
    if not res.get("ok"):
        sys.stderr.write("ADS spam query failed: %s\n" % res.get("error"))
        return 2
    dbg = res.get("debugLogger")
    ev = res.get("eventListener")
    if dbg:
        print("DebugLogger:   enabled=%s total=%d suppressed=%d maxWin=%d maxDup=%d spam=%s" % (
            dbg["enabled"], dbg["totalCount"], dbg["suppressedCount"],
            dbg["maxWindowCount"], dbg["maxConsecutiveDup"], dbg["spamDetected"]))
        if dbg["spamDetected"]:
            print("  lastSpam: [%s] %s" % (dbg["lastSpamSource"], dbg["lastSpamMessage"]))
    if ev:
        print("EventListener: total=%d suppressed=%d maxWin=%d maxDup=%d queue=%d overflow=%d history=%d spam=%s" % (
            ev["totalCount"], ev["suppressedCount"], ev["maxWindowCount"],
            ev["maxConsecutiveDup"], ev["queueCount"], ev["queueOverflowCount"],
            ev["historyCount"], ev["spamDetected"]))
        if ev["spamDetected"]:
            print("  lastSpam: [%s] %s" % (ev["lastSpamSource"], ev["lastSpamMessage"]))
    print("SPAM CHECK: " + ("FAIL (%s)" % ", ".join(res["offenders"]) if res["spamDetected"] else "PASS"))
    return code


def cmd_logs(cfg, limit, source, as_json):
    log_cfg = cfg.get("logging") or {}
    dbg_sym = log_cfg.get("debugLogger")
    ev_sym = log_cfg.get("eventListener")
    ring_cap = int(log_cfg.get("debugRingSize", 32))
    hist_cap = int(log_cfg.get("eventHistorySize", 100))

    header_specs = []
    if source in ("all", "debug") and dbg_sym:
        header_specs += _diag_specs(dbg_sym, "dbg")
        header_specs += [
            {"key": "dbg.enabled", "symbol": f"{dbg_sym}.bDebugLogEnabled", "type": "BOOL"},
            {"key": "dbg.ringCount", "symbol": f"{dbg_sym}.nRingCount", "type": "INT"},
            {"key": "dbg.ringWrite", "symbol": f"{dbg_sym}.nRingWriteIndex", "type": "INT"},
        ]
    if source in ("all", "events") and ev_sym:
        header_specs += _diag_specs(ev_sym, "ev")
        header_specs += [
            {"key": "ev.queueCount", "symbol": f"{ev_sym}.nQueueCount", "type": "INT"},
            {"key": "ev.overflow", "symbol": f"{ev_sym}.nQueueOverflowCount", "type": "UDINT"},
            {"key": "ev.historyCount", "symbol": f"{ev_sym}.nHistoryCount", "type": "INT"},
        ]

    if not header_specs:
        sys.stderr.write("No matching logging symbols configured in .tcdevloop.json\n")
        return 2

    ok, hdata = batch_read(cfg, header_specs)
    if not ok:
        if as_json:
            print(json.dumps({"ok": False, "error": hdata.get("error", "ADS read failed")}))
        else:
            sys.stderr.write("ADS logs query failed: %s\n" % hdata.get("error"))
        return 2

    hv = hdata.get("values") or {}
    entry_specs = []
    dbg_indices = []
    ev_indices = []

    if source in ("all", "debug") and dbg_sym:
        rcount = min(int(hv.get("dbg.ringCount", 0)), ring_cap, limit)
        widx = int(hv.get("dbg.ringWrite", 0))
        if rcount > 0 and 1 <= widx <= ring_cap:
            for k in range(rcount):
                idx = ((widx - 1 - k) % ring_cap) + 1
                dbg_indices.append(idx)
                base = f"{dbg_sym}.aRingBuffer[{idx}]"
                entry_specs += [
                    {"key": f"d{k}.seq", "symbol": f"{base}.nSequence", "type": "UDINT"},
                    {"key": f"d{k}.type", "symbol": f"{base}.nMsgType", "type": "DWORD"},
                    {"key": f"d{k}.src", "symbol": f"{base}.sSource", "type": "STRING"},
                    {"key": f"d{k}.msg", "symbol": f"{base}.sMessage", "type": "STRING"},
                    {"key": f"d{k}.ts", "symbol": f"{base}.tTimestampMs", "type": "UDINT"},
                ]

    if source in ("all", "events") and ev_sym:
        hcount = min(int(hv.get("ev.historyCount", 0)), hist_cap, limit)
        for k in range(1, hcount + 1):
            ev_indices.append(k)
            base = f"{ev_sym}.aAlarmHistory[{k}]"
            entry_specs += [
                {"key": f"e{k}.txt", "symbol": f"{base}.sMessageText", "type": "STRING"},
                {"key": f"e{k}.ts", "symbol": f"{base}.nTimestamp", "type": "ULINT"},
                {"key": f"e{k}.sev", "symbol": f"{base}.eSeverity", "type": "INT"},
            ]

    ev_vals = {}
    if entry_specs:
        ok2, edata = batch_read(cfg, entry_specs)
        if not ok2:
            if as_json:
                print(json.dumps({"ok": False, "error": edata.get("error", "ADS entry read failed")}))
            else:
                sys.stderr.write("ADS log entries query failed: %s\n" % edata.get("error"))
            return 2
        ev_vals = edata.get("values") or {}

    debug_entries = []
    for k in range(len(dbg_indices)):
        debug_entries.append({
            "sequence": int(ev_vals.get(f"d{k}.seq", 0)),
            "level": _msg_type_label(ev_vals.get(f"d{k}.type", 0)),
            "timestampMs": int(ev_vals.get(f"d{k}.ts", 0)),
            "source": str(ev_vals.get(f"d{k}.src", "")),
            "message": str(ev_vals.get(f"d{k}.msg", "")),
        })

    event_entries = []
    for k in ev_indices:
        event_entries.append({
            "index": k,
            "severity": _severity_label(ev_vals.get(f"e{k}.sev", 0)),
            "timestamp": int(ev_vals.get(f"e{k}.ts", 0)),
            "message": str(ev_vals.get(f"e{k}.txt", "")),
        })

    payload = {
        "ok": True,
        "adsState": hdata.get("adsState"),
        "debug": {
            "enabled": bool(hv.get("dbg.enabled")),
            "totalCount": int(hv.get("dbg.total", 0)),
            "suppressedCount": int(hv.get("dbg.suppressed", 0)),
            "spamDetected": bool(hv.get("dbg.spam")),
            "entries": debug_entries,
        } if source in ("all", "debug") and dbg_sym else None,
        "events": {
            "totalCount": int(hv.get("ev.total", 0)),
            "suppressedCount": int(hv.get("ev.suppressed", 0)),
            "queueCount": int(hv.get("ev.queueCount", 0)),
            "queueOverflowCount": int(hv.get("ev.overflow", 0)),
            "historyCount": int(hv.get("ev.historyCount", 0)),
            "spamDetected": bool(hv.get("ev.spam")),
            "entries": event_entries,
        } if source in ("all", "events") and ev_sym else None,
    }

    if as_json:
        print(json.dumps(payload, indent=2))
        return 0

    if payload["debug"] is not None:
        d = payload["debug"]
        print("=== Debug Logs (enabled=%s total=%d suppressed=%d spam=%s) ===" % (
            d["enabled"], d["totalCount"], d["suppressedCount"], d["spamDetected"]))
        if not d["entries"]:
            print("  (no debug entries)")
        for e in d["entries"]:
            print("  #%d [%s] %dms [%s] %s" % (
                e["sequence"], e["level"], e["timestampMs"], e["source"], e["message"]))

    if payload["events"] is not None:
        ev = payload["events"]
        print("=== EventLogger History (total=%d suppressed=%d queue=%d overflow=%d history=%d spam=%s) ===" % (
            ev["totalCount"], ev["suppressedCount"], ev["queueCount"],
            ev["queueOverflowCount"], ev["historyCount"], ev["spamDetected"]))
        if not ev["entries"]:
            print("  (no event history entries)")
        for e in ev["entries"]:
            print("  [%d] [%s] ts=%d %s" % (
                e["index"], e["severity"], e["timestamp"], e["message"]))

    return 0


def cmd_status(cfg, limit, as_json):
    """One-shot live PLC snapshot: ADS state, key symbols, and recent logs."""
    ads = cfg.get("ads") or {}
    syms = ads.get("symbols") or {}
    types = ads.get("types") or {}
    wanted = ["simMode", "scenarioId", "machineState", "gantryInit"]
    specs = []
    for key in wanted:
        if key in syms:
            specs.append({
                "key": key,
                "symbol": syms[key],
                "type": types.get(key, ""),
            })

    ok, data = batch_read(cfg, specs) if specs else (True, {"ok": True, "adsState": "Unknown", "values": {}})
    if not ok:
        err = data.get("error", "ADS status read failed")
        if as_json:
            print(json.dumps({"ok": False, "error": err}, indent=2))
        else:
            sys.stderr.write("ADS status error: %s\n" % err)
        return 1

    vals = data.get("values") or {}
    st_num = vals.get("machineState")
    st_name = PACKML_STATE_NAMES.get(int(st_num), str(st_num)) if st_num is not None else "Unknown"

    if as_json:
        payload = {
            "ok": True,
            "adsState": data.get("adsState"),
            "machineStateName": st_name,
            "values": vals,
        }
        print(json.dumps(payload, indent=2))
        return 0

    print("=== Live PLC Status (AdsState=%s) ===" % data.get("adsState"))
    print("  machineState: %s (%s)" % (st_num, st_name))
    for k in wanted:
        if k != "machineState" and k in vals:
            print("  %s: %s" % (k, vals[k]))

    if limit > 0 and cfg.get("logging"):
        return cmd_logs(cfg, limit, "all", False)
    return 0


def cmd_batch_read(cfg, items, as_json):
    """Read multiple aliases or symbol[:TYPE] specs in a single ADS connection."""
    ads = cfg.get("ads") or {}
    types = ads.get("types") or {}
    specs = []
    for raw_item in items:
        if ":" in raw_item:
            sym_or_alias, explicit_type = raw_item.rsplit(":", 1)
        else:
            sym_or_alias, explicit_type = raw_item, ""
        resolved = resolve(cfg, sym_or_alias)
        typ = explicit_type or types.get(sym_or_alias, "")
        specs.append({"key": sym_or_alias, "symbol": resolved, "type": typ})

    ok, data = batch_read(cfg, specs)
    if as_json:
        print(json.dumps(data, indent=2))
        return 0 if ok else 1
    if not ok:
        sys.stderr.write("ADS batch-read error: %s\n" % data.get("error", "unknown"))
        return 1
    vals = data.get("values") or {}
    for s in specs:
        k = s["key"]
        print("%s = %s" % (k, vals.get(k)))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("state")
    p_read = sub.add_parser("read")
    p_read.add_argument("symbol_or_alias")
    p_read.add_argument("--type", default=None)
    p_batch = sub.add_parser("batch-read")
    p_batch.add_argument("items", nargs="+",
                         help="aliases or symbol[:TYPE] entries to read in one ADS call")
    p_batch.add_argument("--json", action="store_true")
    p_write = sub.add_parser("write")
    p_write.add_argument("symbol_or_alias")
    p_write.add_argument("value")
    p_write.add_argument("--type", default=None)
    p_logs = sub.add_parser("logs")
    p_logs.add_argument("--limit", type=int, default=20)
    p_logs.add_argument("--source", choices=["all", "debug", "events"], default="all")
    p_logs.add_argument("--json", action="store_true")
    p_status = sub.add_parser("status")
    p_status.add_argument("--limit", type=int, default=10)
    p_status.add_argument("--json", action="store_true")
    p_spam = sub.add_parser("spam")
    p_spam.add_argument("--json", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    ads = cfg.get("ads") or {}
    types = ads.get("types") or {}
    if args.cmd == "state":
        return run(["state"])
    if args.cmd == "read":
        a = ["read", "-Symbol", resolve(cfg, args.symbol_or_alias)]
        t = args.type or types.get(args.symbol_or_alias)
        if t:
            a += ["-Type", t]
        return run(a)
    if args.cmd == "batch-read":
        return cmd_batch_read(cfg, args.items, args.json)
    if args.cmd == "write":
        a = ["write", "-Symbol", resolve(cfg, args.symbol_or_alias),
             "-Value", args.value]
        t = args.type or types.get(args.symbol_or_alias)
        if t:
            a += ["-Type", t]
        return run(a)
    if args.cmd == "logs":
        return cmd_logs(cfg, args.limit, args.source, args.json)
    if args.cmd == "status":
        return cmd_status(cfg, args.limit, args.json)
    if args.cmd == "spam":
        return cmd_spam(cfg, args.json)
    return 2


if __name__ == "__main__":
    sys.exit(main())
