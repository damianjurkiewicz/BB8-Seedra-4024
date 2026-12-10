---
title: "Data Types"
category: "SPT_Kinematic"
source_html: "SPT_Kinematic/duts.html"
symbols: ["E_KinematicDOF", "E_AcsJoint", "E_McsAxis", "ST_KinematicPosition", "ST_KinematicMotionParameter", "ST_KinematicMotionParameterValues", "ST_BasePoint", "ST_KinematicComponentAmp_CmGroupState", "ST_AmpPoint", "ST_CamTableSlaveDynamics"]
---

# DUTs

## ENUMs

#### E_KinematicDOF

```iecst
{attribute 'qualified_only'}
{attribute 'strict'}
TYPE E_KinematicDOF :
(
    eKinematicDOF_2 := 2, //
    eKinematicDOF_3 := 3, //
    eKinematicDOF_4 := 4, // 
    eKinematicDOF_5 := 5, // 
    eKinematicDOF_6 := 6, //
    eKinematicDOF_Max := 7 // 
);
END_TYPE
```

### E_AcsJoint

```iecst
{attribute 'qualified_only'}
TYPE E_AcsJoint :
(
    Joint_1 := 1,
    Joint_2 := 2,
    Joint_3 := 3,
    Joint_4 := 4,
    Joint_5 := 5,
    Joint_6 := 6
);
END_TYPE
```

### E_McsAxis

```iecst
{attribute 'qualified_only'}
TYPE E_McsAxis :
(
    X := 1,
    Y := 2,
    Z := 3,
    Rot1 := 4, // C1, Rx,..
    Rot2 := 5, // C2, Ry,..
    Rot3 := 6 // C3, Rz,..
);
END_TYPE
```

## STRUCTs

### ST_KinematicPosition

```iecst
TYPE ST_KinematicPosition :
STRUCT
    ACS : ARRAY[1..8] OF LREAL;
    MCS : ARRAY[1..8] OF LREAL;
END_STRUCT
END_TYPE
```

### ST_KinematicMotionParameter

```iecst
TYPE ST_KinematicMotionParameter :
STRUCT
    Acs : ARRAY[1..KINEMATIC_CONSTANTS.DEGREES_OF_FREEDOM] OF ST_KinematicMotionParameterValues;
    Mcs : ARRAY[1..KINEMATIC_CONSTANTS.DEGREES_OF_FREEDOM] OF ST_KinematicMotionParameterValues;
END_STRUCT
END_TYPE
```

### ST_KinematicMotionParameterValues

```iecst
TYPE ST_KinematicMotionParameterValues :
STRUCT
    Position            : LREAL;
    Acceleration        : LREAL;
    Deceleration        : LREAL;
    Jerk                : LREAL;
END_STRUCT
END_TYPE
```

### ST_BasePoint

```iecst
TYPE ST_BasePoint :
STRUCT
    AcsPosition : ARRAY[1..KINEMATIC_CONSTANTS.DEGREES_OF_FREEDOM_MAX] OF LREAL;
END_STRUCT
END_TYPE
```

### ST_KinematicComponentAmp_CmGroupState

```iecst
TYPE ST_KinematicComponentAmp_CmGroupState :
    STRUCT
            McToPlcCm                   : CDT_MCTOPLC_GROUP_CM;
            GroupBuilt                  : BOOL;
            GroupMoving                 : BOOL;
            GroupHoming                 : BOOL;
            GroupErrorStop              : BOOL;
            GroupNotReady               : BOOL;
            GroupStandby                : BOOL;
            GroupStopping               : BOOL;
            GroupDisabled               : BOOL;
            GroupTrackingInSync         : BOOL;
            GroupTrackingActive         : BOOL;
            GroupTrackingCommandAborted : BOOL;
            AllAxesStanding             : BOOL;
            ConstantVelocity            : BOOL;
            Accelerating                : BOOL;
            Decelerating                : BOOL;
            InPosition                  : BOOL;
            Error                       : BOOL;
            ErrorId                     : UDINT;
    END_STRUCT
END_TYPE
```

### ST_AmpPoint

Advanced Motion Pack Space Point incl. required parameter for move. This struct can be used to create Machine Point Management System (e.g. Teaching).

```iecst
TYPE ST_AmpPoint EXTENDS ST_BasePoint :
STRUCT
    CircularMove            : ST_AmpPointCircular;                                                      
    Velocity                : MC_LREAL := MC_INVALID;
    Acceleration            : MC_LREAL := MC_DEFAULT;
    Deceleration            : MC_LREAL := MC_DEFAULT;
    Jerk                    : MC_LREAL := MC_DEFAULT;
    BufferMode              : MC_BUFFERMODE := MC_BUFFER_MODE.mcAborting;
    TransitionMode          : MC_TRANSITION_MODE := mcTransModeNone; 
    TransitionParameter     : ARRAY[1..2] OF LREAL;
    TransitionParameterCount: UDINT;
    InvokeId                : UDINT;
END_STRUCT
END_TYPE

TYPE ST_AmpPointCircular :
STRUCT
    CircMode                : MC_CIRC_MODE;
    AuxPoint                : ARRAY[1..3] OF MC_LREAL;
    PathChoice              : MC_CIRC_PATHCHOICE;
END_STRUCT
END_TYPE
```

> **WARNING**
>
> BufferMode and [TransitionMode](https://infosys.beckhoff.com/english.php?content=../content/1033/tf5400_tc3_advanced_motion_pack/8403043979.html&id=9115801577672301435) are dependent on each other. ![](../../SPT_Kinematic/BufferMode.png)

> **INFORMATION**
>
> Linear Parameter Detail:
>
> ![](../../SPT_Kinematic/LinearParameter.png)
>
> Circular Parameter Detail:
>
> ![](../../SPT_Kinematic/CircularParameter.png)

### ST_CamTableSlaveDynamics

```iecst
TYPE ST_CamTableSlaveDynamics :
    STRUCT
        SlavePosition     : LREAL;
        SlaveVelocity     : LREAL;
        SlaveAcceleration : LREAL;
    END_STRUCT
END_TYPE
```
