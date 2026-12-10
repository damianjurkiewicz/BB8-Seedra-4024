#!/usr/bin/env python3
"""Layer-2 live command matrix over ADS (the "test przez kabel").

Drives the real PLC in simulation mode exactly like the HMI does:
writes PackML commands to the command symbol, polls the machine state
symbol, and prints the resulting (state x command) matrix.

Generic: symbol aliases, types, netId/port come from .tcdevloop.json
(-> ads.symbols / ads.types / ads.netId / ads.port). No project-specific
names are hardcoded here.

Usage:
  python tools/tc_ads_matrix.py                     # click every command once, print matrix row
  python tools/tc_ads_matrix.py --sim --scenario 1  # simMode=true, scenarioId=1 first
  python tools/tc_ads_matrix.py --path              # scripted recovery path Aborted->Clear->...->Stop
  python tools/tc_ads_matrix.py --commands 9,1,2,8  # subset of command ids
  python tools/tc_ads_matrix.py --settle 10 --interval 200
"""

import argparse
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config

PS = os.path.join(REPO, "tools", "tc_ads.ps1")

# ISA-TR88.00.02-2015 (PackML V3.0) numeric ids -- standard numbering of
# E_PMLCommand / E_PMLState. Overridable via .tcdevloop.json -> ads.matrix.
DEFAULT_COMMANDS = {0: "Undefined", 1: "Reset", 2: "Start", 3: "Stop",
                    4: "Hold", 5: "Unhold", 6: "Suspend", 7: "Unsuspend",
                    8: "Abort", 9: "Clear", 10: "Complete"}
DEFAULT_STATES = {0: "Undefined", 1: "Clearing", 2: "Stopped", 3: "Starting",
                  4: "Idle", 5: "Suspended", 6: "Execute", 7: "Stopping",
                  8: "Aborting", 9: "Aborted", 10: "Holding", 11: "Held",
                  12: "Unholding", 13: "Suspending", 14: "Unsuspending",
                  15: "Resetting", 16: "Completing", 17: "Complete"}


def ads_call(cfg, action, symbol, value=None, typ=None):
    ads = cfg.get("ads") or {}
    netid = ads.get("netId", "127.0.0.1.1.1")
    port = str(ads.get("port", 851))
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
           "-File", PS, action, "-Symbol", symbol,
           "-NetId", netid, "-Port", port]
    if typ:
        cmd += ["-Type", typ]
    if value is not None:
        cmd += ["-Value", str(value)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ADS %s %s failed rc=%d: %s" %
                           (action, symbol, r.returncode, r.stderr.strip()))
    return r.stdout.strip()


def resolve(cfg, alias):
    syms = (cfg.get("ads") or {}).get("symbols") or {}
    return syms.get(alias, alias)


def sym_type(cfg, alias):
    types = (cfg.get("ads") or {}).get("types") or {}
    return types.get(alias)


def read_int(cfg, alias):
    out = ads_call(cfg, "read", resolve(cfg, alias), typ=sym_type(cfg, alias))
    m = re.findall(r"-?\d+", out)
    if not m:
        raise RuntimeError("cannot parse int from read %s: %r" % (alias, out))
    return int(m[-1])


def write_val(cfg, alias, value):
    ads_call(cfg, "write", resolve(cfg, alias), value=value,
             typ=sym_type(cfg, alias))


def fire(cfg, cmd_id, settle, interval_ms):
    """Write the command like the HMI, poll the machine state, clear the flag."""
    write_val(cfg, "commandState", cmd_id)
    state = None
    for _ in range(max(1, settle)):
        time.sleep(interval_ms / 1000.0)
        state = read_int(cfg, "machineState")
    # arbiter consumes and clears the flag; write Undefined to be explicit
    write_val(cfg, "commandState", 0)
    return state


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", action="store_true",
                    help="write simMode=true before the matrix")
    ap.add_argument("--scenario", type=int, default=None,
                    help="write scenarioId=<n> before the matrix")
    ap.add_argument("--commands", default=None,
                    help="comma list of command ids (default: all except Undefined)")
    ap.add_argument("--settle", type=int, default=5,
                    help="polls per command while waiting for the transition")
    ap.add_argument("--interval", type=int, default=200,
                    help="ms between polls")
    ap.add_argument("--path", action="store_true",
                    help="scripted recovery path instead of the one-shot matrix")
    args = ap.parse_args()

    cfg = load_config()
    matrix_cfg = (cfg.get("ads") or {}).get("matrix") or {}
    commands = matrix_cfg.get("commands") or DEFAULT_COMMANDS
    states = matrix_cfg.get("states") or DEFAULT_STATES

    if args.sim:
        write_val(cfg, "simMode", "true")
        print("simMode=true")
    if args.scenario is not None:
        write_val(cfg, "scenarioId", args.scenario)
        print("scenarioId=%d" % args.scenario)

    if args.path:
        # scripted cable test: Aborted -> Clear -> Stopped -> Reset -> Idle
        # -> Start -> Execute -> Stop -> Stopping/Stopped -> Abort -> Aborted
        path = [9, 1, 2, 3, 8]
        prev = read_int(cfg, "machineState")
        print("start state: %d (%s)" % (prev, states.get(prev, "?")))
        for cid in path:
            after = fire(cfg, cid, args.settle, args.interval)
            print("cmd %-9s (%2d): %d (%s) -> %d (%s)" %
                  (commands.get(cid, "?"), cid, prev, states.get(prev, "?"),
                   after, states.get(after, "?")))
            prev = after
        return

    ids = ([int(x) for x in args.commands.split(",")] if args.commands
           else sorted(k for k in commands if k != 0))
    print("matrix: machineState x commandState (settle=%d x %dms)" %
          (args.settle, args.interval))
    for cid in ids:
        before = read_int(cfg, "machineState")
        after = fire(cfg, cid, args.settle, args.interval)
        print("state %2d %-12s + cmd %-9s (%2d) -> %2d %-12s" %
              (before, states.get(before, "?"),
               commands.get(cid, "?"), cid,
               after, states.get(after, "?")))


if __name__ == "__main__":
    main()
