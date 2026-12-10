# TwinCAT Dev-Loop Tools (`tools/`)

Generic, config-driven CLI scripts for TwinCAT 3.1.4024 repositories. Project-specific paths, tasks, ADS aliases, and safety flags live in `.tcdevloop.json` at the repo root (`tc_common.py` auto-detects `.sln` / `.tsproj` / `.plcproj` / `PLC.tmc` when absent).

**Requires:** Python 3 (stdlib only) and PowerShell. Run from anywhere; paths resolve relative to repo root. For detailed flags and check rules of any script, run `python tools/<script>.py --help` (SSOT).

## Configuration (`.tcdevloop.json`)

- **`solution`, `tsproj`, `plcDir`, `plcproj`, `tmc`, `xunit`:** project paths relative to repo root.
- **`baseRef`:** git ref for `tc_guard.py check` diff checks.
- **`testProgram`:** PLC program name (e.g. `TESTS`) used to auto-discover the test task.
- **`runner`:** `task` (`null` = auto-discover), `amsNetId`, `timeoutMin`.
- **`target.devOnly`:** `true` only on dev/simulation PCs (allows full runner when a safety task exists; keep `false` on real PLCs).
- **`targetModes`:** PC vs PLC switch definitions for `tc_target_mode.py`.
- **`simulation`:** `linkPath` -> `repoDir` junction maintained by `tc_setup.py` / `tc_run.py`.
- **`ads` / `logging`:** live ADS `netId`, `port`, symbol aliases/types, and debug/event logger diagnostics.
- **`plcAudit`:** golden `baselineRef`, `safetyDir`, `mainPou`, `simModeDefault`, and `linkRemaps` for `tc_plc_audit.py`.

## Build, Guard & Target Orchestration

- **`tc_run.py [--fast] [--check-visu] [--verify-visu] [-u MIN] [--check-only]`:** main dev-loop runner (`--fast` compile-only ~22 s; `--verify-visu` live `VISU_TASK` activation + pagefault/ADS check; `-u 2` full TcUnit suite + postbuild, auto-restoring enabled tasks like `VISU_TASK`; `--check-only` static checks only).
- **`tc_setup.py [--check] [--verify-build] [--json]` (`tc_setup.ps1`):** on-demand fresh-PC / CI bootstrapper (verifies/installs Git, `mcp<2`, `twincat-validator-mcp`, User `PATH`, local MCP imports, TwinCAT/DTE/`TcUnit-Runner`, generates gitignored `.sln`, creates simulation junction, runs `tc_guard.py`).
- **`tc_target_mode.py [toggle|status|pc|plc] [--dry-run] [--no-netid] [--netid ID]` (`Switch_PC_PLC.bat`):** manual-only switcher between dev PC (simulation/tests) and real PLC.
- **`tc_guard.py check [--base REF] [--fix]` / `clean`:** static integrity gate across `.Tc*` and `.TcVIS`/`.TcVMO` (BOM/CRLF/XML/GUIDs, `.plcproj` registration, diff policy, `TEST_FINISHED`, plus `tc_visu.check_all()`). `clean` removes temp runner/build artifacts.
- **`tc_register.py <file.Tc*> [...] [--check]`:** idempotently registers new `.TcPOU`/`.TcIO`/`.TcDUT`/`.TcGVL`/`.TcVIS` files in `.plcproj`.
- **`tc_links.py [--check]`:** restores `.tsproj` NC/IO `<Link>` mappings stripped by XAE on activation (filtered by symbols present in current `PLC.tmc`).
- **`tc_sync_sim_axes.py [--check]`:** keeps virtual `Test Axis X/Y/Z/Q` NC parameters synced with real axes in `.tsproj`.
- **`tc_plc_audit.py [--baseline REF] [--json]`:** verifies real-PLC hardware topology, `SAFETY/` parity, baseline IO/NC links, and `SimulationMode` default against `plcAudit.baselineRef`.
- **`tc_tasks.py list | test-task [--verify]`:** inspects `.tsproj` tasks/safety presence and auto-discovers the TcUnit test task.
- **`tc_postbuild.py --log <file> [--xml PATH] [--minutes N]`:** validates runner exit code, compiler errors, crash markers, xUnit failures, links, log spam, and page faults.

## Read-Only Project, HMI & Symbol Inspectors

- **`tc_map.py overview | type <N> | relations <N> | search <pat> | visu [N] | system [--json]`:** plain-text static project map parsed from ST CDATA (no raw XML noise; libraries stay opaque leaves).
- **`tc_project_mcp.py`:** `tc-project` stdio MCP server wrapping `tc_map.py` (rebuilds index per call).
- **`tc_visu.py list | inspect <visu> | grep <pat> | check | fix-guids [--dry-run] [--include-elements] [--sync-xor] [TARGET ...]`:** `.TcVIS`/`.TcVMO` inspector, static integrity checker, and TwinCAT 3.1.4024.65 GUID/Dialog-method repair tool (see `tc_visu.py --help` for the full rule list).
- **`tc_tmc.py symbols | types | events [pattern] [--tmc PATH] [--json]`:** read-only runtime symbol/datatype/event inspector for `PLC.tmc`.

## Runtime Diagnostics & PowerShell Helpers

- **`tc_ads.py state | read | batch-read | write | logs [args]`:** live ADS symbol access and combined Debug + EventLogger log reader (wraps `tc_ads.ps1` + `TwinCAT.Ads.dll`).
- **`tc_ads_matrix.py [--sim] [--scenario N] [--path] [--commands ...]`:** drives PackML commands over ADS and prints the `(state x command)` transition matrix.
- **`tc_fastbuild.ps1` / `tc_visu_activate.ps1` / `get_pagefaults.ps1`:** DTE compile-only build, live `VISU_TASK` activation smoke check, and Windows Event Log `TcSysSrv` ID `20000` page-fault query.
- **`tc_common.py` / `tc_ads.ps1`:** shared config loader, simulation junction helper, and ADS PowerShell backend.
