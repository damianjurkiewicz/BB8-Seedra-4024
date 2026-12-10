#!/usr/bin/env python3
"""Automated CLI environment setup and preflight verifier for TwinCAT 3.1.4024 repos.

Generic and config-driven (reads .tcdevloop.json via tc_common.load_config()).
Designed for both fresh developer PCs and CI/CD pipelines.

Usage:
  python tools/tc_setup.py                 # install/fix missing deps + verify
  python tools/tc_setup.py --check         # read-only preflight audit (CI mode)
  python tools/tc_setup.py --verify-build  # also run tc_run.py --fast at the end
  python tools/tc_setup.py --json          # machine-readable JSON summary
"""

import argparse
import glob
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import sysconfig

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tc_common import REPO, ensure_sim_junction, load_config, repo_path

VALIDATOR_GITHUB_ZIP = (
    "https://github.com/agenticcontrolio/twincat-validator-mcp/"
    "archive/refs/heads/main.zip"
)


def _ps(script, timeout=180):
    return subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _refresh_process_path():
    if os.name != "nt":
        return
    r = _ps(
        "$u = [Environment]::GetEnvironmentVariable('Path','User');"
        "$m = [Environment]::GetEnvironmentVariable('Path','Machine');"
        "Write-Output ($u + ';' + $m)"
    )
    if r.returncode == 0 and r.stdout.strip():
        os.environ["PATH"] = r.stdout.strip()


def _add_to_user_path(directory):
    if not directory or not os.path.isdir(directory):
        return False
    norm = os.path.normpath(directory)
    if os.name != "nt":
        return False
    ps_code = (
        f"$dir = '{norm}'; "
        "$u = [Environment]::GetEnvironmentVariable('Path','User'); "
        "$parts = @($u -split ';' | Where-Object { $_ -ne '' }); "
        "if ($parts -notcontains $dir) { "
        "  $parts += $dir; "
        "  [Environment]::SetEnvironmentVariable('Path', ($parts -join ';'), 'User'); "
        "  Write-Output 'ADDED' "
        "} else { Write-Output 'PRESENT' }"
    )
    r = _ps(ps_code)
    _refresh_process_path()
    return r.returncode == 0 and "ADDED" in r.stdout


def _find_git():
    exe = shutil.which("git")
    if exe:
        return exe
    candidates = [
        r"C:\Program Files\Git\cmd\git.exe",
        r"C:\Program Files (x86)\Git\cmd\git.exe",
    ]
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        gh_gits = sorted(
            glob.glob(os.path.join(local_app, "GitHubDesktop", "app-*", "resources", "app", "git", "cmd", "git.exe")),
            reverse=True,
        )
        candidates.extend(gh_gits)
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def _is_admin():
    if os.name != "nt":
        return False
    r = _ps(
        "([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent())"
        ".IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)"
    )
    return r.returncode == 0 and r.stdout.strip().lower() == "true"


def _user_scripts_dir():
    try:
        return sysconfig.get_path("scripts", "nt_user")
    except Exception:
        ver = f"Python{sys.version_info.major}{sys.version_info.minor}"
        return os.path.join(os.environ.get("APPDATA", ""), "Python", ver, "Scripts")


def check_or_install_git(install):
    git_exe = _find_git()
    if git_exe:
        git_dir = os.path.dirname(git_exe)
        in_path = shutil.which("git") is not None
        if not in_path and install:
            _add_to_user_path(git_dir)
            in_path = shutil.which("git") is not None
        if in_path:
            ver = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
            return ("PASS", f"{ver} ({git_exe})")
        return ("FAIL", f"Git found at {git_exe} but not in PATH (run without --check to add)")

    if not install:
        return ("FAIL", "git not found in PATH or standard locations")

    if shutil.which("winget") and _is_admin():
        r = subprocess.run(
            [
                "winget", "install", "--id", "Git.Git", "-e", "--source", "winget",
                "--accept-package-agreements", "--accept-source-agreements", "--silent",
            ],
            capture_output=True,
            text=True,
        )
        _refresh_process_path()
        git_exe = _find_git()
        if git_exe:
            _add_to_user_path(os.path.dirname(git_exe))
            return ("PASS", f"Installed Git via winget ({git_exe})")
        return ("FAIL", f"winget install Git.Git failed (rc={r.returncode})")

    return (
        "FAIL",
        "git not installed; run PowerShell as Admin and run 'winget install Git.Git' "
        "or install Git for Windows",
    )


def _has_fastmcp():
    try:
        from mcp.server.fastmcp import FastMCP  # noqa: F401
        return True
    except Exception:
        return False


def check_or_install_mcp_python(install):
    results = []
    # 1. mcp v1 package (mcp.server.fastmcp — mcp 2.x removed FastMCP)
    has_fastmcp = _has_fastmcp()
    if not has_fastmcp and install:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--user", "--upgrade", "mcp>=1.0.0,<2"],
            capture_output=True,
            text=True,
        )
        has_fastmcp = r.returncode == 0
        if not has_fastmcp:
            results.append(("FAIL", "pip-mcp", f"pip install 'mcp<2' failed: {r.stderr.strip()[-200:]}"))
        else:
            results.append(("PASS", "pip-mcp", "Installed Python package 'mcp<2' (FastMCP v1)"))
    elif has_fastmcp:
        results.append(("PASS", "pip-mcp", "Python package 'mcp<2' (FastMCP) available"))
    else:
        results.append(("FAIL", "pip-mcp", "Python package 'mcp.server.fastmcp' missing (pip install 'mcp>=1.0.0,<2')"))

    # 2. twincat-validator-mcp
    scripts_dir = _user_scripts_dir()
    val_exe = shutil.which("twincat-validator-mcp")
    if not val_exe:
        cand = os.path.join(scripts_dir, "twincat-validator-mcp.exe")
        if os.path.isfile(cand):
            val_exe = cand

    if not val_exe and install:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--user", VALIDATOR_GITHUB_ZIP],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            r = subprocess.run(
                [sys.executable, "-m", "pip", "install", "--user", "twincat-validator-mcp"],
                capture_output=True,
                text=True,
            )
        if r.returncode == 0:
            cand = os.path.join(scripts_dir, "twincat-validator-mcp.exe")
            val_exe = shutil.which("twincat-validator-mcp") or (cand if os.path.isfile(cand) else None)

    if val_exe:
        if shutil.which("twincat-validator-mcp") is None and install:
            _add_to_user_path(os.path.dirname(val_exe))
        if shutil.which("twincat-validator-mcp") is not None:
            results.append(("PASS", "twincat-validator-mcp", f"Available ({val_exe})"))
        else:
            results.append(("FAIL", "twincat-validator-mcp", f"Installed at {val_exe} but Scripts dir not in PATH"))
    else:
        results.append(("FAIL", "twincat-validator-mcp", "twincat-validator-mcp not installed"))

    return results


def check_local_mcp_scripts():
    results = []
    for name, rel in [("mcp-tc-project", "tools/tc_project_mcp.py"), ("mcp-spt-docs", "docs/mcp_server/server.py")]:
        full = os.path.join(REPO, rel)
        if not os.path.isfile(full):
            results.append(("WARN", name, f"Not present in repo ({rel})"))
            continue
        code = (
            f"import importlib.util, sys; "
            f"sys.path.insert(0, r'{os.path.dirname(full)}'); "
            f"spec = importlib.util.spec_from_file_location('_m', r'{full}'); "
            f"mod = importlib.util.module_from_spec(spec); "
            f"sys.modules['_m'] = mod; "
            f"spec.loader.exec_module(mod); "
            f"print('OK')"
        )
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        if r.returncode == 0 and "OK" in r.stdout:
            results.append(("PASS", name, f"Import OK ({rel})"))
        else:
            err = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["unknown error"]
            results.append(("FAIL", name, f"Import failed ({rel}): {err[0]}"))
    return results


def check_twincat():
    results = []
    tc_ok = os.path.isdir(r"C:\TwinCAT\3.1")
    results.append(("PASS" if tc_ok else "FAIL", "twincat-3.1", r"C:\TwinCAT\3.1" if tc_ok else r"C:\TwinCAT\3.1 missing"))

    r = _ps("(Get-Service TcSysSrv -ErrorAction SilentlyContinue).Status")
    svc = r.stdout.strip()
    if svc == "Running":
        results.append(("PASS", "tcsyssrv", "TcSysSrv service Running"))
    else:
        results.append(("WARN", "tcsyssrv", f"TcSysSrv status: {svc or 'not found'}"))

    r = _ps("[bool][Type]::GetTypeFromProgID('TcXaeShell.DTE.15.0')")
    dte_ok = r.returncode == 0 and r.stdout.strip().lower() == "true"
    results.append(("PASS" if dte_ok else "FAIL", "tcxaeshell-dte", "TcXaeShell.DTE.15.0 registered" if dte_ok else "TcXaeShell.DTE.15.0 not registered"))

    tcunit = r"C:\Program Files (x86)\TcUnit-Runner\LaunchTcUnit.bat"
    has_tcunit = os.path.isfile(tcunit)
    results.append(("PASS" if has_tcunit else "WARN", "tcunit-runner", tcunit if has_tcunit else "LaunchTcUnit.bat not found (optional for --fast, required for -u 2)"))

    return results


def check_or_generate_sln(cfg, install):
    sln = repo_path("solution", cfg)
    tsproj = repo_path("tsproj", cfg)
    if sln and os.path.isfile(sln):
        return ("PASS", f"Exists ({os.path.relpath(sln, REPO)})")
    if not tsproj or not os.path.isfile(tsproj):
        return ("FAIL", "Neither .sln nor .tsproj found in config/repo")
    if not sln:
        sln = os.path.splitext(tsproj)[0] + ".sln"
    if not install:
        return ("FAIL", f"Missing {os.path.relpath(sln, REPO)} (gitignored; run without --check to generate via XAE DTE)")

    sln_dir = os.path.dirname(sln)
    sln_name = os.path.splitext(os.path.basename(sln))[0]
    ps_gen = (
        "$ErrorActionPreference = 'Stop'; "
        "$t = [Type]::GetTypeFromProgID('TcXaeShell.DTE.15.0'); "
        "$dte = [Activator]::CreateInstance($t); "
        "$dte.SuppressUI = $true; $dte.MainWindow.Visible = $false; "
        "function Retry-Com([scriptblock]$sb) { "
        "  for ($i=1; $i -le 30; $i++) { try { return (& $sb) } catch { if ($i -eq 30) { throw }; Start-Sleep -Milliseconds 1000 } } "
        "}; "
        "try { "
        f"  Retry-Com {{ $dte.Solution.Create('{sln_dir}', '{sln_name}') }} | Out-Null; "
        f"  Retry-Com {{ $dte.Solution.AddFromFile('{tsproj}', $false) }} | Out-Null; "
        f"  Retry-Com {{ $dte.Solution.SaveAs('{sln}') }} | Out-Null; "
        "  Retry-Com { $dte.Solution.Close($false) } | Out-Null; "
        "} finally { try { $dte.Quit() } catch {} }"
    )
    r = _ps(ps_gen, timeout=120)
    if r.returncode == 0 and os.path.isfile(sln):
        return ("PASS", f"Generated {os.path.relpath(sln, REPO)} via TcXaeShell DTE")
    return ("FAIL", f"Failed to generate .sln: {(r.stderr or r.stdout).strip()[-200:]}")


def run_tool(name, args, timeout=240):
    r = subprocess.run([sys.executable] + args, cwd=REPO, capture_output=True, text=True, timeout=timeout)
    out = (r.stdout + "\n" + r.stderr).strip()
    last = out.splitlines()[-1] if out else ""
    if r.returncode == 0:
        return ("PASS", name, last or "OK")
    return ("FAIL", name, f"exit {r.returncode}: {last}")


def main():
    ap = argparse.ArgumentParser(description="Setup and verify TwinCAT 3.1.4024 dev/CI environment.")
    ap.add_argument("--check", action="store_true", help="Read-only preflight check (no installs or edits)")
    ap.add_argument("--verify-build", action="store_true", help="Also run tc_run.py --fast after setup")
    ap.add_argument("--json", action="store_true", help="Print JSON summary")
    args = ap.parse_args()

    install = not args.check
    _refresh_process_path()
    cfg = load_config()
    items = []

    items.append(("PASS", "python", f"{sys.version.split()[0]} ({sys.executable})"))
    st, msg = check_or_install_git(install)
    items.append((st, "git", msg))
    items.extend(check_or_install_mcp_python(install))
    items.extend(check_local_mcp_scripts())
    items.extend(check_twincat())

    st, msg = check_or_generate_sln(cfg, install)
    items.append((st, "solution", msg))

    ok_sim, msg_sim = ensure_sim_junction(cfg, create=install)
    items.append(("PASS" if ok_sim else "FAIL", "sim-junction", msg_sim))

    # Dev-loop tool checks (only if git is available for tc_guard)
    if shutil.which("git"):
        items.append(run_tool("tc_guard", [os.path.join(REPO, "tools", "tc_guard.py"), "check"]))
    else:
        items.append(("FAIL", "tc_guard", "Skipped (git not in PATH)"))

    if args.verify_build:
        if all(st != "FAIL" for st, _, _ in items):
            items.append(run_tool("tc_fastbuild", [os.path.join(REPO, "tools", "tc_run.py"), "--fast"], timeout=300))
        else:
            items.append(("FAIL", "tc_fastbuild", "Skipped due to earlier FAIL"))

    failed = [i for i in items if i[0] == "FAIL"]

    if args.json:
        print(json.dumps({
            "ok": len(failed) == 0,
            "mode": "check" if args.check else "install",
            "checks": [{"status": s, "name": n, "detail": d} for s, n, d in items],
        }, indent=2))
    else:
        for s, n, d in items:
            print(f"[{s:4s}] {n:22s} {d}")
        print()
        if failed:
            print(f"SETUP RESULT: FAIL ({len(failed)} issue(s))")
        else:
            print("SETUP RESULT: PASS (restart your terminal / agy session if PATH was updated)")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
