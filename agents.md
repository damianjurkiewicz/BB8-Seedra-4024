# AGENTS.md — TwinCAT 3.1.4024.65 | SPT Framework | TcUnit

Always-loaded project rules. Single Source of Truth (SSOT) split:
- **This file (`AGENTS.md`)**: mandatory project rules, architecture, and Git policy.
- **`tools/README.md` & script `--help`**: CLI inventory, `.tcdevloop.json` schema, and exact static-check rules.
- **`.agents/skills/`**: on-demand domain guides (`tc-project-map`, `tc-dev-loop`, `tc-naming-conventions`, `tc-packml-statemachine`, `tc-spt-framework`, `tc-advanced-patterns`, `tc-datatypes-memory`, `tc-syntax-control-flow`, `tc-troubleshooting`).

## 0. Mandatory Workflow (`tools/`)

0. **Point zero (before any structural question or edit):** load `tc-project-map` and query the `tc-project` MCP (`project_overview` first, then `type_detail` / `relations` / `search_code` / `visu_*` / `system_overview`; CLI: `python tools/tc_map.py ...`). NEVER read raw `.Tc*` / `.TcVIS` / `.tsproj` / `PLC.tmc` / `.TcCD` XML wholesale into context.
1. **Edit code:** ST only inside `<![CDATA[ ... ]]>` of `.Tc*` files (see §4).
2. **Pre-build guard:** `python tools/tc_guard.py check` — must print `PASS` (`--fix` repairs BOM/CRLF).
3. **Inner coding loop:** `python tools/tc_run.py --fast` (~22 s compile-only + real-PLC audit; exit 1 on errors). Do NOT run the full pipeline on every edit.
   - **After editing any `.TcVIS` / `.TcVMO`:** run `python tools/tc_run.py --verify-visu` on a dev PC (`target.devOnly=true`) to verify live `VISU_TASK` startup (`PAGEFAULTS: none`, `AdsState=Run`).
4. **Pre-commit verification:** `python tools/tc_run.py -u 2` (always `-u 2`, never `-u 5`). Gate: runner exit `0` AND `tc_postbuild.py` `PASS` (`failures="0"`, 0 errors/crash markers/page faults). Refused when a safety task exists unless `target.devOnly=true`.
5. **After ANY runner / XAE activation:** run `git status`, restore stripped NC/IO links with `python tools/tc_links.py` (never hand-edit `.tsproj` links), and clean temp artifacts with `python tools/tc_guard.py clean`.
6. **`twincat-validator` policy:** use ONLY for OOP policy checks on new/changed files (`process_twincat_single`, `intent_profile="oop"`). Do NOT chase strict `blocking_count == 0` (false positives on inherited/library members). The quality gate is `tc_guard.py` + diff vs `baseRef`.

For runtime diagnostics, hybrid HMI testing, crash triage, and Windows/XAE gotchas, load the `tc-dev-loop` skill.

## 1. Environment & Project Identity

- **Target Platform:** Beckhoff TwinCAT 3.1 Build 4024.65 (`TcXaeShell.DTE.15.0`). Strictly forbid TwinCAT 4026+ syntax.
- **Solution / Tests:** `BB-Seedra-4024\BB-Seedra-4024.sln`; test runner `PROGRAM TESTS` (`TESTS.TcPOU`) calling `TcUnit.RUN();`.
- **PLC Tasks:** Auto-discover test task via `python tools/tc_tasks.py test-task` (never hardcode `"PlcTask"`). Project also has `SafetyTask`, `VISU_TASK` (kept enabled; `tc_run.py` restores it after `LaunchTcUnit`), NC `SafTask`/`SvbTask`, and a separate `SAFETY` `.splcProj`.
- **Simulation Hardware & Mode:** Virtual `Test Axis X/Y/Z/Q` and `Test NC-Channel*` mappings are managed by `tools/tc_links.py` / `tools/tc_sync_sim_axes.py`. Persistent `MAIN.Seedra.ConfigManager._bSimulationMode` defaults to `FALSE` (real PLC); on a driveless dev PC it MUST be `TRUE` (set once via HMI or `tc_ads.py write simMode true`) — `FALSE` without drives page-faults in `FB_Component_BasicAxis` init.

## 2. Language, Portability & Conventions

- **English only:** every variable, name, comment, log, alarm, branch, commit, and PR description must be in English.
- **PC-independent paths (strict):** NEVER hardcode user-specific or machine-specific paths (`C:\Users\<username>\...`, personal Documents, absolute repo checkouts) in PLC code, tests, scripts, or docs. Derive paths dynamically in scripts; in PLC simulation use neutral paths (`GVL_Paths`, e.g. `C:\Users\Public\SeedraSim\...`) backed by the repo-relative junction in `.tcdevloop.json` (`simulation.linkPath` -> `simulation.repoDir`).
- **Scope & Separation:** no GVLs except justified IO / Safety / HMI; everything else via DI. Always keep an `ST_` struct layer between internal logic and HMI.
- **Naming:** follow the `tc-naming-conventions` skill (`FB_`/`I_`, `b`/`n`/`f`/`st`, `PascalCase` methods/properties).
- **Empty FB body (SPT convention):** `FUNCTION_BLOCK` implementation bodies must be EMPTY. All behavior lives in `METHOD`s (`MAIN` -> `Seedra.CyclicLogic()` -> `SUPER^.CyclicLogic()` -> `HMICommunication()`/`HMIPermissions()`; helpers expose methods like `CommandArbiter.Arbitrate(...)`). Legacy exception: `FB_FileCopy` (do not extend). `PROGRAM` bodies (`MAIN`/`TESTS`) invoke FBs/methods directly.

## 3. Knowledge Base Lookup (Mandatory Before Coding)

1. **SPT Framework:** inspect existing repo modules first, then query the `spt-docs` MCP (`lookup_symbol`, `search_docs`, `list_pages`, `get_doc`; static index: `docs/llms.txt`).
2. **Beckhoff System Libraries (`Tc2_*`, `Tc3_*`, NCI):** query the `beckhoff-infosys` MCP (`infosys_search`, `infosys_search_symbols`, `infosys_get_page`) to verify exact signatures and types.

## 4. `.Tc*` File & XML Integrity Rules

- **New files:** ALWAYS generate via `twincat-validator` MCP `generate_skeleton` (never freehand XML), then register via `python tools/tc_register.py <path>`.
- **Existing files:** edit ONLY inside `<![CDATA[ ... ]]>`. Never alter, duplicate, or remove existing `Id="{...}"` GUIDs.
- **Large XML files:** NEVER use `read_file` on `.tmc`, `.TcVIS`, `.plcproj`, or `.tsproj` (truncation at ~53 KB). Use `tools/tc_map.py`, `tools/tc_tmc.py`, `tools/tc_visu.py`, `tools/tc_links.py`, or Python scripts.
- **Format (enforced by `tc_guard.py`):** UTF-8 BOM, CRLF, valid XML ending in `</TcPlcObject>`, valid UUID format on every `Id="{...}"`.
- **`.TcIO` rules (4024.65):** use unqualified type names (`I_BasicAxis`, not `SPT_Motion_Control.I_BasicAxis`). Interface methods must NOT return interface types (compiler NullRef) — use get-only properties.
- **Component registration via interface:** use `IF __QUERYINTERFACE(ipAxis, ipComponent) THEN RegisterComponent(ipComponent); END_IF` with local `ipComponent : I_ComponentBase;`.

## 5. Architecture, DI & PackML Rules (Strict)

- **Interface-based DI ONLY:** inject dependencies via `I_...` interfaces (`FB_init` or init methods/properties).
- **No short-circuiting in TwinCAT:** `AND`/`OR` evaluates both sides — `IF ip <> 0 AND ip.Method() THEN` causes a `0xc0000005` page fault when `ip = 0`. ALWAYS nest the null check in a separate `IF ip <> 0 THEN ... END_IF`.
- **FORBIDDEN — No Pointers or References:** no `POINTER TO`, `ADR()`, `^` dereferencing, or `REFERENCE TO` (`REF=`) in application logic, components, or modules (`THIS^` / `SUPER^` allowed).
- **State -> HMI permissions SSOT:** `FB_CommandArbiter.IsAllowed` drives `HMIPermissions`, command dispatch (`Arbitrate`), and HMI `bDisable*Button` flags. Do not duplicate this map. Unlike Beckhoff's `VFFS Demo`, HMI control is ALLOWED in `Execute` so operator `Stop`/`Abort`/`Hold`/`Suspend` always work.
- **PackML:** see `tc-packml-statemachine` and `tc-spt-framework` skills. Power-up state is `Aborted(9)`; commands come from HMI via `ChangeState(...)`.

## 6. HMI & `.TcVIS` Policy

- Keep `Visualization Manager.TargetVisualization` **included in build** (never `ExcludeFromBuild=true`), keep `VISU_TASK.TcTTO` / `VisuSymbols` registered in `PLC.plcproj`, and keep `VISU_TASK` enabled in `.tsproj`.
- On dev PCs without a TargetVisu panel, keep `<v n="StartTargetvisu">false</v>` in `Visualization Manager.TcVMO` (managed by `tools/tc_target_mode.py`) so XAE Integrated Visualization works while every build compiles all `.TcVIS` files.
- All static `.TcVIS` / `.TcVMO` integrity rules (GUIDs, Dialog `VisuUsageType=1` `FbMethods`, frame `iCount` / `VAR_IN_OUT` parity, dynamic bindings, `DataArrayType`, symbols) are enforced by `tools/tc_visu.py check` (invoked by `tc_guard.py`; see `python tools/tc_visu.py --help` for the authoritative rule list).

## 7. TcUnit Testing Rules

- Suites `EXTENDS TcUnit.FB_TestSuite` and are instantiated in `PROGRAM TESTS` (`TESTS.TcPOU`).
- Every `TEST('...')` MUST call `TEST_FINISHED()` (otherwise the runner hangs until timeout).
- `AssertEquals` takes variables only, not literals — use `AssertTrue(Condition := expr, Message := '...')`.
- Filesystem tests must use portable constants (`GVL_Paths.SIM_HARD_DISK_DIR` / `SIM_HARD_DISK2_DIR`).

## 8. Git & GitHub CLI Workflow

1. **Branch isolation:** never commit directly to `main`/`master`. Branch `git checkout -b ai/<short-task-name>`.
2. **Chained branches:** extending unmerged `ai/X` -> branch `ai/X-Y` from `ai/X` (max 3 segments `ai/X-Y-Z`; then rebase/squash). Forbidden names: `branch2`, `-fix`, `-final`, `-v2`, `tmp-*`. Never reuse a merged branch name. Stack PRs: `ai/X-Y` -> `ai/X` -> `main`.
3. **Clean commits:** run `python tools/tc_guard.py clean` before `git add -A`. Never stage `_CompileInfo`, `_Boot`, `*.bak`, `*.bisectbak`, `*.tpzip`, `TcUnit_xUnit_results.xml`, `tcunit-*.log`, `.tmpdiff/`.
4. **Push & PR:** only after `python tools/tc_run.py -u 2` passes (exit `0` + postbuild `PASS`):
   - Include commit footer:
     ```bash
     git commit -m "<message>"

     Generated by Mistral Vibe.
     Co-Authored-By: Mistral Vibe <vibe@mistral.ai>
     ```
   - `git push -u origin HEAD`
   - `gh pr create --title "<concise summary>" --body-file <file>` (avoid backticks in `--body "..."`).
   - Report the PR link to the user.

## 9. Output Formatting Rules (Strict)

- NEVER use Markdown tables (`| col | col |`) — use nested bullet points with **bold** keys instead.
- NEVER draw wide ASCII box diagrams (`┌─┐`, `├─`, `└─`) — use indented lists or linear chains (`A -> B -> C`).
- Keep code blocks narrow (max 80 chars) and use real line breaks, never literal `\n`.
- Put complex architecture diagrams as Mermaid in a file (e.g. `architecture-draft.md`) and keep chat concise.
