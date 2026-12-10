# Architecture & Refactor Prompt — G-Code File Services, USB Flash/Staging, and Recipe Taxonomy

## 1. Objective

Refactor file/USB handling (`POUs/WriteRead/`) and the recipe subsystem (`POUs/Builder/`, `FB_Machine`, `FB_GantryXYZ`, `FB_Exec_Spindle_GCodeXYZ`) in TwinCAT 3.1.4024.65 (SPT Framework + TcUnit) to:
- Standardize asynchronous file operations (`FB_FileCopy`, new `FB_GCodeFileWriter`, `FB_UsbGCodeLoader`, new `FB_GCodeStagingManager`) as lightweight SPT cyclic services (`EXTENDS FB_CyclicFB`, empty FB body, interface-based DI, `Busy`/`Done`/`Error`/`ErrorID`, `Abort`).
- Extract `WriteGCodeFile` and its 600-line G-Code buffer (`~153 KB x 18 = ~2.75 MB`) out of `FB_RecipeBase` into a single shared `FB_GCodeFileWriter` service injected via `I_GCodeFileWriter`.
- Extract USB flashing (`\Hard Disk2\vrg_flash\` -> `\Hard Disk\GCode\`) completely out of recipes (`FB_NCIMeina2_SampleBox`, `FB_NCICimasa_SampleBox`) into an explicit, on-demand operation in `FB_GCodeStagingManager` triggered from HMI (`ST_UsbGcodeLoader_HMI.bBtnFlash`), so production `Start` for local NC recipes always reads a stable local file.
- Fix the broken `R_TRIG` bug in `FB_FileCopy` and enable real file copy/cleanup/flash execution in `SimulationMode = TRUE` against `GVL_Paths.SIM_HARD_DISK_DIR` / `SIM_HARD_DISK2_DIR`.
- Separate recipe execution planning (`ST_ExecutionPlan`), G-Code file source metadata (`ST_GCodeFileSpec`), footprint validation policy (`RequiresFootprintValidation`), and runtime resolved NC path (`ResolvedGCodePath`, isolated from persistent `ST_RecipeBuilder_Config`).
- Support 4 clear recipe archetypes (PTP, FeedTable, Static/External G-Code, Parametric/Hybrid G-Code) with fixed executor stage order in `FB_GantryXYZ.Execute` and strictly **zero nesting (`MaxCopies <= 1`) whenever G-Code is active**.

## 2. Technical Context from Repository

- **Target:** TwinCAT 3.1.4024.65 (`BB-Seedra-4024/BB-Seedra-4024.sln`), SPT Framework, TcUnit.
- **Unmodified constraint:** `BB-Seedra-4024/PLC/POUs/WriteRead/FB_PersistentDataManager.TcPOU` must NOT be modified (`_bSimulationMode` default `FALSE` is audited by `tools/tc_run.py`).
- **Paths GVL:** `BB-Seedra-4024/PLC/GVLs/GVL_Paths.TcGVL` (`REAL_HARD_DISK_DIR`, `REAL_HARD_DISK2_DIR`, `SIM_HARD_DISK_DIR`, `SIM_HARD_DISK2_DIR`, `USB_SCAN_PATTERN`, `ACTIVE_GCODE_FILE`; add `USB_FLASH_SUBDIR := 'vrg_flash\'` and `LOCAL_GCODE_SUBDIR := 'GCode\'`).
- **Existing files to refactor:**
  - `BB-Seedra-4024/PLC/POUs/WriteRead/FB_FileCopy.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/WriteRead/FB_UsbGCodeLoader.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/WriteRead/ST_UsbGcodeLoader_HMI.TcDUT`
  - `BB-Seedra-4024/PLC/POUs/Builder/E_ExecutionRoute.TcDUT`
  - `BB-Seedra-4024/PLC/POUs/Builder/I_RecipeBuilder.TcIO`
  - `BB-Seedra-4024/PLC/POUs/Builder/FB_RecipeBase.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/Builder/FB_RecipeFactory.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/Builder/Recipes/FB_GCodeUSB.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/Builder/Recipes/FB_NCIMeina2_2000x1000.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/Builder/Recipes/FB_NCIMeina2_SampleBox.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/Builder/Recipes/FB_NCICimasa_SampleBox.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/Builder/Recipes/FB_NCITest.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/Builder/Recipes/FB_NCIMeina2_500x500.TcPOU` (fix `ExecutionRoute` from `ePTP` to `eFeedTable`)
  - `BB-Seedra-4024/PLC/POUs/Machine/FB_Machine.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/GantryXYZ/FB_GantryXYZ.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/Executor/FB_Exec_Spindle_GCodeXYZ.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/TESTS/FB_RecipeFactory_Test.TcPOU`
  - `BB-Seedra-4024/PLC/POUs/TESTS.TcPOU`
- **HMI bindings to preserve:**
  - `V_GCode.TcVIS` binds `HMI_Loader.iSelectedFile` and `HMI_Loader.aFileList` via `MAIN.Seedra.HMI_Loader : ST_UsbGcodeLoader_HMI`.
  - Keep existing fields of `ST_UsbGcodeLoader_HMI` and `ST_RecipeBuilder_Config` binary-compatible; append new flash fields to `ST_UsbGcodeLoader_HMI`.

## 3. Agreed Architecture & Design Decisions (Approach B)

### 3.1 Lightweight Asynchronous File & USB Services (`POUs/WriteRead/`)
All services extend `FB_CyclicFB`, keep an empty FB body, implement `I_...` interfaces, and are driven once per cycle from `FB_Machine.CyclicLogic()`.
- **`I_FileCopy` / `FB_FileCopy`:**
  - Methods: `Execute(sSrcNetId, sSrcPathName, sDestNetId, sDestPathName, tTimeOut) : BOOL`, `Abort`, `Reset`, `CyclicLogic`.
  - Properties: `Busy`, `Done`, `Error`, `ErrorID`, `DebugLogger`.
  - Clean handle closing (`hDestFile`, `hSrcFile`) on completion, error, and `Abort`; handles 0-byte files cleanly.
- **`I_GCodeFileWriter` / `FB_GCodeFileWriter`:**
  - Streaming line-buffer API (mirroring `I_GeometryWriter`): `Clear : BOOL`, `AppendLine(sLine : STRING(255)) : BOOL`, `WriteFile(sFilePath : STRING(255), tTimeOut : TIME) : BOOL`, `Abort`, `CyclicLogic`.
  - Properties: `Busy`, `Done`, `Error`, `ErrorID`, `LineCount`, `FilePath`, `DebugLogger`.
  - Single shared `ARRAY[1..600] OF STRING(255)` buffer + `ItpPpgCreateMain`, `ItpPpgAppendGenericBlock`, `ItpPpgCloseMain`.
- **`I_UsbGCodeLoader` / `FB_UsbGCodeLoader`:**
  - Sole responsibility: USB presence detection, scanning `<HardDisk2>*.nc`, and syncing `ST_UsbGcodeLoader_HMI` via `SyncHMI(VAR_IN_OUT stHmi : ST_UsbGcodeLoader_HMI)`.
  - Zero coupling to `I_RecipeBuilder` or `ST_RecipeBuilder_Config`.
  - Methods: `SyncHMI`, `TriggerScan : BOOL`, `Abort`, `CyclicLogic`.
  - Properties: `SimulationMode`, `Scenario`, `DebugLogger`, `Locked`, `UsbPresent`, `HasSelectedFile`, `SelectedFileName`, `SelectedFilePath`, `Busy`, `Done`, `Error`, `ErrorID`.
- **`I_GCodeStagingManager` / `FB_GCodeStagingManager`:**
  - Receives `I_FileCopy` via DI, owns `FB_FileDelete` and `FB_EnumFindFileList`.
  - Operations:
    - `PrepareUsbGCode(sUsbSourcePath : STRING(255)) : BOOL` — copies USB file to `<HardDisk>ActiveGCode.nc` (active in both real and simulation modes!).
    - `CleanupActiveGCode : BOOL` — deletes `<HardDisk>ActiveGCode.nc` (non-failing if file absent; active in both real and simulation modes!).
    - `StartFlashFromUsb : BOOL` — explicit batch flash scanning `<HardDisk2>vrg_flash\*.nc` and copying all `.nc` files into `<HardDisk>GCode\` via `I_FileCopy` (active in both real and simulation modes!).
    - `StartFlashFile(sUsbRelativePath, sLocalRelativePath) : BOOL` — optional single-file flash from HardDisk2 to HardDisk.
    - `Abort`, `Reset`, `CyclicLogic`.
  - Properties: `FileCopy`, `SimulationMode`, `Scenario`, `DebugLogger`, `ProcessLogger`, `ActiveGCodePath`, `StagedFilePath`, `FlashedCount`, `Busy`, `Done`, `Error`, `ErrorID`.

### 3.2 Recipe Taxonomy, Declarative Execution Plan & Strict No-Nesting for G-Code (`POUs/Builder/`)
- **New DUTs:**
  - `E_GCodeSourceType`: `eNone`, `eLocalFixed`, `eUsbDynamic`, `eGeneratedByPlc`.
  - `ST_GCodeFileSpec`: `eSourceType : E_GCodeSourceType`, `sRelativePath : STRING(255)`, `bFlashableFromUsb : BOOL`.
  - `ST_ExecutionPlan`: `bRunGCode`, `bRunFeedTable`, `bRunGroovePTP`, `bRunDrillPTP`, `bRunCutY`, `bRunCutX : BOOL`.
  - Extend `E_ExecutionRoute` with 4th value `eHybridGCode`.
- **`I_RecipeBuilder` / `FB_RecipeBase`:**
  - Remove `ItpPpg*`, `_aGCodeBuffer`, `_nLinesToWrite`, `_nFileWriteStep`, `_sGCodeFilePath`, and `WriteGCodeFile`.
  - Add `Abort`, `ExecutionPlan : ST_ExecutionPlan`, `RequiresFootprintValidation : BOOL`, `GCodeFileSpec : ST_GCodeFileSpec`, `ResolvedGCodePath : STRING(255)` (isolated per recipe instance; NOT leaked via `Config.Set`), `GCodeFileWriter : I_GCodeFileWriter`.
  - `UpdateNestingLimits()` rules:
    - If `NOT RequiresFootprintValidation`: skip board dimension check, force `MaxCopiesX = 1`, `MaxCopiesY = 1`, `RequestedCopiesX/Y = 1`, `IsValid = TRUE` (overridden by `FB_GCodeUSB` to require non-empty `ResolvedGCodePath`).
    - If `RequiresFootprintValidation AND ExecutionPlan.bRunGCode`: run `CalculateFootprint()` and verify single copy fits `EffectiveBoardX`/`EffectiveBoardY`; **force `MaxCopiesX <= 1`, `MaxCopiesY <= 1` (zero nesting even if `FillAll = TRUE`)**.
    - If `RequiresFootprintValidation AND NOT ExecutionPlan.bRunGCode`: existing multi-copy nesting calculation for PTP and FeedTable.
- **4 Recipe Archetypes:**
  1. **PTP** (`EXTENDS FB_RecipeBase`): `ePTP`, `RequiresFootprintValidation = TRUE`, multi-copy nesting allowed.
  2. **FeedTable** (`EXTENDS FB_RecipeBase`): `eFeedTable`, `RequiresFootprintValidation = TRUE`, multi-copy nesting allowed.
  3. **External/Static G-Code** (`FB_RecipeGCodeFileBase EXTENDS FB_RecipeBase`): `eGCode`, `RequiresFootprintValidation = FALSE`, `bRunGCode = TRUE`; subclasses (`FB_NCIMeina2_2000x1000`, `FB_NCIMeina2_SampleBox`, `FB_NCICimasa_SampleBox`, `FB_GCodeUSB`) declare `GCodeFileSpec` without touching `FB_FileCopy`.
  4. **Parametric/Hybrid G-Code** (`FB_RecipeGCodeParametricBase EXTENDS FB_RecipeBase`): `eHybridGCode`, `RequiresFootprintValidation = TRUE`, `bRunGCode = TRUE` (+ optional Feed/PTP stages), template methods `GenerateGCode : BOOL` and `TargetFileRelativePath : STRING(255)`, async build via injected `I_GCodeFileWriter`, safe `Abort()`. `FB_NCITest` extends `FB_RecipeGCodeParametricBase`.

### 3.3 Orchestration (`FB_Machine`, `FB_GantryXYZ`, `FB_Exec_Spindle_GCodeXYZ`)
- **`FB_Machine`:** owns `fbFileCopy`, `fbGCodeWriter`, `fbGCodeStaging`, `UsbLoader`; calls each `CyclicLogic()` once per scan; injects `fbGCodeWriter` into `RecipeFactory`; handles explicit `HMI_Loader.bBtnFlash` when idle/stopped/aborted; in `Starting()` stages `eUsbDynamic` recipes to `ActiveGCode.nc` via `fbGCodeStaging` (in both real and sim mode) and writes `ResolvedGCodePath` on the builder; in `Completing()` / `Clearing()` cleans up `ActiveGCode.nc`; disables Start while `fbGCodeStaging.Busy` or when `eUsbDynamic` lacks a valid USB file; aborts active file operations if machine aborts.
- **`FB_GantryXYZ.Execute()`:** runs fixed stage sequence driven by `_RecipeBuilder.ExecutionPlan`:
  `GCode (ExecutorNCI)` -> `FeedTable (ExecTangentialFeed)` -> `GroovePTP (ExecutorGrooveXY)` -> `DrillPTP (ExecutorDrill)` -> `CutY (ExecutorCutY)` -> `CutX (ExecutorCutX)`, skipping any stage whose flag is `FALSE`. Injects `GeometryWriter := ExecTangentialFeed` whenever `bRunFeedTable = TRUE`. Calls `_RecipeBuilder.Abort()` in `FB_GantryXYZ.Aborting()`.
- **`FB_Exec_Spindle_GCodeXYZ`:** reads `_RecipeBuilder.ResolvedGCodePath` and errors cleanly if empty.

## 4. Requirements & Edge Cases

- Strict SPT rules: empty FB bodies, interface DI only, separate `IF ip <> 0 THEN` null guards (no short-circuit `AND`/`OR`), English identifiers/logs, no TwinCAT 4026+ syntax.
- `FB_FileCopy` handles missing source, empty 0-byte files, write errors, and mid-transfer `Abort()` without leaking handles.
- `FB_GCodeFileWriter` rejects empty path or 0 lines cleanly, captures `nErrId`, resets on error (no stuck step 999), and supports `Abort()`.
- `FB_GCodeStagingManager` respects `I_SimulationScenario.IsUsbRemoved()`, handles empty `vrg_flash` folder gracefully (`FlashedCount = 0`, `Done = TRUE`), and ignores "file not found" during `CleanupActiveGCode`.
- `ResolvedGCodePath` never leaks across recipes when `RecipeFactory.UpdateConfig(...)` runs every scan.
- All new `.Tc*` files generated via `twincat-validator` `generate_skeleton` and registered via `tools/tc_register.py`.

## 5. Acceptance Criteria

1. `python tools/tc_guard.py check` returns `PASS`.
2. `python tools/tc_run.py --fast` compiles cleanly with 0 errors and passes the real-PLC baseline audit.
3. TcUnit tests cover:
   - Real file copy (`FB_FileCopy`) in `simulation/` (happy path, content preservation, error on missing source, `Abort`).
   - `FB_GCodeStagingManager` with mock `I_FileCopy` AND real simulation copy/flash/cleanup (`PrepareUsbGCode`, `CleanupActiveGCode`, `StartFlashFromUsb`, USB removal fault injection).
   - `FB_GCodeFileWriter` error/bounds/abort handling and `FB_RecipeGCodeParametricBase` / `FB_NCITest` / hybrid parametric recipe (footprint validation pass/fail, strict no-nesting `MaxCopies <= 1` even with `FillAll = TRUE`, async `I_GCodeFileWriter` done/error/abort, hybrid `ST_ExecutionPlan`).
   - `FB_RecipeFactory_Test` updated and passing (DI of `GCodeFileWriter`, isolated `ResolvedGCodePath`, `GCodeFileSpec`, `RequiresFootprintValidation`).
   - All existing TcUnit suites (`FB_SimulationScenario_Test`, `FB_CommandArbiter_Test`, `FB_PackML_CommandMatrix_Test`, `FB_Logging_Test`) remain green.
4. `python tools/tc_run.py -u 2` exits `0` with `tc_postbuild.py` `PASS` (0 errors, 0 crash markers, `failures="0"`, 0 page faults).
5. `python tools/tc_links.py` and `python tools/tc_guard.py clean` leave a clean git diff on branch `ai/refactor-gcode-recipes`.
