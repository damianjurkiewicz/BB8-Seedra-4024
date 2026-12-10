---
title: "Data Types"
category: "SPT_Base_Types"
source_html: "SPT_Base_Types/duts.html"
symbols: ["E_AlarmResponse", "E_PMLUnitMode", "ST_ComponentBase_HMI", "ST_ComponentBase_Config", "ST_ComponentBase_Command", "ST_ComponentBase_Status", "ST_PackMLBaseModule_HMI", "ST_PackMLBaseModule_Config", "ST_PackMLBaseModule_Command", "ST_PackMLBaseModule_Status", "ST_PackML_Control", "ST_PackML_Control_Simplified"]
---

# Data Types

## ENUMs

### E_AlarmResponse

```iecst
{attribute 'qualified_only'}
{attribute 'strict'}
TYPE E_AlarmResponse : (
        Abort_ImmediateError,
        Abort_Immediate,
        Stop_Immediate,
        Stop_Controlled,
        Hold_Immediate,
        Hold_Controlled,
        Suspend_Immediate,
        Suspend_Controlled,
        NoResponse
    );
END_TYPE
```

### E_PMLUnitMode

**[SPT V4]**

```iecst
TYPE E_PMLUnitMode : (
        Invalid      := 0,
        Production   := 1,
        Maintenance  := 2,
        Manual       := 3,
        UserMode1    := 4,
        UserMode2    := 5,
        UserMode3    := 6,
        UserMode4    := 7,
        UserMode5    := 8,
        UserMode6    := 9,
        UserMode7    := 10,
        UserMode8    := 11,
        UserMode9    := 12,
        UserMode10   := 13,
        UserMode11   := 14,
        UserMode12   := 15,
        UserMode13   := 16,
        UserMode14   := 17,
        UserMode15   := 18,
        UserMode16   := 19,
        UserMode17   := 20,
        UserMode18   := 21,
        UserMode19   := 22,
        UserMode20   := 23,
        UserMode21   := 24,
        UserMode22   := 25,
        UserMode23   := 26,
        UserMode24   := 27,
        UserMode25   := 28,
        UserMode26   := 29,
        UserMode27   := 30,
        UserMode28   := 31
    ) DINT;
END_TYPE
```

**[SPT V3]**

```iecst
TYPE E_PMLUnitMode : (
        ePMLUnitMode_Invalid     := 0,
        ePMLUnitMode_Production  := 1,
        ePMLUnitMode_Maintenance := 2,
        ePMLUnitMode_Manual      := 3,
        ePMLUnitMode_UserMode1   := 4,
        ePMLUnitMode_UserMode2   := 5,
        ePMLUnitMode_UserMode3   := 6,
        ePMLUnitMode_UserMode4   := 7,
        ePMLUnitMode_UserMode5   := 8,
        ePMLUnitMode_UserMode6   := 9,
        ePMLUnitMode_UserMode7   := 10,
        ePMLUnitMode_UserMode8   := 11,
        ePMLUnitMode_UserMode9   := 12,
        ePMLUnitMode_UserMode10  := 13,
        ePMLUnitMode_UserMode11  := 14,
        ePMLUnitMode_UserMode12  := 15,
        ePMLUnitMode_UserMode13  := 16,
        ePMLUnitMode_UserMode14  := 17,
        ePMLUnitMode_UserMode15  := 18,
        ePMLUnitMode_UserMode16  := 19,
        ePMLUnitMode_UserMode17  := 20,
        ePMLUnitMode_UserMode18  := 21,
        ePMLUnitMode_UserMode19  := 22,
        ePMLUnitMode_UserMode20  := 23,
        ePMLUnitMode_UserMode21  := 24,
        ePMLUnitMode_UserMode22  := 25,
        ePMLUnitMode_UserMode23  := 26,
        ePMLUnitMode_UserMode24  := 27,
        ePMLUnitMode_UserMode25  := 28,
        ePMLUnitMode_UserMode26  := 29,
        ePMLUnitMode_UserMode27  := 30,
        ePMLUnitMode_UserMode28  := 31
    ) DINT;
END_TYPE
```

## STRUCTs

### ST_ComponentBase_HMI

```iecst
TYPE ST_ComponentBase_HMI :
    STRUCT
        Config  : ST_ComponentBase_Config;
        Command : ST_ComponentBase_Command;
        Status  : ST_ComponentBase_Status;
    END_STRUCT
END_TYPE
```

### ST_ComponentBase_Config

```iecst
TYPE ST_ComponentBase_Config :
    STRUCT
        Name : STRING;
    END_STRUCT
END_TYPE
```

### ST_ComponentBase_Command

```iecst
TYPE ST_ComponentBase_Command :
    STRUCT
        SimulatedOperation : BOOL;
        StandardOperation  : BOOL;
        Reset              : BOOL;
    END_STRUCT
END_TYPE
```

### ST_ComponentBase_Status

```iecst
TYPE ST_ComponentBase_Status :
    STRUCT
        InSimulation        : BOOL;
        Busy                : BOOL;
        Error               : BOOL;
        ErrorID             : UDINT;
        HMIControlAvailable : BOOL; //Set TRUE *FROM PLC* when HMI requests can be processed
    END_STRUCT
END_TYPE
```

### ST_PackMLBaseModule_HMI

```iecst
TYPE ST_PackMLBaseModule_HMI :
    STRUCT
        Config  : ST_PackMLBaseModule_Config;
        Command : ST_PackMLBaseModule_Command;
        Status  : ST_PackMLBaseModule_Status;
    END_STRUCT
END_TYPE
```

### ST_PackMLBaseModule_Config

```iecst
TYPE ST_PackMLBaseModule_Config :
    STRUCT
        Name            : STRING;       //Human-readable module name for user-side messaging
        LogStateChanges : BOOL := TRUE; //Toggle to permit or suppress state change logging (Should be tied to HMI setting to optionally reduce event logger clutter)
        LogModeChanges  : BOOL := TRUE; //Toggle to permit or suppress state change logging (Should be tied to HMI setting to optionally reduce event logger clutter)
        ModeNames       : ARRAY[0..31] OF STRING;
    END_STRUCT
END_TYPE
```

### ST_PackMLBaseModule_Command

**[SPT V4]**

```iecst
TYPE ST_PackMLBaseModule_Command :
    STRUCT
        Mode               : E_PMLUnitMode              := Parameters_PackML_Base.UNIT_MODE_DEFAULT;
        State              : Tc3_PackML_V3.E_PMLCommand := Parameters_PackML_Base.UNIT_STATE_DEFAULT;
        ActivateStateLog   : BOOL; //HMI requests to enable the module
        DeactivateStateLog : BOOL; //HMI requests to disable the module
        ActivateModeLog    : BOOL; //HMI requests to enable the module
        DeactivatModeLog   : BOOL; //HMI requests to disable the module
    END_STRUCT
END_TYPE
```

**[SPT V3]**

```iecst
TYPE ST_PackMLBaseModule_Command :
    STRUCT
        Mode               : E_PMLUnitMode              := Parameters_PackML_Base.UNIT_MODE_DEFAULT;
        State              : Tc3_PackML_V2.E_PMLCommand := Parameters_PackML_Base.UNIT_STATE_DEFAULT;
        ActivateStateLog   : BOOL; //HMI requests to enable the module
        DeactivateStateLog : BOOL; //HMI requests to disable the module
        ActivateModeLog    : BOOL; //HMI requests to enable the module
        DeactivatModeLog   : BOOL; //HMI requests to disable the module
    END_STRUCT
END_TYPE
```

### ST_PackMLBaseModule_Status

**[SPT V4]**

```iecst
TYPE ST_PackMLBaseModule_Status :
    STRUCT
        Busy                : BOOL;
        Error               : BOOL;
        ErrorID             : UDINT;
        Mode                : E_PMLUnitMode;
        State               : Tc3_PackML_V3.E_PMLState;
        HMIControlAvailable : BOOL;
    END_STRUCT
END_TYPE
```

**[SPT V3]**

```iecst
TYPE ST_PackMLBaseModule_Status :
    STRUCT
        Busy                : BOOL;
        Error               : BOOL;
        ErrorID             : UDINT;
        Mode                : E_PMLUnitMode;
        State               : Tc3_PackML_V2.E_PMLState;
        HMIControlAvailable : BOOL;
    END_STRUCT
END_TYPE
```

### ST_PackML_Control

```iecst
TYPE ST_PackML_Control :
    STRUCT
        CurrentMode      : E_PMLUnitMode;
        ModeCommand      : E_PMLUnitMode;
        CurrentState     : E_PMLState;
        StateCommand     : E_PMLCommand;
        ModeNames        : ARRAY[0..31] OF STRING;
        ModeCommandLast  : E_PMLUnitMode;
        StateCommandLast : E_PMLCommand;
    END_STRUCT
END_TYPE
```

### ST_PackML_Control_Simplified

```iecst
TYPE ST_PackML_Control_Simplified :
    STRUCT
        ResetPermissive     : BOOL;
        StartPermissive     : BOOL;
        StopPermissive      : BOOL;
        ResetPressed AT %I* : BOOL;
        StartPressed AT %I* : BOOL;
        StopPressed  AT %I* : BOOL;
    END_STRUCT
END_TYPE
```
