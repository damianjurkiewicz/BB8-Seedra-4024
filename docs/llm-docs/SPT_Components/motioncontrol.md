---
title: "Motion Control"
category: "SPT_Components"
source_html: "SPT_Components/motioncontrol.html"
symbols: ["FB_Component_BasicAxis", "FB_Component_BasicSlaveAxis", "FB_Component_CamSlaveAxis", "ST_AxisBase_HMI", "ST_AxisBase_Command", "ST_AxisBase_Config", "ST_AxisBase_Status"]
---

# Motion Control

## Function Blocks

### FB_Component_BasicAxis

```iecst
FUNCTION_BLOCK FB_Component_BasicAxis EXTENDS FB_ComponentBase IMPLEMENTS I_BasicAxis
```

Wrapper function block adding `I_ComponentBase` properties and methods to `FB_BasicAxis`. All motion method calls have the same signature as `FB_BasicAxis`.

> **NOTE**
>
> See also: - [I_ComponentBase](../SPT_Base_Types/interfaces.md#i_componentbase) - [I_BasicAxis](../SPT_MotionControl/interfaces.md#i_basicaxis)

### FB_Component_BasicSlaveAxis

```iecst
FUNCTION_BLOCK FB_Component_BasicSlaveAxis EXTENDS FB_ComponentBase IMPLEMENTS I_BasicAxis
```

Wrapper function block adding `I_ComponentBase` properties and methods to `FB_BasicSlaveAxis`. All motion method calls have the same signature as `FB_BasicAxis` and `FB_BasicSlaveAxis`.

> **NOTE**
>
> See also: - [I_ComponentBase](../SPT_Base_Types/interfaces.md#i_componentbase) - [I_BasicAxis](../SPT_MotionControl/interfaces.md#i_basicaxis) - [I_BasicSlaveAxis](../SPT_MotionControl/interfaces.md#i_basicslaveaxis)

### FB_Component_CamSlaveAxis

```iecst
FUNCTION_BLOCK FB_Component_CamSlaveAxis EXTENDS FB_ComponentBase IMPLEMENTS I_CamSlaveAxis
```

Wrapper function block adding `I_ComponentBase` properties and methods to `FB_CamSlaveAxis`. All motion method calls have the same signature as `FB_BasicAxis` and `FB_CamSlaveAxis`.

> **NOTE**
>
> See also: - [I_ComponentBase](../SPT_Base_Types/interfaces.md#i_componentbase) - [I_BasicAxis](../SPT_MotionControl/interfaces.md#i_basicaxis) - [I_CamSlaveAxis](../SPT_MotionControl/interfaces.md)

## DUTs

### ST_AxisBase_HMI

```iecst
TYPE ST_AxisBase_HMI :
    STRUCT
        Config  : ST_AxisBase_Config;
        Command : ST_AxisBase_Command;
        Status  : ST_AxisBase_Status;
    END_STRUCT
END_TYPE
```

### ST_AxisBase_Command

```iecst
TYPE ST_AxisBase_Command :
    STRUCT
        JogFast_Forward  : BOOL;
        JogFast_Backward : BOOL;
        JogSlow_Forward  : BOOL;
        JogSlow_Backward : BOOL;
    END_STRUCT
END_TYPE
```

### ST_AxisBase_Config

```iecst
TYPE ST_AxisBase_Config :
    STRUCT

    END_STRUCT
END_TYPE
```

### ST_AxisBase_Status

```iecst
TYPE ST_AxisBase_Status :
    STRUCT
        Enabled              : BOOL;
        InPosition           : BOOL;
        Stopped              : BOOL;
        Coupled              : BOOL;
        SetPosition          : LREAL;
        SetPositionModulo    : LREAL;
        SetVelocity          : LREAL;
        SetAcceleration      : LREAL;
        ActualPosition       : LREAL;
        ActualPositionModulo : LREAL;
        ActualVelocity       : LREAL;
        ActualAcceleration   : LREAL;
        ActualTorque         : LREAL;
        PositionLag          : LREAL;
    END_STRUCT
END_TYPE
```
