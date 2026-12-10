#!/usr/bin/env python3
"""Shared helpers for the tc dev-loop tools.

Config resolution order (first wins):
  1. <repo>/.tcdevloop.json  (per-project config)
  2. auto-detection: first *.sln / *.tsproj / *.plcproj in the repo,
     PLC dir = dir of the plcproj, tmc = <plcDir>/PLC.tmc next to it.
"""

import glob
import json
import os
import stat
import subprocess

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_NAME = ".tcdevloop.json"

DEFAULTS = {
    "baseRef": "origin/main",
    "testProgram": "TESTS",
    "runner": {"task": None, "amsNetId": "127.0.0.1.1.1", "timeoutMin": 2},
    "target": {"devOnly": False},
    "ads": {"netId": "127.0.0.1.1.1", "port": 851, "symbols": {}},
}


def _autodetect():
    cfg = {}
    slns = glob.glob(os.path.join(REPO, "*", "*.sln")) + \
           glob.glob(os.path.join(REPO, "*.sln"))
    if slns:
        cfg["solution"] = os.path.relpath(slns[0], REPO)
    tsprojs = glob.glob(os.path.join(REPO, "*", "*.tsproj"))
    if tsprojs:
        cfg["tsproj"] = os.path.relpath(tsprojs[0], REPO)
    plcprojs = glob.glob(os.path.join(REPO, "*", "PLC", "*.plcproj")) + \
               glob.glob(os.path.join(REPO, "*", "*", "*.plcproj"))
    if plcprojs:
        cfg["plcproj"] = os.path.relpath(plcprojs[0], REPO)
        cfg["plcDir"] = os.path.dirname(plcprojs[0])
        cfg["tmc"] = os.path.relpath(
            os.path.join(cfg["plcDir"], os.path.basename(plcprojs[0]).replace(".plcproj", ".tmc")), REPO)
    return cfg


def load_config():
    """Merged config: defaults <- autodetect <- .tcdevloop.json."""
    cfg = json.loads(json.dumps(DEFAULTS))  # deep copy
    cfg.update(_autodetect())
    path = os.path.join(REPO, CONFIG_NAME)
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    cfg["_configPath"] = path if os.path.isfile(path) else None
    return cfg


def repo_path(cfg_key, cfg):
    p = cfg.get(cfg_key)
    return os.path.join(REPO, p) if p else None


def git(*args):
    return subprocess.check_output(["git", "-C", REPO] + list(args),
                                   text=True, errors="replace")


def git_bytes(*args):
    return subprocess.check_output(["git", "-C", REPO] + list(args))


def _norm_win_path(p):
    if p.startswith("\\\\?\\"):
        p = p[4:]
    return os.path.normcase(os.path.normpath(os.path.abspath(p)))


def _is_reparse_point(path):
    try:
        st = os.lstat(path)
        return bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        return False


def ensure_sim_junction(cfg, create=True):
    """Ensure the PC-independent simulation directory junction points to <repo>/<repoDir>.

    Configured via .tcdevloop.json:
      "simulation": {"linkPath": "C:\\Users\\Public\\SeedraSim", "repoDir": "simulation"}

    Returns (ok: bool, message: str). No-op PASS when not configured or non-Windows.
    """
    sim = (cfg or {}).get("simulation") or {}
    link_path = sim.get("linkPath")
    repo_dir = sim.get("repoDir")
    if not link_path or not repo_dir or os.name != "nt":
        return True, "not configured"

    target = os.path.normpath(os.path.join(REPO, repo_dir))
    if not os.path.isdir(target):
        return False, f"simulation source dir missing: {target}"

    link_path = os.path.normpath(link_path)
    want = _norm_win_path(target)

    if os.path.lexists(link_path):
        if _is_reparse_point(link_path):
            try:
                cur = _norm_win_path(os.readlink(link_path))
            except OSError:
                cur = ""
            if cur == want:
                return True, f"{link_path} -> {target}"
            if not create:
                return False, f"{link_path} points to {cur}, expected {target}"
            os.rmdir(link_path)
        else:
            return False, f"{link_path} exists as a regular directory (refusing to overwrite)"
    elif not create:
        return False, f"{link_path} missing (expected junction -> {target})"

    parent = os.path.dirname(link_path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    r = subprocess.run(
        ["cmd", "/c", "mklink", "/J", link_path, target],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        err = (r.stderr or r.stdout).strip()
        return False, f"mklink /J failed: {err}"
    return True, f"created {link_path} -> {target}"
