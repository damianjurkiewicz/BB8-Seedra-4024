---
title: "QuickStart"
category: "SPT_XTS"
source_html: "SPT_XTS/quickstart.html"
symbols: ["FB_Machine"]
---

# QuickStart

## Intial Setup

This process can take a few different paths, but the end goal is to have the XTS system laid out in your TwinCAT project. This layout should include:

- Realtime Configuration
- PLC Task
- XTS Task(s) (250us cycle time)
- Proper core allocation
- TcCOM Objects
- XPU - Parts, Tracks, Movers
- InfoServer - Station definitions including stop positions
- NC Configuration
- Collision Avoidance TcCOM object
  - Track length matching XPU track length
- Mover Axes with correct SoftDrive configuration/links
- EtherCAT configuration
- Motor modules as children of EtherCAT masters
- Masters may be disabled for execution in simulation mode
- Distributed clock timing checked and correct

### Simulation Mode

Hardware configuration for simulation mode can be easily built using the XTS Simulation Builder:

![image](../../SPT_XTS/232121313-883b219f-866d-4e24-a44e-e72417e4bace.png)

#### No TwinCAT project loaded

The simulation builder includes template options for quickly building common track layouts:

![image](../../SPT_XTS/232121334-40dae44e-f1ca-4cf5-8348-ede38fc07023.png)

#### Adding XTS to existing TwinCAT project

Use Modify Projects to build a track layout by hand and add it to an existing TwinCAT project

![image](../../SPT_XTS/232121350-716ed7fd-be74-45cc-ae88-b4d5e00226b3.png)

> **NOTE: When adding movers, use the XTS SoftDrive option**
>
> ![image](../../SPT_XTS/XTS_SoftDrive.png)

### Hardware in hand

If running on real XTS hardware, refer to [InfoSys](https://infosys.beckhoff.com/content/1033/xts_installation_und_konfiguration/10483531403.html?id=5752319626197690400) for detailed configuration steps.

## CA Group Configration

A collision avoidance group object must be added to the NC configuration:

![image](../../SPT_XTS/232121380-a3ac5469-f76b-4dfd-9854-b69fcaf35a81.png)

![image](../../SPT_XTS/232121400-efbe566c-03f3-45b3-8b11-76d745a6fb6a.png)

CA group must be parameterized. Rail length must match the actual XTS track length:

![image](../../SPT_XTS/232121417-710eeb03-6903-4c7d-989f-d3a46572d3bc.png)

## Application Programming

This example will use the SPT PackML method of machine organization and programming but realize that there is no formal requirement for PackML to be involved to use the XTS component.

The steps below assume the following configuration, but can be easily adapted to suit a variety of different setups: - 3000 MM oval-shaped track using clothoid ends - 1 Part - 1 Track - 10 Movers - 4 Stations - Station 1: Queue - Station 2: SimpleStation, 1 stop position - Station 3: Queue - Station 4: SimpleStation, 1 stop position

![image](../../SPT_XTS/232121436-4307efbf-1fd1-42bf-8e25-43384e29ca2b.png)

**Add a PLC project and reference the required libraries:** - SPT Base Types - SPT XTS - Tc3_XTS_Utility - Tc3_PackML_V2

### FB_Machine

Create a function block `FB_Machine` which extends `FB_PackML_BaseModule`. Instantiate `FB_Component_XPU` and station equipment modules. Create configuration structures for each of the stations as well as an array for assigning the station instances to the XPU during initialization. This function block will serve as our Machine Module, or the root of the control structure. 1 2 3 4 5 6 7 8 9 10 11 12 13`FUNCTION_BLOCK FB_Machine EXTENDS FB_PackML_BaseModule VAR XPU : FB_Component_XPU := (Name := 'XPU 1', Stations := ipStations, MoverAssignmentStorageLocation := E_MoverAssignmentRecoverySource.eMoverAssignmentRecoverySource_NoBackup); Station1 : FB_XTS_QueueStation; Station2 : FB_XTS_SimpleStation; Station3 : FB_XTS_QueueStation; Station4 : FB_XTS_SimpleStation; StationConfig_Station1 : ST_XTSStationConfig; StationConfig_Station2 : ST_XTSStationConfig; StationConfig_Station3 : ST_XTSStationConfig; StationConfig_Station4 : ST_XTSStationConfig; ipStations : ARRAY[0..TcIoXtsEnvironmentParameterList.MaxXtsInfoServer * TcIoXtsEnvironmentParameterList.MaxXtsInfoStation] OF I_XTS_ApplicationStation; END_VAR`

#### Method Overrides

We must have an initialize routine to make some assignments and to perform some setup tasks. `FB_PackML_BaseModule` already has an `Initialize()` method that we can override. We must also override some of the acting state methods of `FB_PackML_BaseModule` in order to modify the default behavior. `Aborting()`, `Clearing()`, `Resetting()`, and `Stopping()` should be overriden.

##### Initialize()

Basic parameterization and assignment are done in the `Initialize()` method. Note in particular the lines `StationConfig_Station1.IsAQueueStation := TRUE;` and `StationConfig_Station3.IsAQueueStation := TRUE;`. These bits indicate to the XPU component that during a cold start with no mover assignment backup data source, stations 1 and 3 are candidates for serving as a starting point where movers will be sorted and assigned to.

```iecst
METHOD PROTECTED Initialize : BOOL;

ipComponents[1] := XPU;
ipSubModules[1] := Station1;
ipSubModules[2] := Station2;
ipSubModules[3] := Station3;
ipSubModules[4] := Station4;
ipStations[1] := Station1;
ipStations[2] := Station2;
ipStations[3] := Station3;
ipStations[4] := Station4;
Station1.Config := StationConfig_Station1;
Station2.Config := StationConfig_Station2;
Station3.Config := StationConfig_Station3;
Station4.Config := StationConfig_Station4;
StationConfig_Station1.IsAQueueStation   := TRUE;
StationConfig_Station1.Dynamics.Velocity := 500;
StationConfig_Station2.Dynamics.Velocity := 500;
StationConfig_Station3.IsAQueueStation   := TRUE;
StationConfig_Station3.Dynamics.Velocity := 500;
StationConfig_Station4.Dynamics.Velocity := 500;
XPU.Stations := ipStations;
Initialize := SUPER^.Initialize();
```

##### Aborting()

The default behavior of `Aborting()` does not know anything about the XPU's `Disable()` method. Here we first disable the XPU component if required and then allow the base `Aborting()` method to continue with the rest of the equipment modules and components. 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15`METHOD PROTECTED Aborting CASE SequenceState OF 0: IF XPU.State = E_XTSState.eXTSState_Enabled OR XPU.State = E_XTSState.eXTSState_Disabling THEN IF XPU.Disable() THEN SequenceState := SequenceState + 10; END_IF ELSIF XPU.State = E_XTSState.eXTSState_Disabled OR XPU.State = E_XTSState.eXTSState_Error THEN SequenceState := SequenceState + 10; END_IF 10: SUPER^.Aborting(); END_CASE`

##### Clearing()

The default behavior of `Clearing()` does not call `Reset()` on components that do not have errors. Because mover assignment recovery is triggered by the `Reset()` method, we must make sure it is called regardless of error state. Default behavior can resume afterward. 1 2 3 4 5 6 7 8 9 10 11`METHOD PROTECTED Clearing CASE SequenceState OF 0: IF XPU.Reset() THEN SequenceState := SequenceState + 10; END_IF 10: SUPER^.Clearing(); END_CASE`

##### Resetting()

Similar to the case of `Aborting()` above, the XPU has an `Enable()` method which builds the CA group, enables mover axis, etc. which much be called.

```iecst
METHOD PROTECTED Resetting

CASE SequenceState OF
    0:
        IF XPU.Enable() THEN
            SequenceState := SequenceState + 10;
        END_IF

    10:
        SUPER^.Resetting();
END_CASE
```

##### Stopping()

The default behavior of `Stopping()` only handles issuing a stop command to equipment modules. We also want to disable the XPU component after reaching this state.

```iecst
METHOD PROTECTED Stopping
VAR
  i : UDINT;
  SubModulesReady : BOOL := TRUE;
END_VAR
```

```iecst
CASE SequenceState OF
    0:
        // Send stop command to all sub modules
        FOR i := 1 TO NumberOfSubModules DO
            ipSubModules[i].StateCommand := ePMLCommand_Stop;
        END_FOR

        FOR i := 1 TO NumberOfSubModules DO
            SubModulesReady := SubModulesReady AND (ipSubModules[i].CurrentState = ePMLState_Stopped OR ipSubModules[i].CurrentState = ePMLState_Aborted);
        END_FOR

        IF SubModulesReady THEN
            SequenceState := SequenceState + 10;
        END_IF

    10:
        IF XPU.Disable() THEN
            SequenceState := SequenceState + 10;
        END_IF

    20:
        IF XPU.State = E_XTSState.eXTSState_Disabled THEN
            SequenceState := SequenceState + 10;
        END_IF

    30:
        StateComplete();
END_CASE
```

### MAIN POU

Now that we have created our machine module and overridden the default behavior of `FB_PackML_BaseModule` as required, we can introduce it into the cyclic program logic.

The default PLC project template in TwinCAT XAE will create a `MAIN` POU and attach it to the default PlcTask. This will be the entry point for our program.

Instantiate `FB_Machine` and `FB_ControlSource`. `FB_ControlSource` simply provides a quick and easy means for commanding the machine module to different states and provides feedback on current machine module status.

```iecst
PROGRAM MAIN
VAR
    Machine : FB_Machine;
    ControlSource : FB_ControlSource;
END_VAR
```

We must attach `ControlSource` to the machine module so that it knows what it's controlling. We must also make the calls to `CyclicLogic()` for both our machine module and `ControlSource`:

```
IF _TaskInfo[1].FirstCycle THEN
    Machine.RegisterExternalController(ControlSource);
END_IF

Machine.CyclicLogic();
ControlSource.CyclicLogic();
```

### Linking process data to PLC

At this point you should be able to build the PLC project with no errors. Doing this also will let XAE know of any allocated variables (`%I*`/`%Q*`) in our program and allow us to link them to other TwinCAT modules.

#### NC Axes

The XPU component contains an array of mover function blocks (upper bound set in the `Tc3_XTS_Utility` library `TcIoXtsEnvironmentParameterList.MaxXtsMoversPerXpu`). These must be linked to our NC axes. Note the array starts at index 0 for internal reasons, but mover 0 is never actually used. Start at mover 1.

![image](../../SPT_XTS/232121484-597b5f6a-086f-4f29-8e16-a3ba94c311d0.png)

#### CA Group

The XPU component also contains the necessary `AXES_GROUP_REF` which must be linked to our collision avoidance group TcCOM object.

![image](../../SPT_XTS/232121494-e0e1b2e1-494a-4a3f-baf5-5dd5d64dc0f8.png)

![image](../../SPT_XTS/232121507-8cc8f9b8-14b4-4583-963f-b1f6d3d5bc8a.png)

### Tracing

The XPU component emits a great deal of debug information to the Event Logger, which can be useful for debug. By default, this messaging is turned off in order to not bog down the development environment. During the initial commissioning it can be re-enabled through the library parameters:

![image](../../SPT_XTS/232121535-e7d5538b-5854-450e-b485-14c124319b61.png)

### Results

At this point we should be able to activate the configuration, restart in Run Mode, and Login to the PLC. Adding the following variable to the Watch window gives us convenient place to monitor the progress.

![image](../../SPT_XTS/232121553-06722e14-2647-4ed6-9271-5b7485fae9b8.png)

`ControlSource.MainPMLControl_Simplified.ResetPressed`, `StartPressed`, and `StopPressed` can be toggled manually to advance through the PackML states. These can also be tied to buttons on a Visualization or TwinCAT HMI screen, for example.

### Varying Configurations

In this example, Stations 2 & 4 are type `FB_XTS_SimpleStation`. This example function block includes a property `SimulatedProcessTime` which controls a timer which begins counting when all movers have arrived at their stop position(s) and upon expiration signals the station to release all movers to the next neighbor. A variety of processes can be simulated by varying this time setpoint, as well as defining multiple stop positions using the XTS Configurator.

Stations 1 & 3 are type `FB_XTS_QueueStation`. This example function block includes a property `MaxNumberOfMovers` which controls how many movers are allowed into the station's mover buffer at one time. Note that even though the XTS Configurator allows for multiple stop positions to be defined, `FB_XTS_QueueStation` will only command movers to move to the first stop position. Any other stop positions are ignored.

### Custom Stations

`FB_XTS_SimpleStation` and `FB_XTS_QueueStation` are provided **for reference only**. They represent the most basic types of station logic that may be part of an XTS system. Custom station logic can be implemented from scratch, or with help from inheriting `FB_XTS_StationBase`. `FB_XTS_StationBase` is an `ABSTRACT` function block which contains the basic components that one would use to implement a custom station type.
