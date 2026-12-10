---
name: tc-packml-statemachine
description: Load this skill when reading, debugging, explaining, or implementing PackML state machine logic in this TwinCAT 3.1.4024.65 SPT Framework PLC codebase (BB-Seedra-4024 / FB_PackML_BaseModule). Explains how the PLC code executes ANSI/ISA-TR88.00.02-2015 (PackML V3.0) states, power-up Aborted -> Clear -> Reset flow, CyclicLogic()/Initialize() lifecycle, acting state methods (SequenceState, StateComplete(), SUPER^), command propagation (ChangeState, ControlSource), alarm-to-Abort escalation (SubModuleMonitor), and strict interface-only DI rules.
---

# PackML State Machine in SPT Framework (TwinCAT 3.1.4024.65)

This reference explains how the PLC codebase implements the **ANSI/ISA-TR88.00.02-2015 (PackML V3.0)** state machine using Beckhoff **SPT Base Types** (`FB_PackML_BaseModule`, `FB_ComponentBase`, `FB_CyclicFB`) on **TwinCAT 3.1 Build 4024.65**.

## 1. How the PLC Architecture Maps to PackML

FB_CyclicFB
├── FB_PackML_BaseModule (IMPLEMENTS I_PackML_BaseModule)  <-- Owns a full 17-state PackML machine
│     ├── FB_Machine      (Machine Module / root coordinator)
│     └── FB_GantryXYZ    (Equipment Module / Submodule)
└── FB_ComponentBase     (IMPLEMENTS I_ComponentBase)      <-- Stateless hardware wrapper (no PackML states)
├── FB_Cylinder
└── FB_NciChannel


- **Machine Module (`FB_Machine`)** and every **Equipment Module / Submodule (`FB_GantryXYZ`, etc.)** inherit from `FB_PackML_BaseModule` and run their own PackML state machine.
- **Components (`FB_ComponentBase`)** do **not** have PackML states; they execute cyclic hardware/driver logic and expose methods/properties via `I_...` interfaces.
- **Hierarchy registration:** Parent modules register children in step `0` of `Initialize()` via `RegisterSubmodule(...)` (`I_PackML_BaseModule`) and `RegisterComponent(...)` (`I_ComponentBase`) **before** calling `SUPER^.Initialize()`.

## 2. Execution Lifecycle & Power-Up Flow

1. **Power-Up Initial State (`Aborted = 9`):** Every `FB_PackML_BaseModule` boots in `ePMLState_Aborted` (`9`).
2. **Initialization (`CyclicLogic` -> `Initialize`):**
   - On first scan(s), `_InitComplete` is `FALSE`, so `CyclicLogic()` calls `Initialize()` (multi-scan `CASE DescendantSequenceState`) until `SUPER^.Initialize()` succeeds and `Initialize` returns `TRUE`.
   - Once initialized, `SUPER^.CyclicLogic()` runs the base PackML state engine and recursively invokes `CyclicLogic()` on all registered submodules and components.
3. **Startup Sequence to Production Readiness (`Idle = 4`):**
   - `Aborted (9)` -> `ePMLCommand_Clear` -> `Clearing (1)` -> `StateComplete` -> `Stopped (2)` -> `ePMLCommand_Reset` -> `Resetting (15)` -> `StateComplete` -> `Idle (4)`.
   - From `Idle (4)`, `ePMLCommand_Start` enters `Starting (3)` -> `StateComplete` -> `Execute (6)`.

## 3. PackML States & Commands (ISA-TR88.00.02-2015)

All **17 states** split into **6 Wait states** (hold until a `ChangeState(E_PMLCommand.ePMLCommand_...)` command arrives) and **11 Acting states** (run step logic and advance via `SC` / `StateComplete()`).

| State | ID | Type | SPT Enum (`E_PMLState`) | Role in PLC Code |
| :--- | :---: | :--- | :--- | :--- |
| **Clearing** | `1` | `Acting` | `ePMLState_Clearing` | Clears faults/alarms (`F_ClearAllEventsInClass`) and resets safety; advances via `SC` to `Stopped` (2). |
| **Stopped** | `2` | `Wait` | `ePMLState_Stopped` | Powered and safe; awaits `ePMLCommand_Reset` to enter `Resetting` (15). |
| **Starting** | `3` | `Acting` | `ePMLState_Starting` | Prepares axes/actuators for run; advances via `SC` to `Execute` (6). |
| **Idle** | `4` | `Wait` | `ePMLState_Idle` | Homed and ready; awaits `ePMLCommand_Start` to enter `Starting` (3). |
| **Suspended** | `5` | `Wait` | `ePMLState_Suspended` | Paused due to external line starvation/blockage; awaits `ePMLCommand_Unsuspend`. |
| **Execute** | `6` | `Acting` | `ePMLState_Execute` | Active production cycle; completes batch via `SC` to `Completing` (16). |
| **Stopping** | `7` | `Acting` | `ePMLState_Stopping` | Controlled stop from any `Running` state; advances via `SC` to `Stopped` (2). |
| **Aborting** | `8` | `Acting` | `ePMLState_Aborting` | Immediate fault/E-Stop shutdown from any `Cleared` state; advances via `SC` to `Aborted` (9). |
| **Aborted** | `9` | `Wait` | `ePMLState_Aborted` | Power-up and post-abort state; requires `Cmd_Clear` then `Cmd_Reset` to reach `Idle` (4). |
| **Holding** | `10` | `Acting` | `ePMLState_Holding` | Controlled internal pause from `Execute` (6); advances via `SC` to `Held` (11). |
| **Held** | `11` | `Wait` | `ePMLState_Held` | Internally paused (operator hold or recoverable internal fault); awaits `ePMLCommand_Unhold`. |
| **Unholding** | `12` | `Acting` | `ePMLState_Unholding` | Recovers from `Held` (11); advances via `SC` to `Execute` (6). |
| **Suspending** | `13` | `Acting` | `ePMLState_Suspending` | Pauses from `Execute` (6) on external condition; advances via `SC` to `Suspended` (5). |
| **Unsuspending** | `14` | `Acting` | `ePMLState_Unsuspending` | Resumes from `Suspended` (5); advances via `SC` to `Execute` (6). |
| **Resetting** | `15` | `Acting` | `ePMLState_Resetting` | Homes and initializes mechanisms from `Stopped` (2) or `Complete` (17); advances via `SC` to `Idle` (4). |
| **Completing** | `16` | `Acting` | `ePMLState_Completing` | Finishes current batch/lot from `Execute` (6); advances via `SC` to `Complete` (17). |
| **Complete** | `17` | `Wait` | `ePMLState_Complete` | Batch finished; awaits `ePMLCommand_Reset` to enter `Resetting` (15). |

### Superstates & Command Rules

- **Cleared Superstate (15 states):** Every state except `Aborting (8)` and `Aborted (9)` (note: **includes `Clearing (1)`**). `ePMLCommand_Abort` transitions immediately to `Aborting (8)`.
- **Running Superstate (12 states):** `Resetting`, `Idle`, `Starting`, `Execute`, `Holding`, `Held`, `Unholding`, `Suspending`, `Suspended`, `Unsuspending`, `Completing`, `Complete`. `ePMLCommand_Stop` transitions to `Stopping (7)`.
- **PackML V3.0 vs. PackML 2022:** SPT Base Types implements **ISA-TR88.00.02-2015 (V3.0)** where `ePMLCommand_Hold` is valid **only** in `Execute (6)` (the 6 dashed `Hold` transitions from `Starting`, `Unholding`, `Suspending`, `Suspended`, `Unsuspending`, and `Complete` added in PackML 2022 do not exist here).

## 4. Canonical State Diagram

```mermaid
stateDiagram-v2
    [*] --> Aborted

    %% --- NORMAL SEQUENCE (Start / Reset / Complete) ---
    Stopped --> Resetting : Cmd_Reset [2 -> 15]
    Resetting --> Idle : SC [15 -> 4]
    Idle --> Starting : Cmd_Start [4 -> 3]
    Starting --> Execute : SC [3 -> 6]
    Execute --> Completing : SC [6 -> 16]
    Completing --> Complete : SC [16 -> 17]
    Complete --> Resetting : Cmd_Reset [17 -> 15]

    %% --- HOLD BRANCH (Internal hold / process fault) ---
    Execute --> Holding : Cmd_Hold [6 -> 10]
    Holding --> Held : SC [10 -> 11]
    Held --> Unholding : Cmd_Unhold [11 -> 12]
    Unholding --> Execute : SC [12 -> 6]

    %% --- SUSPEND BRANCH (External suspension / material starvation) ---
    Execute --> Suspending : Cmd_Suspend [6 -> 13]
    Suspending --> Suspended : SC [13 -> 5]
    Suspended --> Unsuspending : Cmd_Unsuspend [5 -> 14]
    Unsuspending --> Execute : SC [14 -> 6]

    %% --- EXPLICIT TRANSITIONS TO STOPPING (From every Running state) ---
    Resetting --> Stopping : Cmd_Stop [15 -> 7]
    Idle --> Stopping : Cmd_Stop [4 -> 7]
    Starting --> Stopping : Cmd_Stop [3 -> 7]
    Execute --> Stopping : Cmd_Stop [6 -> 7]
    Holding --> Stopping : Cmd_Stop [10 -> 7]
    Held --> Stopping : Cmd_Stop [11 -> 7]
    Unholding --> Stopping : Cmd_Stop [12 -> 7]
    Suspending --> Stopping : Cmd_Stop [13 -> 7]
    Suspended --> Stopping : Cmd_Stop [5 -> 7]
    Unsuspending --> Stopping : Cmd_Stop [14 -> 7]
    Completing --> Stopping : Cmd_Stop [16 -> 7]
    Complete --> Stopping : Cmd_Stop [17 -> 7]
    Stopping --> Stopped : SC [7 -> 2]

    %% --- EXPLICIT TRANSITIONS TO ABORTING (From every Cleared state) ---
    Clearing --> Aborting : Cmd_Abort [1 -> 8]
    Stopped --> Aborting : Cmd_Abort [2 -> 8]
    Resetting --> Aborting : Cmd_Abort [15 -> 8]
    Idle --> Aborting : Cmd_Abort [4 -> 8]
    Starting --> Aborting : Cmd_Abort [3 -> 8]
    Execute --> Aborting : Cmd_Abort [6 -> 8]
    Holding --> Aborting : Cmd_Abort [10 -> 8]
    Held --> Aborting : Cmd_Abort [11 -> 8]
    Unholding --> Aborting : Cmd_Abort [12 -> 8]
    Suspending --> Aborting : Cmd_Abort [13 -> 8]
    Suspended --> Aborting : Cmd_Abort [5 -> 8]
    Unsuspending --> Aborting : Cmd_Abort [14 -> 8]
    Completing --> Aborting : Cmd_Abort [16 -> 8]
    Complete --> Aborting : Cmd_Abort [17 -> 8]
    Stopping --> Aborting : Cmd_Abort [7 -> 8]

    %% --- FAULT RECOVERY (Abort / Clear) ---
    Aborting --> Aborted : SC [8 -> 9]
    Aborted --> Clearing : Cmd_Clear [9 -> 1]
    Clearing --> Stopped : SC [1 -> 2]

    %% --- METADATA (State Type + ID per ISA-TR88.00.02) ---
    note right of Stopped : ID: 2 | Type: Wait
    note right of Idle : ID: 4 | Type: Wait
    note right of Execute : ID: 6 | Type: Acting (Production)
    note right of Held : ID: 11 | Type: Wait
    note right of Suspended : ID: 5 | Type: Wait
    note right of Complete : ID: 17 | Type: Wait
    note right of Aborted
        ID: 9 | Type: Wait
        Power-up initial state: requires Cmd_Clear -> Cmd_Reset sequence to reach Idle
    end note
5. How Code Inside Acting States & Modules Works
5.1 Overriding Acting State Methods (Execute, Starting, Aborting, etc.)
In Equipment Modules (FB_GantryXYZ, etc.), acting states override METHOD PROTECTED <StateName> and follow this exact structure:


METHOD PROTECTED Execute
CASE _CurrentMode OF
    E_PMLUnitMode.ePMLUnitMode_Production:
        CASE SequenceState OF
            0:
                NoStateTasksToComplete := FALSE;
                // Trigger action on injected interface (always guard <> 0) or child component
                IF _ipRecipeBuilder <> 0 THEN
                    _ipRecipeBuilder.Build();
                    SequenceState := 10;
                ELSE
                    ChangeState(E_PMLCommand.ePMLCommand_Abort);
                END_IF

            10:
                IF _ipRecipeBuilder <> 0 AND_THEN _ipRecipeBuilder.Done THEN
                    StateTasksComplete := TRUE;
                    StateComplete();   // Emits SC -> transitions Execute (6) to Completing (16)
                ELSIF _ipRecipeBuilder <> 0 AND_THEN _ipRecipeBuilder.Error THEN
                    ChangeState(E_PMLCommand.ePMLCommand_Abort);
                END_IF
        END_CASE

    E_PMLUnitMode.ePMLUnitMode_Maintenance, E_PMLUnitMode.ePMLUnitMode_Manual:
        StateTasksComplete := TRUE;   // Non-production modes complete immediately if no custom logic exists
END_CASE

SUPER^.Execute();   // MANDATORY at the end of every overridden state method
END_METHOD
Key mechanics to know when reading this code:

SequenceState is automatically reset to 0 by FB_PackML_BaseModule upon entering each new state.

Calling StateTasksComplete := TRUE; StateComplete(); signals SC (State Complete) to advance to the next state.

FB_Machine (the top-level Machine Module) usually does not override acting state methods unless top-level coordination is needed; it propagates commands down via SubModule.ChangeState(E_PMLCommand.ePMLCommand_...) and waits for submodules to reach matching states.

5.2 Command Dispatch & External Control Sources
External triggers (HMI / pushbuttons / OPC UA): Handled by FB_ControlSource (IMPLEMENTS I_PackML_ExternalController), registered in FB_Machine via RegisterExternalController(...) in MAIN.Initialize().

Internal state transitions: Triggered via THIS^.ChangeState(E_PMLCommand.ePMLCommand_Abort) (or SubModule.ChangeState(...) down the hierarchy).

5.3 Alarm Escalation -> Automatic Abort & Clearing
Components (Monitoring()): Raise FB_TcAlarm instances (guarded by AND NOT Alarm.bRaised).

Severity aggregation (CyclicLogic()): After SUPER^.CyclicLogic(), modules compute _CurrentAlarmSeverity := F_GetMaxSeverityRaised(...) (must be after SUPER^, because the base class resets _CurrentAlarmSeverity to Verbose at the start of its cycle).

Fault response (SubModuleMonitor()): Parent modules evaluate _ParentFaultResponseDefinitions[CurrentAlarmSeverity] (e.g., E_AlarmResponse.Abort_Immediate calls AbortImmediate(), driving the state machine into Aborting (8) -> Aborted (9)).

Recovery (Clearing()): Overridden Clearing() calls F_ClearAllEventsInClass(...) before SUPER^.Clearing() so the machine can transition Aborted (9) -> Clearing (1) -> Stopped (2).

6. Critical Code Rules & Common Pitfalls
TwinCAT 3.1 Build 4024.65 only: Never generate TwinCAT 4026+ syntax.

Interface-only Dependency Injection (I_...): Dependencies between modules, components, builders, and writers are injected exclusively via I_... properties or initialization methods, and always guarded by IF ipDependency <> 0 THEN.

No pointers or references: POINTER TO, ADR(), ^, and REFERENCE TO / REF= are strictly forbidden in module/component logic (only allowed where forced by Beckhoff libraries, such as ADR(TC_EVENTS...) in CreateEvents() or REFERENCE TO FB_TcEvent in EventLogger callbacks).

Never swap non-sequential IDs: Stopped is 2 and Idle is 4; Suspended is 5 and Unsuspending is 14.

Always call SUPER^: Every overridden CyclicLogic(), Initialize(), Monitoring(), Clearing(), CreateEvents(), and acting state method (Execute(), Aborting(), etc.) must call its corresponding SUPER^ method (with SUPER^ at the end of state methods, and F_GetMaxSeverityRaised after SUPER^.CyclicLogic()).