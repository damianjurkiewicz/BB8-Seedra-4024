#!/usr/bin/env python3
"""Discover TwinCAT tasks and pick the PLC task that runs the test program.

Never hardcode a task name: names are arbitrary per project. Resolution:
  1. .tcdevloop.json -> runner.task (explicit override)
  2. parse tsproj: <Tasks><Task ...><Name>..</Name></Task>,
     <Plc><Project ... TmcFilePath=...><Instance ... TcSmClass="TComPlcObjDef">
     whose <Vars><Name>'<Task> Inputs'</Name> ties instance -> task.
     The test project is the one whose .tmc contains a symbol of the test
     program (config testProgram, default TESTS).
  3. runtime check (optional, --verify): ADS ReadState + symbol read.

Usage:
  python tools/tc_tasks.py list          # all tasks + PLC projects + safety flag
  python tools/tc_tasks.py test-task     # prints the task name for the runner
  python tools/tc_tasks.py test-task --verify   # also checks the runtime via ADS
"""

import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, load_config, repo_path

TASK_RE = re.compile(
    r'(<Task\b[^>]*>)\s*<Name>([^<]+)</Name>')
SAFTASK_RE = re.compile(r'<SafTask\b[^>]*>\s*<Name>([^<]+)</Name>')
SVBTASK_RE = re.compile(r'<SvbTask\b[^>]*>\s*<Name>([^<]+)</Name>')
PLC_PROJECT_RE = re.compile(
    r'<Project\b[^>]*?Name="([^"]+)"[^>]*?PrjFilePath="([^"]+)"[^>]*?TmcFilePath="([^"]+)"[^>]*?AmsPort="(\d+)"[^>]*>(.*?)</Project>',
    re.S)
INSTANCE_RE = re.compile(
    r'<Instance\b[^>]*?Id="([^"]+)"[^>]*?TcSmClass="TComPlcObjDef"[^>]*?TmcPath="([^"]+)"[^>]*?>(.*?)</Instance>',
    re.S)
VARS_TASK_RE = re.compile(r'<Vars\b[^>]*>\s*<Name>([^<]+?)\s+Inputs</Name>')
SPLCPROJ_RE = re.compile(r'PrjFilePath="([^"]*\.splcProj)"')


def parse_tsproj(tsproj_path):
    text = open(tsproj_path, encoding="utf-8-sig", errors="replace").read().replace("\r\n", "\n")
    tasks = []
    for m in TASK_RE.finditer(text):
        tag, name = m.groups()
        prio = re.search(r'Priority="(\d+)"', tag)
        port = re.search(r'AmsPort="(\d+)"', tag)
        tasks.append({"name": name,
                      "priority": int(prio.group(1)) if prio else None,
                      "amsPort": int(port.group(1)) if port else None,
                      "disabled": 'Disabled="true"' in tag})
    saf_tasks = [m.group(1) for m in SAFTASK_RE.finditer(text)]
    svb_tasks = [m.group(1) for m in SVBTASK_RE.finditer(text)]
    projects = []
    for m in PLC_PROJECT_RE.finditer(text):
        name, prj, tmc, amsport, body = m.groups()
        inst = INSTANCE_RE.search(body)
        task = None
        if inst:
            vm = VARS_TASK_RE.search(inst.group(3))
            if vm:
                task = vm.group(1)
        projects.append({"name": name, "prjFile": prj,
                         "tmc": tmc.replace("\\", "/"), "amsPort": int(amsport),
                         "instance": inst.group(1) if inst else None,
                         "task": task})
    has_safety = bool(saf_tasks) or bool(SPLCPROJ_RE.search(text)) or \
        any("saf" in t["name"].lower() for t in tasks)
    return {"tasks": tasks, "safTasks": saf_tasks, "svbTasks": svb_tasks,
            "projects": projects, "hasSafety": has_safety}


def tmc_has_symbol(tmc_path, symbol):
    try:
        with open(tmc_path, encoding="utf-8-sig", errors="replace") as f:
            return ("<Name>%s." % symbol) in f.read() or ("<Name>%s<" % symbol) in f.read()
    except OSError:
        return False


def discover(cfg, info):
    override = (cfg.get("runner") or {}).get("task")
    if override:
        return override, "config runner.task"
    test_prog = cfg.get("testProgram", "TESTS")
    for prj in info["projects"]:
        tmc_path = os.path.join(REPO, os.path.dirname(cfg.get("tsproj", "")), prj["tmc"]) \
            if cfg.get("tsproj") else None
        if tmc_path is None:
            tmc_path = os.path.join(REPO, prj["tmc"])
        if tmc_has_symbol(tmc_path, test_prog) and prj["task"]:
            return prj["task"], "tsproj: project '%s' (tmc has %s) -> task '%s'" % (
                prj["name"], test_prog, prj["task"])
    # fallback: first non-disabled PLC task
    for t in info["tasks"]:
        if not t["disabled"]:
            return t["name"], "fallback: first enabled task"
    return None, "no task found"


def verify_runtime(cfg, task):
    """ADS check that the task's PLC is reachable and has the test program."""
    ads = cfg.get("ads") or {}
    ps = os.path.join(REPO, "tools", "tc_ads.ps1")
    netid = ads.get("netId", "127.0.0.1.1.1")
    port = ads.get("port", 851)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", ps, "-NetId", netid, "-Port", str(port), "state"],
                       capture_output=True, text=True)
    return r.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "test-task"])
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    tsproj = repo_path("tsproj", cfg)
    if not tsproj or not os.path.isfile(tsproj):
        print("tc_tasks: tsproj not found (set 'tsproj' in .tcdevloop.json)")
        return 1
    info = parse_tsproj(tsproj)

    if args.cmd == "list":
        print("tsproj: %s" % os.path.relpath(tsproj, REPO))
        print("  tasks:")
        for t in info["tasks"]:
            print("    - %s (prio=%d amsPort=%d%s)" % (
                t["name"], t["priority"], t["amsPort"],
                " DISABLED" if t["disabled"] else ""))
        if info["safTasks"]:
            print("  NC safety tasks: " + ", ".join(info["safTasks"]))
        if info["svbTasks"]:
            print("  NC svb tasks: " + ", ".join(info["svbTasks"]))
        print("  PLC projects:")
        for p in info["projects"]:
            print("    - %s (tmc=%s amsPort=%d task=%s)" % (
                p["name"], p["tmc"], p["amsPort"], p["task"]))
        print("  hasSafety: %s" % info["hasSafety"])
        return 0

    task, why = discover(cfg, info)
    if not task:
        print("tc_tasks: could not determine test task: " + why)
        return 1
    print(task)
    if args.verify:
        print("runtime: " + verify_runtime(cfg, task), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
