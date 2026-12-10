---
name: tc-dev-loop
description: Load this skill when working in a TwinCAT 3.1.4024.x PLC project (IEC 61131-3 ST in .TcPOU/.TcIO/.TcDUT/.TcGVL XML files) that ships the generic dev-loop tools in tools/ with a .tcdevloop.json config at the repo root. Covers runtime diagnostics, hybrid HMI testing, crash triage, and Windows/XAE environment gotchas. Project-wide rules live in AGENTS.md; CLI flags live in tools/README.md.
---

# TwinCAT 4024 Dev-Loop Playbook & Diagnostics

Operational runbook for TwinCAT 3.1.4024.x projects using `tools/` + `.tcdevloop.json`.
- **Mandatory workflow, `.Tc*` file rules, DI/no-short-circuit rules, and Git policy:** see `AGENTS.md` (SSOT).
- **Tool inventory & CLI flags:** see `tools/README.md` and `python tools/<script>.py --help` (SSOT).
- **Bootstrapping a repo without `tools/`:** copy `tools/` and `tcdevloop.template.json` (in this skill dir) to `.tcdevloop.json`.

## 1. Runtime Diagnostics (ADS & Event Log)

- **Tasks:** `python tools/tc_tasks.py list` or `test-task [--verify]`.
- **Live symbols / retain (survives activations):**
  `python tools/tc_ads.py state | read <alias|sym> | batch-read ... | write <alias|sym> <val> [--type ...]`
  (aliases in `.tcdevloop.json -> ads.symbols`).
- **Live logs (Debug ring buffer + EventLogger history in one call):**
  `python tools/tc_ads.py logs --limit 30 [--source all|debug|events] [--json]`.
- **PackML transition matrix over ADS:** `python tools/tc_ads_matrix.py [--sim] [--path]`.
- **PLC page faults (`TcSysSrv` ID `20000` / `0xc0000005`):**
  `powershell -NoProfile -ExecutionPolicy Bypass -File tools/get_pagefaults.ps1 -Minutes 15`
  (offset shifts slightly between builds for the same crash site).

## 2. Automated vs. Hybrid Interactive Testing

- **Automated (headless):** TcUnit suites (`python tools/tc_run.py -u 2`) and ADS command injection (`tc_ads.py`, `tc_ads_matrix.py`) verify PackML logic and edge cases directly.
- **Hybrid interactive (User in HMI + Agent via ADS):** on a dev PC with `SimulationMode=TRUE` and `StartTargetvisu=false`, the user exercises `V_Main` live in TwinCAT XAE Integrated Visualization (exposing `.TcVIS` bindings, button gating, and real operator flows), while the agent inspects state and logs via `tc_ads.py state|read|logs` and iterates on fixes. XAE GUI designer warnings/errors are not exposed over ADS — ask the user to paste them when encountered.

## 3. Crash Triage Order

1. **Baseline first:** build and run `baseRef` (`main`) to rule out environment/config issues (most "crashes in my code" are `SimulationMode=FALSE` on a driveless PC or expired TwinCAT trial licenses).
2. **Check Event Log:** query `get_pagefaults.ps1` and recent `TcSysSrv` events (`Application` log) for license errors or `0xc0000005`.
3. **Bisect systematically:** disable `TcUnit.RUN()` -> narrow component registration via `tc_ads.py write registerMask <bits>` (if hooked) -> force `SimulationMode=TRUE`. Never debug a runtime crash blindly.

## 4. Windows & TwinCAT XAE Gotchas

- **NEVER `taskkill TcXaeShell.exe` mid-build:** an orphaned build lock wedges `TcSysSrv` (subsequent builds/activations hang; runner exits `17` at "remote manager"). Let fastbuild finish or restart TwinCAT (`TcSysSrv` / tray icon / reboot). On runner failure inspect `tcunit-auto.log.last`.
- **Stale XAE `_CompileInfo` cache on `.TcVIS`:** if `tc_visu.py check` passes and `--verify-visu` is clean, but XAE Designer still throws `Object reference not set` or `InvalidObjectGuidException`, run `tc_visu.py fix-guids --sync-xor <target>` or recreate the screen in XAE (rename to `*_old`, add new Visualization, copy elements, delete `*_old`, Rebuild).
- **File I/O safety:** never `open(path, 'wb')` before computing the full output (a late exception truncates the file to 0 bytes).
- **BOM preservation:** `write_file` strips UTF-8 BOM — run `python tools/tc_guard.py check --fix` after editing `.Tc*` files.
- **Paths & Git on Windows:** native `python.exe` requires `C:/...` paths (`/c/...` fails). `git-for-Windows` can segfault (`0xC0000005`) when `git show` runs in bash loops — use Python `subprocess` for bulk git extraction.
- **Large XML truncation:** `read_file` truncates around ~53 KB — always read/edit `.plcproj`, `.tsproj`, `.TcVIS`, `.tmc` via Python or `tools/`.
