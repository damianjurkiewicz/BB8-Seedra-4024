---
title: "Globals/Parameters"
category: "SPT_XTS"
source_html: "SPT_XTS/globals.html"
symbols: ["Parameters_XTS"]
---

# Globals/Parameters

## Parameters

### Parameters_XTS

| **Parameter** | **Type** | **Default** | **Description** |
| --- | --- | --- | --- |
| ALLOW_UNLINKED_MOVER_NC_AXES | BOOL | FALSE | Allows internal FB_XTS_Mover FBs to skip checking for linked NC axes during initialization |
| ENABLE_DEBUG_TRACING | BOOL | FALSE | Allow debug messages to be emitted to trace log |
| STATIONCOLOR_DEFAULT_GETMOVERS | [E_Colors_ARGB](duts.md#e_colors_argb) | E_Colors_ARGB.Yellow | XTS Viewer station color during GetMovers state |
| STATIONCOLOR_DEFAULT_INPROCESS | [E_Colors_ARGB](duts.md#e_colors_argb) | E_Colors_ARGB.Red | XTS Viewer station color during InProcess state |
| STATIONCOLOR_DEFAULT_RELEASEMOVERS | [E_Colors_ARGB](duts.md#e_colors_argb) | E_Colors_ARGB.Green | XTS Viewer station color during ReleaseMovers state |

> **WARNING: XPU generates a lot of trace messages**
>
> `FB_Component_XPU` generates a great deal of trace messages when `ENABLE_DEBUG_TRACING` is `TRUE`. Eventually (after many thousands of messages) this can cause instability in XAE/Visual Studio due in part to the Errors List window also receiving these messages.
>
> **These trace messages are very helpful for debugging systems but should be disabled in production.**

## GVLs

### XTS

```iecst
{attribute 'qualified_only'}
VAR_GLOBAL
    Environment              : Tc3_XTS_Utility.FB_TcIoXtsEnvironment;
    XTSEnvironmentConfig     : ST_XtsEnvironmentConfiguration := (bEnableInitXPU := TRUE, bEnableInitCaGroup := TRUE, bEnableInitInfoServer := TRUE);
    InitializationInProgress : BOOL;
    InitializationComplete   : BOOL;
    XPUCount                 : UINT;
    XPUOIDs                  : REFERENCE TO ARRAY[1..TcIoXtsEnvironmentParameterList.MaxXtsProcessingUnits] OF OTCID;
    InfoServerCount          : UINT;
    InfoServerOIDs           : REFERENCE TO ARRAY[1..TcIoXtsEnvironmentParameterList.MaxXtsInfoServer] OF OTCID;
    InfoStationCounts        : ARRAY[1..TcIoXtsEnvironmentParameterList.MaxXtsInfoServer] OF UDINT;
    ipInfoServer             : ARRAY[1..TcIoXtsEnvironmentParameterList.MaxXtsInfoServer] OF I_TcIoXtsInfoServer;
    ipInfoStations           : ARRAY[1..TcIoXtsEnvironmentParameterList.MaxXtsInfoServer, 1..TcIoXtsEnvironmentParameterList.MaxXtsInfoStation] OF I_TcIoXtsInfoServerInfoStation;
    CAGroupCount             : UINT;
    CAGroupOIDs              : REFERENCE TO ARRAY[1..TcIoXtsEnvironmentParameterList.MaxXtsCaGroup] OF OTCID;
END_VAR
```

> **NOTE**
>
> See also: [FB_TcIoXtsEnvironment](https://infosys.beckhoff.com/english.php?content=../content/1033/tc3_xts_utility/12463048971.html&id=), [ST_XtsEnvironmentConfiguration](https://infosys.beckhoff.com/content/1033/tc3_xts_utility/12463057035.html?id=5193217696454009146), [I_TcIoXtsInfoServer](https://infosys.beckhoff.com/content/1033/tc3_xts_utility/12472823051.html?id=1144155624371449456), [I_TcIoXtsInfoServerInfoStation](https://infosys.beckhoff.com/content/1033/tc3_xts_utility/12472979851.html?id=1604359643187037616).

> **WARNING: Do not modify these variables!**
>
> The variables in the `XTS` GVL are used internally by `FB_Component_XPU`. Changing the values of any of these variables will only end in disaster or at best instability.
