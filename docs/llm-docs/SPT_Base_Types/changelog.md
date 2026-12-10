---
title: "Changelog"
category: "SPT_Base_Types"
source_html: "SPT_Base_Types/changelog.html"
---

# Changelog

## [4.0.4] - 2026-04-10

### Fixed

- Changed of Data Type to address warning for Implicit conversion in FB_NextAvailablePackMLCommands.GetCommands

## [4.0.3] - 2025-09-09

### Updated

- Subsequent Init calls now possible at startup via Parameters_PackML_Base.SUBSEQUENT_INIT_CALLS

## [4.0.2] - 2025-09-08

### Added

- ST_AvailableStateCommands

### Fixed

- Revert Commanded mode on Invalid command

### Updated

- V_MachineModule - Complete button
- V_MachineModule - makes use of ST_AvailableStateCommands to hide buttons that are not valid for current state

## [4.0.1] - 2025-06-19

### Updated

- V_MachineModule 'Machine' label width reduced and overall size set to 650,250

## [4.0] - 2025-05-20

### Replaced Dependencies

- Tc3_PackML_V2 with Tc3_PackML_V3

### Updated

- All references to Tc3_PackML_V2 have been updated to Tc3_PackML_V3

### Compiled

- Using TwinCAT 3.1.4026

## [3.9.2] - 2025-09-09

### Updated

- Subsequent Init calls now possible at startup via Parameters_PackML_Base.SUBSEQUENT_INIT_CALLS

## [3.9.1] - 2025-06-19

### Updated

- V_MachineModule 'Machine' label width reduced and overall size set to 650,250

## [3.9] - 2025-04-14

### Finalizing

- Internal updates and cleanup

## [3.3] - 2025-04-11

### Sync

- Implement same version number across all SPT libraries

### Added

- Code formatting and comments

## [3.2.10] - 2024-03-01

### Added

- Added library parameter [RESET_COMPONENTS_WITHOUT_ERROR](globals.md#parameters_packml_base)

## [3.2.9.1] - 2024-01-16

### Fixed

- 3.2.9 broke trace function initialization--fixed now.

## [3.2.9] - 2024-01-03

### Fixed

- Trace functions are now inhibited until event system is fully initialized

## [3.2.8] - 2023-11-17

### Changed

- Added OPC-UA access to _HMI structs

## [3.2.7] - 2023-11-13

### Added

- Added library parameter [INHIBIT_SIMULATION_WARNING](globals.md#parameters_packml_base)
- Added library patameter [STATELOGGER_DISABLED](globals.md#parameters_packml_base)

### Changed

- Removed *call_after_online_change_slot* pragma from CreateEvents(). This should fix existing issue with online changes causing cycle exceeds.

## [3.2.6] - 2023-10-17

### Added

- Added library parameter [CONCAT_COMPONENT_NAME_WITH_PARENT](globals.md#parameters_packml_base)
- Added Protected Methods for ModeChanged() and StateChanged() in [FB_PackML_BaseModule](functionblocks.md#fb_packml_basemodule)
- Added possibility for independent Mode change via DisableSubModuleModeChange. [I_PackML_BaseModule](interfaces.md#i_packml_basemodule)

### Fixed

- Added Name of Component which raised error in AbortImmediateError()

## [3.2.5] - 2023-09-07

### Added

- Added library parameter [CONCAT_SUBMODULE_NAME_WITH_PARENT](globals.md#parameters_packml_base)

## [3.2.4] - 2023-08-11

### Added

- Added library parameter [COMPONENT_NAME_DELIMETER](globals.md#parameters_packml_base)
- Added library parameter [SUBMODULE_NAME_DELIMETER](globals.md#parameters_packml_base)

### Fixed

- FB_ControlSource was inhibiting Stop commands when module was in Idle state.

## [3.2.3] - 2023-08-02

### Fixed

- Optimized message filtering logic on Trace() functions

## [3.2.2] - 2023-07-27

### Added

- Added RegisterComponent() and RegisterSubmodule() methods to FB_PackML_BaseModule

## [3.2.1] - 2023-06-29

### Added

- I_BaseFB now support the use of __SYSTEM.IQueryInterface to allow the use of the __QUERYINTERFACE operator

## [3.2.0] - 2023-06-02

### Added

- Added library parameter [ALLOW_DUPLICATE_SEQUENTIAL_MESSAGES](globals.md#parameters_tracing)
- Added basic testing VISUs that can be connected to modules for rapid testing and debug
- Added license file to project (MIT License)

### Changed

- By default, Trace() messages sent are filtered if the previous message is identical to the next one. This helps with the flooding of the message log if, for instance, the logic is stuck in a state where messages are being sent. See [ALLOW_DUPLICATE_SEQUENTIAL_MESSAGES](globals.md#parameters_tracing).

## [3.1.1] - 2023-05-08

### Changed

- Removed all references to Tc3_System library

## [3.1.0] - 2023-04-14

### Added

- Added FB_ControlSource
- Added contents of SPT_PackML_Base library as part of consolidation effort
- Added contents of SPT_ComponentBase library as part of consolidation effort
- Added contents of SPT_Tracing library as part of consolidation effort

## [3.0.2] - 2023-02-15

### Fixed

- Updated FB_BaseFB.TraceWithJson() to correctly call AddEntryWithJson()

## [3.0.1] - 2022-10-05

### Added

- Added Trace() method to FB_BaseFB
- Added Marker() method to FB_BaseFB
- Added TraceWithJson() method to FB_BaseFB

## [3.0.0] - 2022-10-05

### Added

- Initial release
