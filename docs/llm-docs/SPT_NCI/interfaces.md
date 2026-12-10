---
title: "Interfaces"
category: "SPT_NCI"
source_html: "SPT_NCI/interfaces.html"
symbols: ["I_NciChannel", "I_NciBase"]
---

# Interfaces

## I_NciChannel

Connection to Nci Channel, access to Channel IO via this interface.

Function and further components which need the Channel IO shall be accessing it via this interface.

### Properties

| **Property** | **Type** | **Access** | **Description** |
| --- | --- | --- | --- |
| Channel | [ST_NciChannel](duts.md#ST_NciChannel) | GET | Get reference of Channel IO |

## I_NciBase

Interface for basic NCI functions as Load/Start and Stop Interpreter.

All commands return `TRUE` if command was accepted.

### Properties

| **Property** | **Type** | **Access** | **Description** |
| --- | --- | --- | --- |
| ProgramPath | String | GET/SET | Program Path for .nc file to load |
| Override | UDINT | SET | Override in 0..1000000 (0..100%) |
| Jerk | LREAL | SET | Jerk for E-Stop deceleration |
| Deceleration | LREAL | SET | Deceleration for E-Stop |
| InterpreterState | UINT | GET | Feedback interpreter state |
| IsHandshake | BOOL | GET | Feedback if handshake M-Code is active |
| GetHskMFunction | INT | GET | Get number of handshake M-Code |
| GroupIsBuilt | BOOL | GET | NCI Group is built |
| BlockSearchStartPosition | [ST_ItpBlockSearchStartPosition](https://infosys.beckhoff.com/english.php?content=../content/1033/tcnci/1384178571.html&id=) | GET | Startposition when blocksearch was executed |

### Methods

| **Method** | **Return Type** | **Description** |
| --- | --- | --- |
| BuildNciGroup | BOOL | Build Nci group with assigned AxisIds. Uses [CfgBuildExt3DGroup](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3283105291.html&id=) |
| LoadNciProgram | BOOL | Loads .nc file from `ProgramPath` into interpreter. Uses [ItpLoadProgEx](https://infosys.beckhoff.com/english.php?content=../content/1033/tcnci/471189771.html&id=) |
| DissolveNciGroup | BOOL | Dissolve built Nci group. Uses [CfgReconfigGroup](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3283175691.html&id=) |
| InterpreterStart | BOOL | Start interpreter execution. Uses [ItpStartStopEx](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3286293515.html&id=) |
| InterpreterStop | BOOL | Stop interpreter execution. Uses [ItpStartStopEx](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3286293515.html&id=) |
| InterpreterStopOnPath | BOOL | Stop movement on path, enables the possibility of resume. Uses [ItpEstopEx](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3284240907.html&id=) |
| ResumeAfterEstop | BOOL | Resumes movement after Stop on Path. Uses [ItpStepOnAfterEStopEx](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3286346507.html&id=) |
| EnableRetrace | BOOL | Enable the possibility of retracing on path. Uses [ItpEnableFeederBackup](https://infosys.beckhoff.com/english.php?content=../content/1033/tcnci/471224971.html&id=) |
| RetraceBackward | BOOL | Retrace on path. Uses [ItpRetraceMoveBackward](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3286799627.html&id=) |
| RetraceForward | BOOL | Retrace on path. Uses [ItpRetraceMoveForward](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3286871307.html&id=) |
| IsFastMFunction | BOOL | Query for active fast M-Code. If AutoReset is set to `TRUE` the function is reset in next cycle. Uses [ItpIsFastMFunc](https://infosys.beckhoff.com/english.php?content=../content/1033/tcnci/471185163.html&id=) |
| ConfirmHsk | BOOL | Confirms Handshake M-Code. Uses [ItpConfirmHsk](https://infosys.beckhoff.com/english.php?content=../content/1033/tcnci/471154443.html&id=) |
| BlockSearch | BOOL | Executes block search in .nc file. Uses [ItpBlocksearch](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3284021387.html&id=) |
| SetSearchOptionFlags | BOOL | Configuration for Blocksearch. [St_ItpBlockSearchOptions](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3284021387.html&id=) |
| StepOnAfterBlocksearch | BOOL | Activates the block of the .nc file which was searched and found, starts the interpreter. Uses [ItpStepOnAfterBlocksearch](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5100_tc3_nc_i/3284021387.html&id=) |
