# Architecture & Refactor Prompt — Dynamic Recipe Catalog, Per-Recipe Parameters & Unified HMI (Variant C)

## 1. Objective

Refactor the recipe subsystem (`POUs/Builder/`, `FB_Machine`, `FB_GantryXYZ`, `FB_UsbGCodeLoader`) and the Production/Maintenance HMI (`VISUs/`) in TwinCAT 3.1.4024.65 (SPT Framework + TcUnit) so that adding a new recipe never requires creating a new `.TcVIS` visualization, editing `FB_Machine` name arrays, editing `V_Builders` buttons, or extending a monolithic shared geometric config struct:

- **Variant C (Core) — Explicit Self-Describing Recipe Catalog (`I_RecipeCatalog` / `FB_RecipeCatalog`):**
  - Replace `FB_RecipeFactory` and remove `E_RecipeID` from HMI and `FB_GantryXYZ` (`ProgramIdRequested` removed from `FB_GantryXYZ` and `ST_GantryXYZ_Command`).
  - `FB_GantryXYZ` knows only its injected `I_RecipeBuilder`.
  - Adding a new static local G-Code recipe requires **1 line** in `FB_RecipeCatalog` (configured on reusable `FB_RecipeLocalGCode`).
  - Adding a new parametric recipe (even with brand-new parameter names) requires **1 new `FB_*` + 1 registration line** in `FB_RecipeCatalog` — zero edits to shared structs, `FB_Machine`, `FB_GantryXYZ`, or `.TcVIS`.
- **Clean Config Split & Per-Recipe Runtime Session Memory (No Recipe Persistence):**
  - Trim `ST_RecipeBuilder_Config` / `ST_Recipe_Limits` (persisted via `FB_PersistentDataManager` and edited in `V_MaintenanceMode`) to strictly global machining parameters: `CuttingOverpass`, `GroovingOverpass`, `GrooveDepthZ` (+ runtime `IsValid`).
  - Each recipe owns its own transient RAM parameter vector (`ARRAY[1..6] OF ST_RecipeParam` with `sLabel`, `sUnit`, `fDefault`, `fValue`, `fMinVal`, `fMaxVal`, `bVisible`, `bReadOnly`) and its own nesting state (`FillAll`, `RequestedCopiesX`, `RequestedCopiesY`).
  - Values are remembered **per recipe for the entire PLC runtime** (no cross-recipe bleed; switching recipes or visiting `Manual`/`Maintenance` preserves each recipe's values) and automatically reset to `fDefault` on PLC restart (plain `VAR`, not `VAR PERSISTENT`), plus an explicit `Reset Defaults` action per recipe.
- **Target Recipe Inventory:**
  - **Keep unchanged (ported to per-recipe params):** `FB_FeedCircle`, `FB_FeedRoundedRectangle`.
  - **Keep as local G-Code via single reusable `FB_RecipeLocalGCode` (10 entries):**
    - `Meina Sample Box` (`GCode\Meina2_SampleBox.nc`, `GlobalImages.Meina2_SampleBox`, `bFlashableFromUsb = TRUE`)
    - `Cimasa Sample Box` (`GCode\Cimasa_SampleBox.nc`, `GlobalImages.CimasaSamplerGCode`, `bFlashableFromUsb = TRUE`)
    - `Meina Rectangle 2000x1000` (`Meina2_2000x1000.nc`, `GlobalImages.Meina2_2000x1000`, `bFlashableFromUsb = TRUE`)
    - 7 `Meina` local G-Code placeholders (`Meina Mix 500x500`, `Meina Mix Circles 500`, `Meina Squares 750x750`, `Meina Circles 750`, `Meina Squares 1000x1000`, `Meina Circles 1000x1000`, `Meina Rectangles 2000x500` — local `.nc` placeholders, `GlobalImages.Placeholder_Recipe`, `bFlashableFromUsb = TRUE`)
  - **Delete obsolete FBs:** `FB_NCITest`, `FB_PTPBorgoFlaps`, `FB_PTPBorgoWings`, `FB_PTPArona`, `FB_PTPRectangle`, and all 10 individual static G-Code/Meina FBs replaced by `FB_RecipeLocalGCode`.
  - **Add 2 example placeholder FBs:**
    - `FB_ExamplePTP` (`EXTENDS FB_RecipeBase`, `ePTP`, 2 params + nesting + valid `CalculateFootprint`).
    - `FB_ExampleParametricGCode` (`EXTENDS FB_RecipeGCodeParametricBase`, `eHybridGCode`, 2 params + footprint validation + strict no-nesting `MaxCopies <= 1` + async `I_GCodeFileWriter`).
  - **External USB G-Code (`FB_GCodeUSB`):** exposed separately as `I_RecipeCatalog.UsbBuilder` (not mixed into the built-in recipe ComboBox).
- **Unified Production HMI & Separate USB G-Code Mode (`VISUs/`):**
  - Delete `V_Builders.TcVIS` and all 19 per-recipe `.TcVIS` screens (`V_ProductionWelcome`, `V_PTP*`, `V_Feed*`, `V_NCI*`).
  - In `V_ProductionMode.TcVIS`: replace `Panels` popup button with a 2-mode source switch (`Recipes` vs `USB G-Code`, locked during execution) driving a 2-screen `VisuFbFrame`:
    - Index 0: **`V_RecipeWorkspace.TcVIS`** — single unified recipe screen with `VisuFbComboBoxArray` recipe selector, dynamic preview image (`Bitmap ID variable` -> `GlobalImages.*` / `Placeholder_Recipe`), **6 generic dynamic parameter slots** (dynamic label, visibility, min/max, lock), conditional Nesting block (`Fill All`, `Copies X`, `Copies Y`, `Max X/Y`), conditional per-recipe `Flash Program` button (`StartFlashFile`, gated by `bFlashableFromUsb` & `bUsbPresent`), `Reset Defaults` button, and validation status.
    - Index 1: **`V_GCode.TcVIS`** — upgraded USB G-Code view with file `VisuFbComboBoxArray`, manual `Scan` button, visible USB status indicator (`bUsbPresent`), and preview placeholder.
  - In `V_MaintenanceMode.TcVIS`: add global **`Flash All USB`** button triggering `fbGCodeStaging.StartFlashFromUsb()`, and update `Diag` popup index (`PopupToDisplay := 2`) after removing `V_Builders` from `V_Main.TcVIS`.
  - Preserve `V_MainMenu.TcVIS` simulated USB toggle (`Sim USB: Connected / Unplugged`) intact.
- **USB Scanner Behavior (`FB_UsbGCodeLoader`):**
  - Remove periodic 3-second auto-polling timer (`fbScanTimer`).
  - Perform 1 automatic boot scan (so `bUsbPresent` is immediately accurate), 1 automatic scan on entering the `USB G-Code` tab, 1 automatic scan on simulated USB reconnect, and manual refreshes via the `Scan` button.
  - Immediate `bUsbPresent := FALSE` on empty/failed manual scan (no 3-scan debounce delay).

## 2. Technical Context from Repository

- **Target:** TwinCAT 3.1.4024.65 (`BB-Seedra-4024/BB-Seedra-4024.sln`), SPT Framework, TcUnit.
- **Safety / Audit invariants:**
  - `FB_PersistentDataManager._bSimulationMode` MUST stay default `FALSE`.
  - Keep `SAFETY` project and all real-PLC IO/NC `.tsproj` links untouched (`tools/tc_plc_audit.py` must pass).
  - Keep `VISU_TASK` enabled, `TargetVisualization` included in build, `StartTargetvisu=false`.
- **TwinCAT 4024.65 `.TcIO` rule:** interface **methods must NOT return interface types** (compiler NullRef) — expose interface getters (`SelectedBuilder`, `UsbBuilder`, `ActiveBuilder`) strictly as get-only `PROPERTY`s.
- **TwinCAT `.TcVIS` rules (`tools/tc_visu.py check`):**
  - `GeneratedVisuFbDescription/FbGuid` distinct from root `<Visu Id>`, all `VisualElementOwningObjectGuid == FbGuid`, all 6 TwinCAT 4024.65 `FbMethods`, no null `BasicTypeNodeValue`, complete `XmlArchive/TypeList`, unique `VisualElementIdentifier`/`VisualElementId`, valid `GlobalTextList` `TextId`s, valid PLC symbol paths.
- **Strict SPT rules:** empty FB bodies, interface-only DI, separate `IF ip <> 0 THEN` null guards (no short-circuit `AND`/`OR`), no `POINTER TO`/`ADR()`/`^`/`REF=` in application logic (except allowed library signatures and `I_RecipeBuilder` array refs), English identifiers/logs, all new `.Tc*` files generated via `twincat-validator` `generate_skeleton` and registered via `python tools/tc_register.py`.

## 3. Agreed Architecture & Data Contracts

- **New DUTs (`POUs/Builder/`):**
  - `E_ProductionSourceMode` (`eRecipes := 0`, `eUsbGCode := 1`)
  - `ST_RecipeParam` (`fValue`, `fDefault`, `fMinVal`, `fMaxVal`, `bVisible`, `bReadOnly`, `sLabel`, `sUnit`)
  - `ST_RecipeDescriptor` (`sKey`, `sDisplayName`, `sPreviewImageId`, `nParamCount`, `bSupportsNesting`, `bFlashableFromUsb`)
  - `ST_RecipeParamSlot_HMI` (`fValue`, `fMinVal`, `fMaxVal`, `bVisible`, `bHide`, `bDisable`, `sLabel`, `sUnit`)
  - `ST_RecipeView_HMI` (source mode, recipe ComboBox array + selected index, 6 `ST_RecipeParamSlot_HMI` slots, nesting state + max info, preview image ID, visibility/disable flags, validation text, `bBtnResetDefaults`)
- **Cleaned DUTs:**
  - `ST_RecipeBuilder_Config`: `CuttingOverpass`, `GroovingOverpass`, `GrooveDepthZ`, `IsValid`.
  - `ST_Recipe_Limits`: `CuttingOverpass`, `GroovingOverpass`, `GrooveDepthZ`.
  - `ST_UsbGcodeLoader_HMI`: append `bBtnFlashAll`, `bDisableFlashAllButton`, `sFlashAllButtonText`, `bDisableScanButton`, `sUsbStatusText`.
  - `ST_GantryXYZ_Command`: replace removed `ProgramIdRequested : E_RecipeID` with `bReserved : BOOL` (TwinCAT forbids empty structs).
- **New Interfaces & FBs (`POUs/Builder/`):**
  - `I_RecipeCatalog` / `FB_RecipeCatalog`: registers all 14 built-in catalog recipes + `FB_GCodeUSB`, loops DI (`DebugLogger`, `ProcessLogger`, `SimulationMode`, `GCodeFileWriter`, `InitializeCatalog`, `UpdateProcessConfig`), exposes `Count`, `SelectedIndex`, `SelectedBuilder`, `UsbBuilder`, `SelectByKey`, `FindIndexByKey`, `GetDescriptor`, `GetDisplayName`.
  - `FB_RecipeLocalGCode` (`EXTENDS FB_RecipeGCodeFileBase`): reusable data-driven local G-Code recipe configured via `Configure(...)`.
  - `FB_ExamplePTP` (`EXTENDS FB_RecipeBase`) & `FB_ExampleParametricGCode` (`EXTENDS FB_RecipeGCodeParametricBase`).
  - `FB_RecipeHmiPresenter`: coordinates `I_RecipeCatalog`, `I_UsbGCodeLoader`, `I_GCodeStagingManager`, `I_ProcessLogger`, and `ST_RecipeView_HMI`; prevents cross-recipe parameter bleed on selection change; enforces setup-only locking; triggers 1 initial scan on entering `eUsbGCode`; exposes `ActiveBuilder : I_RecipeBuilder`.
- **Orchestration (`FB_Machine`, `FB_GantryXYZ`):**
  - `FB_Machine` owns `RecipeCatalog : FB_RecipeCatalog`, `RecipePresenter : FB_RecipeHmiPresenter`, `RecipeView_HMI : ST_RecipeView_HMI`; routes per-recipe `HMI_Loader.bBtnFlash` to `StartFlashFile` and Maintenance `HMI_Loader.bBtnFlashAll` to `StartFlashFromUsb`; uses `RecipePresenter.ActiveBuilder` in `Starting`, `Execute`, `Completing`, `HMICommunication`.
  - `FB_GantryXYZ` drops `ProgramIdRequested` completely and executes solely against injected `RecipeBuilder : I_RecipeBuilder`.
- **Image Pool:** add `GlobalImages/Placeholder_Recipe.png` and register `BitmapID = "Placeholder_Recipe"` in `GlobalImages.TcIPO`.

## 4. Requirements & Edge Cases

- Switching from Recipe A (edited value e.g. `300`) to Recipe B must PULL Recipe B's own RAM values into `ST_RecipeView_HMI` first without pushing Recipe A's values into Recipe B.
- Returning to Recipe A (or returning from `Manual`/`Maintenance`) preserves Recipe A's edited RAM values until PLC restart or explicit `Reset Defaults`.
- Selecting an out-of-range or trailing empty ComboBox index clamps safely to `0..Count` (`0` = no recipe, `IsValid = FALSE`, `START` disabled).
- Switching `eSourceMode` or `iSelectedRecipeIndex` while `bAllowSetup = FALSE` (machine running/starting/completing) is rejected visually (`Deactivate input`) and defensively in PLC (reverted to active selection).
- Per-recipe `Flash Program` button is visible ONLY when selected recipe has `bFlashableFromUsb = TRUE` AND `UsbPresent = TRUE`; Maintenance `Flash All USB` flashes `vrg_flash\*.nc` when `UsbPresent = TRUE` and staging is idle.
- Update `.tcdevloop.json` ADS symbol alias `programId` to `MAIN.Seedra.RecipeView_HMI.iSelectedRecipeIndex` (type `INT`).

## 5. Acceptance Criteria

1. `python tools/tc_guard.py check` (including `tc_visu.py check`) prints `PASS` with 0 errors.
2. `python tools/tc_run.py --fast` compiles cleanly with 0 errors and passes `tc_plc_audit.py`.
3. TcUnit tests updated & expanded:
   - `FB_RecipeCatalog_Test` (replaces `FB_RecipeFactory_Test`): catalog count/lookup/key selection, DI fan-out to all builders + `UsbBuilder`, local G-Code path resolution & flashable flags, isolated per-recipe RAM values (no cross-recipe bleed), `ResetToDefaults`, `FB_ExamplePTP` footprint/nesting, `FB_ExampleParametricGCode` footprint/no-nesting, and `FB_RecipeHmiPresenter` (slot projection, selection lock while running, source-mode switch triggering 1 USB scan, reset defaults, empty index clamping).
   - `FB_GCodeServices_Test`: updated to use `FB_ExampleParametricGCode` instead of deleted `FB_NCITest`, plus verification of manual `Scan` (no periodic 3s polling) and single-shot reconnect/initial scan.
   - `FB_Logging_Test`: updated to use `FB_ExampleParametricGCode` instead of `FB_NCITest`.
   - All existing suites (`FB_SimulationScenario_Test`, `FB_CommandArbiter_Test`, `FB_PackML_CommandMatrix_Test`) remain green.
4. `python tools/tc_run.py -u 2` exits `0` AND `tc_postbuild.py` prints `PASS` (0 compiler errors, 0 crash markers, `failures="0"`, 0 page faults).
5. `python tools/tc_links.py` and `python tools/tc_guard.py clean` leave a clean diff on branch `ai/hmi-recipe-refactor`.
