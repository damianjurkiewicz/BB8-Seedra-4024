#!/usr/bin/env python3
"""Post-build analysis of a LaunchTcUnit run.

Checks, from artifacts only (no guessing):
  - runner exit code in the log ("Exit code is N" / "EXIT=N")
  - compiler error count (lines with "Description:")
  - PLC crash indicator ("invalid AdsState Stop<>Run")
  - TcUnit xUnit XML: tests / failures
  - tsproj NC/IO links still present (XAE strips them on activation)
  - PLC page faults in the Windows event log (last N minutes)

Usage:
  python tools/tc_postbuild.py --log tcunit-auto.log [--xml PATH]
                               [--minutes 15] [--no-events] [--clean]
Exit 0 = run is green.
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


def main():
    cfg = load_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default=os.path.join(REPO, "tcunit-auto.log"))
    ap.add_argument("--xml", default=repo_path("xunit", cfg) or os.path.join(
        REPO, "TcUnit_xUnit_results.xml"))
    ap.add_argument("--minutes", type=int, default=15)
    ap.add_argument("--since", default=None,
                    help="ISO timestamp (YYYY-MM-DDTHH:MM:SS) to bound event-log check to this run")
    ap.add_argument("--no-events", action="store_true")
    ap.add_argument("--no-spam-check", action="store_true")
    ap.add_argument("--clean", action="store_true")
    ap.add_argument("--runner-exit", type=int, default=None,
                    help="return code of LaunchTcUnit.bat (authoritative)")
    args = ap.parse_args()

    ok = True

    log = open(args.log, encoding="utf-8", errors="replace").read() \
        if os.path.isfile(args.log) else ""
    m = re.findall(r"(?:Exit code is|EXIT=)(\d+)", log)
    exit_code = int(m[-1]) if m else args.runner_exit
    n_err = log.count("Description:")
    n_crash = log.count("invalid AdsState")
    print("log=%s" % os.path.relpath(args.log, REPO))
    print("  - runner exit code: %s" % exit_code)
    print("  - compiler errors (Description lines): %d" % n_err)
    print("  - PLC crash markers (invalid AdsState): %d" % n_crash)
    if exit_code != 0 or n_err or n_crash:
        ok = False

    if os.path.isfile(args.xml):
        root = ET.parse(args.xml).getroot()
        tests = root.get("tests")
        failures = root.get("failures")
        print("  - TcUnit xUnit: tests=%s failures=%s" % (tests, failures))
        if failures not in ("0", None):
            ok = False
            for tc in root.iter("testcase"):
                if tc.get("status") != "PASS":
                    print("    - FAILED: %s" % tc.get("name"))
    else:
        print("  - TcUnit xUnit: %s not found" % os.path.relpath(args.xml, REPO))
        if exit_code == 0:
            print("    (warning: exit 0 but no xUnit file)")

    # tsproj links
    r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "tc_links.py"),
                        "--check"], capture_output=True, text=True)
    print("  - tsproj NC/IO links:")
    for line in r.stdout.strip().splitlines():
        print("    " + line)
    if r.returncode != 0:
        print("    (links re-added automatically at the start of the next tc_run.py)")
        # warning only: XAE strips them on activation; tc_run re-adds pre-build

    if not args.no_events:
        ps = os.path.join(REPO, "tools", "get_pagefaults.ps1")
        pf_args = ["-Since", args.since] if args.since else ["-Minutes", str(args.minutes)]
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy",
                            "Bypass", "-File", ps] + pf_args,
                           capture_output=True, text=True)
        line = (r.stdout.strip().splitlines() or ["PAGEFAULTS: ?"])[-1]
        print("  - event log: " + line)
        if "none" not in line:
            ok = False

    if not args.no_events and not args.no_spam_check and cfg.get("logging"):
        try:
            r = subprocess.run(
                [sys.executable, os.path.join(REPO, "tools", "tc_ads.py"),
                 "spam", "--json"],
                capture_output=True, text=True, timeout=30)
            raw = (r.stdout or "").strip()
            data = json.loads(raw) if raw else {"ok": False, "error": (r.stderr or "no output").strip()}
        except Exception as exc:
            r = None
            data = {"ok": False, "error": str(exc)}

        if not data.get("ok"):
            print("  - log spam check: SKIPPED (ADS unavailable: %s)" % data.get("error", "unknown"))
        else:
            dbg = data.get("debugLogger") or {}
            ev = data.get("eventListener") or {}
            if data.get("spamDetected"):
                ok = False
                offenders = ", ".join(data.get("offenders") or [])
                print("  - log spam check: FAIL (spam detected on: %s)" % offenders)
                if dbg:
                    print("    - debugLogger: total=%s suppressed=%s maxWin=%s maxDup=%s spam=%s last=[%s] %s" % (
                        dbg.get("totalCount"), dbg.get("suppressedCount"),
                        dbg.get("maxWindowCount"), dbg.get("maxConsecutiveDup"),
                        dbg.get("spamDetected"), dbg.get("lastSpamSource"),
                        dbg.get("lastSpamMessage")))
                if ev:
                    print("    - eventListener: total=%s suppressed=%s maxWin=%s maxDup=%s overflow=%s spam=%s last=[%s] %s" % (
                        ev.get("totalCount"), ev.get("suppressedCount"),
                        ev.get("maxWindowCount"), ev.get("maxConsecutiveDup"),
                        ev.get("queueOverflowCount"), ev.get("spamDetected"),
                        ev.get("lastSpamSource"), ev.get("lastSpamMessage")))
            else:
                print("  - log spam check: PASS (debug: total=%s suppressed=%s spam=%s; events: total=%s suppressed=%s overflow=%s spam=%s)" % (
                    dbg.get("totalCount", 0), dbg.get("suppressedCount", 0), dbg.get("spamDetected", False),
                    ev.get("totalCount", 0), ev.get("suppressedCount", 0),
                    ev.get("queueOverflowCount", 0), ev.get("spamDetected", False)))

    if args.clean:
        subprocess.run([sys.executable, os.path.join(REPO, "tools", "tc_guard.py"),
                        "clean"], capture_output=True, text=True)

    print("POSTBUILD: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
