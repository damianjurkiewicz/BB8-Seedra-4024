#!/usr/bin/env python3
"""One-command TwinCAT dev loop.

  python tools/tc_run.py                      # guard -> links -> full TcUnit run -> postbuild
  python tools/tc_run.py --fast               # guard -> links -> compile-only (no PLC restart)
  python tools/tc_run.py --fast --check-visu  # fastbuild with TargetVisualization temporarily included
  python tools/tc_run.py --verify-visu        # guard -> links -> build + activate with VISU_TASK -> ADS Run + pagefault check
  python tools/tc_run.py -u 2                 # full run with 2 min TcUnit timeout (default)
  python tools/tc_run.py --check-only         # guard + links check only, no build

The full run uses LaunchTcUnit.bat (DTE + TwinCAT restart + activation,
~3-4 min fixed overhead). --fast uses tc_fastbuild.ps1 (DTE compile only,
tens of seconds) for the inner coding loop; --verify-visu activates the live
configuration with VISU_TASK enabled (closing LaunchTcUnit's blind spot on
VISU_TASK runtime crashes); use the full run before commit.
"""

import argparse
from contextlib import contextmanager
from datetime import datetime
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, ensure_sim_junction, load_config, repo_path

TOOLS = os.path.join(REPO, "tools")
PY = sys.executable
RUNNER = r"C:\Program Files (x86)\TcUnit-Runner\LaunchTcUnit.bat"
LOG = os.path.join(REPO, "tcunit-auto.log")

TARGET_VISU_EXCL_RE = re.compile(
    r'(<SubObject\s+Include="[^"]*TargetVisualization[^"]*"[^>]*>.*?'
    r'<ExcludeFromBuild>)\s*true\s*(</ExcludeFromBuild>.*?</SubObject>)',
    re.S | re.I,
)

# Temporary VISU_TASK.TcTTO used only during --check-visu when the project
# keeps TargetVisualization excluded (so VISU_TASK.TcTTO is absent on disk).
TEMP_VISU_TASK_TCTTO = """\ufeff<?xml version="1.0" encoding="utf-8"?>
<TcPlcObject Version="1.1.0.1" ProductVersion="3.1.4024.15">
  <Task Name="VISU_TASK" Id="{7b2f8d4e-1c3a-4e9b-8f0d-6a5c4e3b2a10}">
    <!--CycleTime in micro seconds.-->
    <CycleTime>200000</CycleTime>
    <Priority>30</Priority>
    <PouCall>
      <Name>VisuElems.VISU_PRG</Name>
    </PouCall>
    <TaskFBGuid>{7b2f8d4e-1c3a-4e9b-8f0d-6a5c4e3b2a11}</TaskFBGuid>
    <Fb_init>{7b2f8d4e-1c3a-4e9b-8f0d-6a5c4e3b2a12}</Fb_init>
    <Fb_exit>{7b2f8d4e-1c3a-4e9b-8f0d-6a5c4e3b2a13}</Fb_exit>
    <CycleUpdate>{7b2f8d4e-1c3a-4e9b-8f0d-6a5c4e3b2a14}</CycleUpdate>
    <PostCycleUpdate>{7b2f8d4e-1c3a-4e9b-8f0d-6a5c4e3b2a15}</PostCycleUpdate>
  </Task>
</TcPlcObject>""".replace("\n", "\r\n")


@contextmanager
def temporary_include_target_visu(plc_proj):
    """Temporarily flip TargetVisualization ExcludeFromBuild=true -> false in
    PLC.plcproj (and provide a temporary VISU_TASK.TcTTO calling
    VisuElems.VISU_PRG when absent) for compile-time .TcVIS validation, and
    ALWAYS restore the exact original files afterwards so dev-PC interactive
    XAE HMI stays working."""
    if not plc_proj or not os.path.isfile(plc_proj):
        yield False
        return
    orig_bytes = open(plc_proj, "rb").read()
    text = orig_bytes.decode("utf-8-sig")
    new_text, count = TARGET_VISU_EXCL_RE.subn(r"\1false\2", text, count=1)
    if count == 0:
        yield False
        return

    plc_dir = os.path.dirname(plc_proj)
    visu_task_path = os.path.join(plc_dir, "VISU_TASK.TcTTO")
    created_visu_task = False
    if not os.path.isfile(visu_task_path) and "VISU_TASK.TcTTO" not in new_text:
        m_cmp = re.search(r'(<ItemGroup>\s*<Compile\b)', new_text)
        if m_cmp:
            entry = (
                '<ItemGroup>\r\n'
                '    <Compile Include="VISU_TASK.TcTTO">\r\n'
                '      <SubType>Code</SubType>\r\n'
                '    </Compile>\r\n'
                '    <Compile'
            )
            new_text = new_text[:m_cmp.start()] + entry + new_text[m_cmp.end():]
            with open(visu_task_path, "wb") as f:
                f.write(TEMP_VISU_TASK_TCTTO.encode("utf-8"))
            created_visu_task = True

    has_bom = orig_bytes[:3] == b"\xef\xbb\xbf"
    new_bytes = new_text.encode("utf-8")
    if has_bom:
        new_bytes = b"\xef\xbb\xbf" + new_bytes
    print("CHECK-VISU: temporarily enabling TargetVisualization%s in %s for compile check"
          % (" + VISU_TASK.TcTTO" if created_visu_task else "",
             os.path.relpath(plc_proj, REPO)))
    with open(plc_proj, "wb") as f:
        f.write(new_bytes)
    try:
        yield True
    finally:
        with open(plc_proj, "wb") as f:
            f.write(orig_bytes)
        if created_visu_task and os.path.isfile(visu_task_path):
            os.remove(visu_task_path)
        print("CHECK-VISU: restored original %s (TargetVisualization ExcludeFromBuild=true)"
              % os.path.relpath(plc_proj, REPO))


@contextmanager
def preserve_enabled_tasks(tsproj_path):
    """LaunchTcUnit disables every PLC task except the test task (e.g. it flips
    VISU_TASK to Disabled="true" AutoStart="false" in .tsproj). Snapshot all
    enabled <Task> opening tags before the runner runs and restore any that the
    runner disabled afterwards."""
    if not tsproj_path or not os.path.isfile(tsproj_path):
        yield
        return
    task_pat = re.compile(r'(<Task\b[^>]*>)(\s*<Name>([^<]+)</Name>)')
    orig_txt = open(tsproj_path, encoding="utf-8-sig", errors="replace").read()
    enabled_tags = {}
    for m in task_pat.finditer(orig_txt):
        open_tag, _tail, name = m.groups()
        if 'Disabled="true"' not in open_tag:
            enabled_tags[name] = open_tag
    try:
        yield
    finally:
        if enabled_tags and os.path.isfile(tsproj_path):
            raw = open(tsproj_path, "rb").read()
            has_bom = raw[:3] == b"\xef\xbb\xbf"
            cur_txt = raw.decode("utf-8-sig", errors="replace")
            restored = []

            def _restore(m):
                open_tag, tail, name = m.groups()
                if name in enabled_tags and (
                    'Disabled="true"' in open_tag or 'AutoStart="false"' in open_tag
                ):
                    restored.append(name)
                    return enabled_tags[name] + tail
                return m.group(0)

            new_txt = task_pat.sub(_restore, cur_txt)
            if restored:
                out_bytes = new_txt.encode("utf-8")
                if has_bom:
                    out_bytes = b"\xef\xbb\xbf" + out_bytes
                with open(tsproj_path, "wb") as f:
                    f.write(out_bytes)
                print("tc_run: restored enabled state in %s for task(s): %s"
                      % (os.path.relpath(tsproj_path, REPO), ", ".join(restored)))


def run(cmd, **kw):
    print("+ " + " ".join(cmd))
    return subprocess.run(cmd, cwd=REPO, **kw)


def discover_task(cfg):
    """Test task name: config override, else tsproj discovery. Never hardcoded."""
    r = subprocess.run([PY, os.path.join(TOOLS, "tc_tasks.py"), "test-task"],
                       cwd=REPO, capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip():
        return r.stdout.strip().splitlines()[-1], r.stderr.strip()
    return None, (r.stdout + r.stderr).strip()


def safety_guard(cfg, fast):
    """Refuse a full runner run on a target that has a safety task, unless the
    project config explicitly marks the target as dev-only (PC simulation)."""
    tsproj = repo_path("tsproj", cfg)
    r = subprocess.run([PY, os.path.join(TOOLS, "tc_tasks.py"), "list"],
                       cwd=REPO, capture_output=True, text=True)
    has_safety = "hasSafety: True" in r.stdout
    dev_only = (cfg.get("target") or {}).get("devOnly", False)
    if has_safety and not dev_only and not fast:
        print("SAFETY GUARD: tsproj declares a safety task and target.devOnly is "
              "not true -> refusing full LaunchTcUnit run (the runner disables "
              "all tasks except the test task). Use --fast for compile checks, "
              "or set target.devOnly=true in .tcdevloop.json for a dev PC target.")
        return False
    if has_safety:
        print("SAFETY GUARD: safety task present; target.devOnly=true "
              "(dev/simulation PC) -> full run allowed.")
    return True


def main():
    cfg = load_config()
    base = cfg.get("baseRef", "origin/main")
    runner_cfg = cfg.get("runner") or {}
    netid = runner_cfg.get("amsNetId", "127.0.0.1.1.1")

    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--check-visu", action="store_true",
                    help="temporarily set TargetVisualization ExcludeFromBuild=false "
                         "during --fast compile check, then restore PLC.plcproj")
    ap.add_argument("--verify-visu", action="store_true",
                    help="build + ActivateConfiguration + StartRestartTwinCAT with "
                         "VISU_TASK enabled, verify AdsState=Run and 0 page faults")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--base", default=None)
    ap.add_argument("-u", type=int, default=None, help="TcUnit timeout minutes")
    ap.add_argument("--no-clean", action="store_true")
    args = ap.parse_args()
    base = args.base or base
    timeout_min = args.u if args.u is not None else runner_cfg.get("timeoutMin", 2)
    if args.check_visu and not args.fast and not args.check_only and not args.verify_visu:
        args.fast = True

    print("== 1/5 tc_guard check (files digestible for runtime) ==")
    r = run([PY, os.path.join(TOOLS, "tc_guard.py"), "check", "--base", base])
    if r.returncode != 0:
        print("GUARD FAILED - fix files first (see above). Aborting.")
        return 1

    print("== 2/6 tc_links (tsproj NC/IO mappings) ==")
    r = run([PY, os.path.join(TOOLS, "tc_links.py")])
    if r.returncode != 0:
        return 1

    print("== 3/6 tc_sync_sim_axes (sync virtual Test Axes from real Axes) ==")
    sync_cmd = [PY, os.path.join(TOOLS, "tc_sync_sim_axes.py")]
    if args.check_only:
        sync_cmd.append("--check")
    r = run(sync_cmd)
    if r.returncode != 0:
        return 1

    print("== 4/6 tc_plc_audit (real-PLC hardware/link integrity vs baseline) ==")
    r = run([PY, os.path.join(TOOLS, "tc_plc_audit.py")])
    if r.returncode != 0:
        print("PLC AUDIT FAILED - real-PLC hardware/link regression detected. Aborting.")
        return 1

    ok_sim, msg_sim = ensure_sim_junction(cfg, create=not args.check_only)
    print(f"sim_junction: {msg_sim}")
    if not ok_sim:
        print("SIM JUNCTION FAILED - see above. Aborting.")
        return 1

    if args.check_only:
        print("CHECK-ONLY: all good, no build started.")
        return 0

    if args.verify_visu:
        if not safety_guard(cfg, fast=False):
            return 1
        print("== 4/5 VERIFY-VISU (build + activate with VISU_TASK + pagefault/ADS check) ==")
        r = run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-File", os.path.join(TOOLS, "tc_visu_activate.ps1")])
        print("== 5/5 tc_links restore (post-activation tsproj NC/IO mappings) ==")
        r_links = run([PY, os.path.join(TOOLS, "tc_links.py")])
        print("VERIFY-VISU exit: %d" % r.returncode)
        return r.returncode if r.returncode != 0 else r_links.returncode

    if args.fast:
        print("== 4/5 FASTBUILD (compile only, no TwinCAT restart) ==")
        plc_proj = repo_path("plcproj", cfg)
        if args.check_visu:
            with temporary_include_target_visu(plc_proj):
                r = run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                         "-File", os.path.join(TOOLS, "tc_fastbuild.ps1")])
        else:
            r = run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                     "-File", os.path.join(TOOLS, "tc_fastbuild.ps1")])
        print("FASTBUILD exit: %d" % r.returncode)
        return r.returncode

    task, why = discover_task(cfg)
    if not task:
        print("tc_run: cannot determine test task: " + why)
        return 1
    print("test task: %s (%s)" % (task, why))
    if not safety_guard(cfg, fast=False):
        return 1

    print("== 4/5 LaunchTcUnit (full: build + activate + run tests) ==")
    run_start = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    tsproj = repo_path("tsproj", cfg)
    with preserve_enabled_tasks(tsproj):
        with open(LOG, "w") as f:
            r = subprocess.run([RUNNER, "-t", task, "-a", netid,
                                "-u", str(timeout_min)], cwd=REPO, stdout=f,
                               stderr=subprocess.STDOUT)
    print("== 5/5 postbuild analysis ==")
    r2 = run([PY, os.path.join(TOOLS, "tc_postbuild.py"), "--log", LOG,
              "--runner-exit", str(r.returncode), "--since", run_start]
             + ([] if args.no_clean else ["--clean"]))
    print("RUNNER exit: %d, POSTBUILD exit: %d" % (r.returncode, r2.returncode))
    return r.returncode if r.returncode != 0 else r2.returncode


if __name__ == "__main__":
    sys.exit(main())
