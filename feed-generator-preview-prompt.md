# Task: Parametric Feed Recipes from `generator.html` + Embedded Base64 PNG Previews + Live HMI Nesting Preview

## 1. Objective
Implement an end-to-end single-file workflow connecting the PC shape generator
(`generator.html`) with the TwinCAT 3.1.4024.65 Seedra PLC:
1. Export a single parametric Feed recipe file (`.srf` or agreed extension)
   from `generator.html` containing shape parameters plus an embedded
   minimalist black-and-white Base64 PNG thumbnail in header comments.
2. Allow flashing the single file from USB onto the PLC permanently,
   automatically extracting the embedded PNG thumbnail into `IMG\<name>.png`
   (and also supporting embedded Base64 PNG extraction from `.nc` G-code
   files during USB browse and flash).
3. Load flashed parametric Feed recipes into `FB_RecipeCatalog` so the
   operator can adjust dimensions (e.g., Diameter / Width / Height / Corner
   Radius) and nesting (`Copies X/Y`, `Fill All`) directly on the PLC HMI,
   generating NCI FeedTable geometry (`AddLine` / `AddArc`) on the fly.
4. Add a live 2D nesting preview in HMI (`V_RecipeWorkspace`) showing the
   raw board (`RawBoardX` x `RawBoardY`) and dynamic footprint rectangles
   for the active copies (`ActualCopiesX` x `ActualCopiesY`).

## 2. Technical Context from Repository
- **Shape generator**: `generator.html` (Three.js 2D/3D generator with 3
  shape families: `poly`, `rect`, `ellipse`, plus `pixelToggle` which is
  out of scope for tangential knife cutting). Already produces PNG data URLs
  via `canvas.toDataURL('image/png')`.
- **FeedTable execution & nesting**:
  - `BB-Seedra-4024\PLC\POUs\Builder\I_GeometryWriter.TcIO`
    (`Clear`, `EnableTangentialFollowing`, `AddStartPoint`, `AddLine`,
    `AddArc`, `EndTable`).
  - `BB-Seedra-4024\PLC\POUs\Executor\FB_Exec_Tangential_FeedTable.TcPOU`
    (implements `I_GeometryWriter`, already handles 2D nesting offsets via
    `_CurrentOffsetX` / `_CurrentOffsetY` and `ActualCopiesX/Y`).
  - Existing reference Feed recipes:
    `BB-Seedra-4024\PLC\POUs\Builder\Recipes\FB_FeedCircle.TcPOU` and
    `FB_FeedRoundedRectangle.TcPOU`.
- **Recipe catalog, params & HMI**:
  - `BB-Seedra-4024\PLC\POUs\Builder\FB_RecipeBase.TcPOU`
    (`MAX_RECIPE_PARAMS := 6`, `UpdateNestingLimits()`,
    `CalculateFootprint()`).
  - `BB-Seedra-4024\PLC\POUs\Builder\FB_RecipeCatalog.TcPOU`
  - `BB-Seedra-4024\PLC\POUs\Builder\FB_RecipeHmiPresenter.TcPOU`
  - `BB-Seedra-4024\PLC\POUs\Builder\ST_RecipeView_HMI.TcDUT`
    (`aParamSlots[1..6]`, `nPreviewBitmapVersion`, `sPreviewImageId`).
  - `BB-Seedra-4024\PLC\VISUs\Modes\ProductionMode\V_RecipeWorkspace.TcVIS`
- **Existing dynamic PNG preview & flash pipeline**:
  - `BB-Seedra-4024\PLC\POUs\WriteRead\FB_RecipePreviewLoader.TcPOU`
    (ping-pong `dynamicpreviewa.png` / `dynamicpreviewb.png` in `Visu\`
    bound to `GlobalImages.DynamicPreviewA/B`).
  - `BB-Seedra-4024\PLC\POUs\WriteRead\FB_GCodeStagingManager.TcPOU`
  - `BB-Seedra-4024\PLC\GVLs\GVL_Paths.TcGVL`
    (`USB_FLASH_SUBDIR`, `LOCAL_IMG_SUBDIR`, `SIM_VISU_DIR`,
    `REAL_VISU_DIR`, `PREVIEW_SLOT_A_*`, `PREVIEW_SLOT_B_*`).
- **Project rules**: Follow `AGENTS.md` (strict interface-only DI, no
  `POINTER TO`/`ADR()`/`REF=` in module/builder logic, empty FB bodies,
  portable `GVL_Paths` paths, `twincat-validator` `generate_skeleton` +
  `tools/tc_register.py` for new `.Tc*` files, `tools/tc_guard.py check`,
  `tools/tc_visu.py check`, `tools/tc_run.py --verify-visu`, and
  `tools/tc_run.py -u 2`).

## 3. Agreed Architecture & Design Decisions
- **Single-file format with embedded Base64 PNG header**:
  - Use a comment-delimited Base64 PNG block compatible with both `.nc`
    G-code and parametric Feed recipe files:
    - `(PLC_PREVIEW_BEGIN PNG <W>x<H>)`
    - `(<base64 chunks, ~76 chars per line>)`
    - `(PLC_PREVIEW_END)`
  - Generate clean minimalist black-and-white 2D contour PNGs (~2-6 KB)
    from `generator.html` (PLC only Base64-decodes raw bytes directly into
    `.png`, so it stays format-agnostic if color/3D PNGs are used later).
  - Do NOT use 1BPP HEX BMP unless explicitly requested later; Base64 PNG
    is 5-10x smaller and plugs directly into the existing `.png` Visu slots.
- **Export parameters, not baked polylines**:
  - Export shape family (`POLY` / `RECT` / `ELLIPSE`) + slider parameters
    (`KEY=VALUE`) from `generator.html`, so changing overall dimensions on
    the PLC recalculates exact `AddLine` / `AddArc` geometry without
    distorting arcs into ellipses.
  - Exclude `pixelToggle` mode from Feed export (unsuitable for tangential
    knife without Z-lift).
- **Streaming Base64 preview extractor on PLC**:
  - Create a dedicated cyclic FB (via interface DI, e.g.
    `I_PreviewExtractor` / `FB_EmbeddedPngExtractor`) that reads only the
    header until `(PLC_PREVIEW_END)`, decodes Base64 in small chunks (no
    large RAM buffer), and writes the `.png` file either to `IMG\<name>.png`
    on flash or to the active `Visu\dynamicpreviewa/b.png` slot on USB
    browse.
- **Live 2D nesting preview in HMI**:
  - Add a dedicated HMI struct (e.g. `ST_NestingPreview_HMI` with board
    pixel bounds + fixed array `aSlots : ARRAY[1..N] OF ST_NestingRect_HMI`
    with `nLeft`, `nTop`, `nRight`, `nBottom`, `bInvisible`).
  - Render in `V_RecipeWorkspace.TcVIS` using 1 board rectangle + N dynamic
    footprint rectangles updated whenever recipe parameters, board size, or
    copy counts change.

## 4. Requirements & Edge Cases
- **NCI FeedTable buffer capacity**: Check `ST_NciFeedGroupTable` entry
  limits. Simple shapes (parallelogram, pill, <= 10-sided polygon) fit in
  one table; if polygons up to 20 sides (~84 primitives) or arc-approximated
  ellipses can exceed one table, either cap/validate entry count cleanly
  or add chunked feeding in `FB_Exec_Tangential_FeedTable` on
  `IsFeedingDone`.
- **Tangential knife initial angle (`AxisQ`)**: `FB_Exec_Tangential_FeedTable`
  currently moves `AxisQ` to `0.0` in step `85`. Ensure the start tangent
  of generated Feed shapes either aligns with `0.0` or passes the computed
  initial tangent angle to the executor before Z-plunge.
- **Sharp corners (`corner = 0`)**: With `fCriticalAngle1 := 90.0` and
  `E_TfIngoreAll`, enforce a safe minimum fillet radius (`r_min`) or
  explicit validation error for tangential cutting.
- **True ellipses (`rx != ry`)**: Approximate with tangent circular arcs
  (biarcs / multi-arc oval) rather than dense short line segments for
  smooth tangential blade tracking.
- **Missing / malformed preview headers**: If a `.nc` or recipe file has
  no `(PLC_PREVIEW_BEGIN PNG ...)` block or corrupt Base64, fail
  gracefully to `GVL_Paths.PLACEHOLDER_PREVIEW_ID` without blocking recipe
  execution or crashing `VISU_TASK`.
- **HMI parameter limit**: Respect `MAX_RECIPE_PARAMS := 6` in
  `FB_RecipeBase` / `ST_RecipeView_HMI` by exposing only the operator-facing
  dimension parameters (1-3 slots) while keeping fixed shape topology from
  the flashed recipe file.

## 5. Acceptance Criteria
1. `generator.html` has an export action producing a single recipe file
   containing parameters + embedded minimalist B&W Base64 PNG preview.
2. PLC can extract embedded Base64 PNGs from both `.nc` and parametric
   Feed recipe files into the existing `FB_RecipePreviewLoader` / `IMG\`
   pipeline (covered by TcUnit tests using portable `GVL_Paths` sim paths).
3. Flashed parametric Feed recipes appear in `FB_RecipeCatalog`, allow
   changing dimensions and nesting on HMI, and build valid `I_GeometryWriter`
   `AddStartPoint` / `AddLine` / `AddArc` sequences (covered by TcUnit
   tests for `POLY`, `RECT`, `ELLIPSE` + validation edge cases).
4. `V_RecipeWorkspace.TcVIS` displays the live 2D nesting preview (board +
   footprint rectangles) alongside the shape thumbnail.
5. `python tools/tc_guard.py check` prints `PASS`,
   `python tools/tc_run.py --verify-visu` passes with `PAGEFAULTS: none`,
   and `python tools/tc_run.py -u 2` passes with `failures="0"`.
