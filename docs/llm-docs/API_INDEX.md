# SPT Application Framework — API Symbol Index

Total indexed symbols: **223**

## Getting_Started (4)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `FB_TraceLog` | FunctionBlock | - | [SPT Event Logger.md](Getting_Started/SPT Event Logger.md#fb_tracelog) | Uses FB_TcMessage from the Tc3_EventLogger library and adds further information including a time stamp, and the location (MM, EM, Component) where the message was created. |
| `F_CreateAllEventsInClass` | Function | - | [SPT Event Logger.md](Getting_Started/SPT Event Logger.md#f_createalleventsinclass) | Initializes all instances of FB_TcAlarm within Alarms |
| `F_GetMaxSeverityRaised` | Function | - | [SPT Event Logger.md](Getting_Started/SPT Event Logger.md#f_getmaxseverityraised) | Returns the highest severity level of any events currently raised within Alarms |
| `F_RaiseAlarmWithStringParameters` | Function | - | [SPT Event Logger.md](Getting_Started/SPT Event Logger.md#f_raisealarmwithstringparameters) | Raises event associated with Alarm and passes String_n as arguments for contextual information. |

## V4 Release Notes (4)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `E_PMLProtectedUnitMode` | Enum | - | [BreakingChanges.md](V4 Release Notes/BreakingChanges.md#e_pmlprotectedunitmode) | The enumeration members used within the E_PMLProtectedUnitMode have been given shorter names: |
| `E_PMLUnitMode` | Enum | - | [BreakingChanges.md](V4 Release Notes/BreakingChanges.md#e_pmlunitmode) | The enumeration members used within the E_PMLUnitMode of the SPT Base Types library have been given shorter names: |
| `E_PMLState` | Enum | - | [BreakingChanges.md](V4 Release Notes/BreakingChanges.md#e_pmlstate) | The enumeration members used within the E_PMLState have been given shorter names: |
| `E_PMLCommand` | Enum | - | [BreakingChanges.md](V4 Release Notes/BreakingChanges.md#e_pmlcommand) | The enumeration members used within the E_PMLCommand have been given shorter names: |

## SPT_Base_Types (27)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `I_BaseFB` | Interface | - | [interfaces.md](SPT_Base_Types/interfaces.md#i_basefb) | Defines the most basic functionality of any function block used within the framework |
| `I_CyclicFB` | Interface | (extends `I_BaseFB`) | [interfaces.md](SPT_Base_Types/interfaces.md#i_cyclicfb) | Adds to I_BaseFB the concept of initialization, as well as a unified entry point for cyclical code to be called. You may have collections of I_CyclicFB which are iterated through, calling CyclicLogic() on each. |
| `I_ComponentBase` | Interface | (extends `I_CyclicFB`) | [interfaces.md](SPT_Base_Types/interfaces.md#i_componentbase) | Defines basic required functionality for component-level function blocks |
| `I_PackML_BaseModule` | Interface | (extends `I_CyclicFB`, `I_PackML_Control`) | [interfaces.md](SPT_Base_Types/interfaces.md#i_packml_basemodule) | Defines basic state & mode controls & status information required of all PackML modules (Machine Modules & Equipment Modules) |
| `I_PackML_Control` | Interface | - | [interfaces.md](SPT_Base_Types/interfaces.md#i_packml_control) | Defines basic control and feedback mechanisms for control of PackML modules |
| `I_PackML_ExternalController` | Interface | (extends `I_CyclicFB`, `I_PackML_Control`) | [interfaces.md](SPT_Base_Types/interfaces.md#i_packml_externalcontroller) | Defines complete means of external control of a PackML module's commanded mode and state. A module can have many different external controllers registered with it-these could be pushbutton groups, HMIs, SCADA systems, etc. |
| `FB_BaseFB` | FunctionBlock | (abstract, implements `I_BaseFB`) | [functionblocks.md](SPT_Base_Types/functionblocks.md#fb_basefb) | Contains property backers for all I_BaseFB properties. This is the most basic building block of all framework function blocks. Can be directly inherited-if so, entry point is up to the developer. |
| `FB_ComponentBase` | FunctionBlock | (abstract, extends `FB_CyclicFB`, implements `I_ComponentBase`) | [functionblocks.md](SPT_Base_Types/functionblocks.md#fb_componentbase) | Contains property backers for all I_ComponentBase properties as well as basic housekeeping code for all component-level function blocks. |
| `FB_ControlSource` | FunctionBlock | (abstract, extends `FB_CyclicFB`, implements `I_PackML_ExternalController`) | [functionblocks.md](SPT_Base_Types/functionblocks.md#fb_controlsource) | A control source refers to any external device or system which needs to command a state/mode change or be notified of such a change by any I_PackML_Control. These are usually submodules of otherwise descendants of FB_PackML_BaseModule. |
| `FB_CyclicFB` | FunctionBlock | (abstract, extends `FB_BaseFB`, implements `I_CyclicFB`) | [functionblocks.md](SPT_Base_Types/functionblocks.md#fb_cyclicfb) | Contains property backers for all I_CyclicFB properties. CyclicLogic() is introduced as the entry point. |
| `FB_PackML_BaseModule` | FunctionBlock | (abstract, extends `FB_CyclicFB`, implements `I_PackML_BaseModule`, `I_PackML_Control`) | [functionblocks.md](SPT_Base_Types/functionblocks.md#fb_packml_basemodule) | - |
| `FB_TraceLog` | FunctionBlock | (Global-declared in library GVL `Tracing`) | [functionblocks.md](SPT_Base_Types/functionblocks.md#fb_tracelog) | Provides methods for adding events to the trace log. Includes throttling mechanism to limit the number of events per PLC scan (default 100 per scan; see Parameters_Tracing). |
| `E_AlarmResponse` | Enum | - | [duts.md](SPT_Base_Types/duts.md#e_alarmresponse) | - |
| `E_PMLUnitMode` | Enum | - | [duts.md](SPT_Base_Types/duts.md#e_pmlunitmode) | - |
| `ST_ComponentBase_HMI` | Struct | - | [duts.md](SPT_Base_Types/duts.md#st_componentbase_hmi) | - |
| `ST_ComponentBase_Config` | Struct | - | [duts.md](SPT_Base_Types/duts.md#st_componentbase_config) | - |
| `ST_ComponentBase_Command` | Struct | - | [duts.md](SPT_Base_Types/duts.md#st_componentbase_command) | - |
| `ST_ComponentBase_Status` | Struct | - | [duts.md](SPT_Base_Types/duts.md#st_componentbase_status) | - |
| `ST_PackMLBaseModule_HMI` | Struct | - | [duts.md](SPT_Base_Types/duts.md#st_packmlbasemodule_hmi) | - |
| `ST_PackMLBaseModule_Config` | Struct | - | [duts.md](SPT_Base_Types/duts.md#st_packmlbasemodule_config) | - |
| `ST_PackMLBaseModule_Command` | Struct | - | [duts.md](SPT_Base_Types/duts.md#st_packmlbasemodule_command) | - |
| `ST_PackMLBaseModule_Status` | Struct | - | [duts.md](SPT_Base_Types/duts.md#st_packmlbasemodule_status) | - |
| `ST_PackML_Control` | Struct | - | [duts.md](SPT_Base_Types/duts.md#st_packml_control) | - |
| `ST_PackML_Control_Simplified` | Struct | - | [duts.md](SPT_Base_Types/duts.md#st_packml_control_simplified) | - |
| `Parameters_PackML_Base` | Globals/Parameters | - | [globals.md](SPT_Base_Types/globals.md#parameters_packml_base) | - |
| `Parameters_Tracing` | Globals/Parameters | - | [globals.md](SPT_Base_Types/globals.md#parameters_tracing) | - |
| `Tracing` | Symbol | - | [globals.md](SPT_Base_Types/globals.md#tracing) | - |

## SPT_Components (46)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `I_Solenoid` | Interface | - | [cylinders.md](SPT_Components/cylinders.md#i_solenoid) | Defines basic required functionality of all cylinders. |
| `FB_DoubleSolenoid` | FunctionBlock | (extends `FB_SingleSolenoid`) | [cylinders.md](SPT_Components/cylinders.md#fb_doublesolenoid) | Wrapper function block representing a cylinder with two solenoids controlling extend/retract commands and no feedback. |
| `FB_DoubleSolenoidFeedback` | FunctionBlock | (extends `FB_DoubleSolenoid`) | [cylinders.md](SPT_Components/cylinders.md#fb_doublesolenoidfeedback) | Wrapper function block representing a cylinder with two solenoids controlling extend/retract commands and feedback devices indicating extended/retracted state. Includes alarms which are thrown if actuator's actual state differs for longer t |
| `FB_SingleSolenoid` | FunctionBlock | (extends `FB_ComponentBase`, implements `I_Solenoid`) | [cylinders.md](SPT_Components/cylinders.md#fb_singlesolenoid) | Wrapper function block representing a cylinder with single solenoid (on => extend command) and no feedback. |
| `FB_SingleSolenoidFeedback` | FunctionBlock | (extends `FB_SingleSolenoid`) | [cylinders.md](SPT_Components/cylinders.md#fb_singlesolenoidfeedback) | Wrapper function block representing a cylinder with single solenoid (on => extend command) and feedback devices indicating extended/retracted state. Includes alarms which are thrown if actuator's actual state differs for longer than a timeo |
| `FB_SolenoidBankBase` | FunctionBlock | (`ABSTRACT`, extends `FB_ComponentBase`) | [cylinders.md](SPT_Components/cylinders.md#fb_solenoidbankbase) | - |
| `E_SolenoidType` | Enum | - | [cylinders.md](SPT_Components/cylinders.md#e_solenoidtype) | - |
| `ST_Cylinder_HMI` | Struct | - | [cylinders.md](SPT_Components/cylinders.md#st_cylinder_hmi) | - |
| `ST_Cylinder_Command` | Struct | - | [cylinders.md](SPT_Components/cylinders.md#st_cylinder_command) | - |
| `ST_Cylinder_Config` | Struct | - | [cylinders.md](SPT_Components/cylinders.md#st_cylinder_config) | - |
| `ST_Cylinder_Status` | Struct | - | [cylinders.md](SPT_Components/cylinders.md#st_cylinder_status) | - |
| `ST_SolenoidBankConfig` | Struct | - | [cylinders.md](SPT_Components/cylinders.md#st_solenoidbankconfig) | - |
| `Parameters_Cylinder` | Globals/Parameters | - | [cylinders.md](SPT_Components/cylinders.md#parameters_cylinder) | - |
| `FB_Component_ModbusRTUMaster` | FunctionBlock | - | [modbusrtu.md](SPT_Components/modbusrtu.md#fb_component_modbusrtumaster) | Contains required function blocks and logic to implement a Modbus-RTU master. Single and multi-drop configurations are supported. |
| `I_ModbusConsumer` | Interface | - | [modbusrtu.md](SPT_Components/modbusrtu.md#i_modbusconsumer) | Function blocks requiring R/W services from the master shall implement I_ModbusConsumer. This interface provides mechanisms for corellating particular function block instances with the Modbus slaves they represent, as well as a callback mec |
| `I_ModbusProvider` | Interface | - | [modbusrtu.md](SPT_Components/modbusrtu.md#i_modbusprovider) | Function blocks implementing I_ModbusConsumer register their R/W requests with the master via the methods provided by I_ModbusProvider. |
| `ST_ModbusOperation` | Struct | - | [modbusrtu.md](SPT_Components/modbusrtu.md#st_modbusoperation) | - |
| `ST_ModbusRequest` | Struct | - | [modbusrtu.md](SPT_Components/modbusrtu.md#st_modbusrequest) | - |
| `Parameters_ModbusRTU` | Globals/Parameters | - | [modbusrtu.md](SPT_Components/modbusrtu.md#parameters_modbusrtu) | - |
| `FB_Component_BasicAxis` | FunctionBlock | - | [motioncontrol.md](SPT_Components/motioncontrol.md#fb_component_basicaxis) | Wrapper function block adding I_ComponentBase properties and methods to FB_BasicAxis. All motion method calls have the same signature as FB_BasicAxis. |
| `FB_Component_BasicSlaveAxis` | FunctionBlock | - | [motioncontrol.md](SPT_Components/motioncontrol.md#fb_component_basicslaveaxis) | Wrapper function block adding I_ComponentBase properties and methods to FB_BasicSlaveAxis. All motion method calls have the same signature as FB_BasicAxis and FB_BasicSlaveAxis. |
| `FB_Component_CamSlaveAxis` | FunctionBlock | - | [motioncontrol.md](SPT_Components/motioncontrol.md#fb_component_camslaveaxis) | Wrapper function block adding I_ComponentBase properties and methods to FB_CamSlaveAxis. All motion method calls have the same signature as FB_BasicAxis and FB_CamSlaveAxis. |
| `ST_AxisBase_HMI` | Struct | - | [motioncontrol.md](SPT_Components/motioncontrol.md#st_axisbase_hmi) | - |
| `ST_AxisBase_Command` | Struct | - | [motioncontrol.md](SPT_Components/motioncontrol.md#st_axisbase_command) | - |
| `ST_AxisBase_Config` | Struct | - | [motioncontrol.md](SPT_Components/motioncontrol.md#st_axisbase_config) | - |
| `ST_AxisBase_Status` | Struct | - | [motioncontrol.md](SPT_Components/motioncontrol.md#st_axisbase_status) | - |
| `ST_EventInfo` | Struct | - | [PackMLEvent.md](SPT_Components/PackMLEvent.md#st_eventinfo) | - |
| `ST_PackML_aEventInfo` | Struct | - | [PackMLEvent.md](SPT_Components/PackMLEvent.md#st_packml_aeventinfo) | - |
| `ST_PackML_aMsgState` | Struct | - | [PackMLEvent.md](SPT_Components/PackMLEvent.md#st_packml_amsgstate) | - |
| `FB_ListenerBase2` | FunctionBlock | - | [PackMLEvent.md](SPT_Components/PackMLEvent.md#fb_listenerbase2) | Beckhoff Infosys FB_ListenerBase2 |
| `I_DigitalSensorBase` | Interface | - | [sensors.md](SPT_Components/sensors.md#i_digitalsensorbase) | - |
| `FB_DigitalSensor` | FunctionBlock | - | [sensors.md](SPT_Components/sensors.md#fb_digitalsensor) | 1FUNCTION_BLOCK FB_DigitalSensor EXTENDS FB_ComponentBase IMPLEMENTS I_DigitalSensorBase Basic digital input processor for digital signals. Includes locally-defined HardwareInput AT %I* : BOOL for linking to hardware. |
| `E_DebounceMode` | Enum | - | [sensors.md](SPT_Components/sensors.md#e_debouncemode) | - |
| `E_SensorSimulationMode` | Enum | - | [sensors.md](SPT_Components/sensors.md#e_sensorsimulationmode) | - |
| `ST_DigitalSensor_HMI` | Struct | - | [sensors.md](SPT_Components/sensors.md#st_digitalsensor_hmi) | - |
| `ST_DigitalSensor_Command` | Struct | - | [sensors.md](SPT_Components/sensors.md#st_digitalsensor_command) | - |
| `ST_DigitalSensor_Config` | Struct | - | [sensors.md](SPT_Components/sensors.md#st_digitalsensor_config) | - |
| `ST_DigitalSensor_Status` | Struct | - | [sensors.md](SPT_Components/sensors.md#st_digitalsensor_status) | - |
| `FB_VisionDetection` | FunctionBlock | - | [VisionDetection.md](SPT_Components/Vision/VisionDetection.md#fb_visiondetection) | - |
| `E_VisionTools` | Enum | - | [VisionDetection.md](SPT_Components/Vision/VisionDetection.md#e_visiontools) | - |
| `FB_PlcCameraBase` | FunctionBlock | - | [VisionPLC.md](SPT_Components/Vision/VisionPLC.md#fb_plccamerabase) | - |
| `FB_VideoPlaybackControl` | FunctionBlock | - | [VisionPlayback.md](SPT_Components/Vision/VisionPlayback.md#fb_videoplaybackcontrol) | This is a function block to add the feature of buffering the images from a vision system and then stitch them together to create a video. In order to do this, the PLC will communicate with a C# application. The C# application will connect a |
| `GVL_Images2Video` | Globals/Parameters | - | [VisionPlayback.md](SPT_Components/Vision/VisionPlayback.md#gvl_images2video) | In order to make a C# application with as little configuration as possible, the following GVL data was created so the program can run easily. The first thing the C# app does is ask how many cameras and then it creates the ability to connect |
| `FB_ListenerBase2` | FunctionBlock | - | [VisionPlayback.md](SPT_Components/Vision/VisionPlayback.md#fb_listenerbase2) | This is the subscription to the Events and the JSONString is: |
| `I_CyclicFB & I_BaseFB` | Interface | - | [VisionPlayback.md](SPT_Components/Vision/VisionPlayback.md#i_cyclicfb-i_basefb) | - |
| `FB_VisionBase` | FunctionBlock | - | [VisionTask.md](SPT_Components/Vision/VisionTask.md#fb_visionbase) | - |

## SPT_Vision (8)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `FB_VisionBase` | FunctionBlock | - | [VisionTask.md](SPT_Vision/VisionTask.md#fb_visionbase) | - |
| `FB_PlcCameraBase` | FunctionBlock | - | [VisionPLC.md](SPT_Vision/VisionPLC.md#fb_plccamerabase) | - |
| `FB_VisionDetection` | FunctionBlock | - | [VisionDetection.md](SPT_Vision/VisionDetection.md#fb_visiondetection) | - |
| `E_VisionTools` | Enum | - | [VisionDetection.md](SPT_Vision/VisionDetection.md#e_visiontools) | - |
| `FB_VideoPlaybackControl` | FunctionBlock | - | [VisionPlayback.md](SPT_Vision/VisionPlayback.md#fb_videoplaybackcontrol) | This is a function block to add the feature of buffering the images from a vision system and then stitch them together to create a video. In order to do this, the PLC will communicate with a C# application. The C# application will connect a |
| `GVL_Images2Video` | Globals/Parameters | - | [VisionPlayback.md](SPT_Vision/VisionPlayback.md#gvl_images2video) | In order to make a C# application with as little configuration as possible, the following GVL data was created so the program can run easily. The first thing the C# app does is ask how many cameras and then it creates the ability to connect |
| `FB_ListenerBase2` | FunctionBlock | - | [VisionPlayback.md](SPT_Vision/VisionPlayback.md#fb_listenerbase2) | This is the subscription to the Events and the JSONString is: |
| `I_CyclicFB & I_BaseFB` | Interface | - | [VisionPlayback.md](SPT_Vision/VisionPlayback.md#i_cyclicfb-i_basefb) | - |

## SPT_Event_Logger (7)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `F_ClearAllEventsInClass` | Function | - | [functions.md](SPT_Event_Logger/functions.md#f_clearalleventsinclass) | Clears any events within Alarms that may have been raised. |
| `F_CreateAllEventsInClass` | Function | - | [functions.md](SPT_Event_Logger/functions.md#f_createalleventsinclass) | 1 2 3 4 5 6 7 8 9 10FUNCTION F_CreateAllEventsInClass VAR_IN_OUT Alarms : ARRAY[*] OF FB_TcAlarm; //! Array of Alarms to be defined END_VAR VAR_INPUT ClassSize : UDINT; //! Size in bytes of the event class pInitEvent : POINTER TO TcEventEnt |
| `F_GetMaxSeverityRaised` | Function | - | [functions.md](SPT_Event_Logger/functions.md#f_getmaxseverityraised) | Returns the highest severity level of any events currently raised within Alarms. |
| `F_RaiseAlarm` | Function | - | [functions.md](SPT_Event_Logger/functions.md#f_raisealarm) | Raises event associated with Alarm. |
| `F_RaiseAlarmAndSetFlags` | Function | - | [functions.md](SPT_Event_Logger/functions.md#f_raisealarmandsetflags) | Raises event associated with Alarm, sets ErrorFlag to TRUE, and copies the eventID associated with Alarm into ErrorID. |
| `F_RaiseAlarmWithStringParameters` | Function | - | [functions.md](SPT_Event_Logger/functions.md#f_raisealarmwithstringparameters) | Raises event associated with Alarm and passes String_n as arguments for contextual information. |
| `F_RaiseAlarmWithStringsAndFlags` | Function | - | [functions.md](SPT_Event_Logger/functions.md#f_raisealarmwithstringsandflags) | Raises event associated with Alarm, sets ErrorFlag to TRUE, and copies the eventID associated with Alarm into ErrorID. String_n are passed as arguments for contextual information. |

## SPT_Kinematic (24)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `I_KinematicAxisRef` | Interface | - | [interfaces.md](SPT_Kinematic/interfaces.md#i_kinematicaxisref) | Interface to access connection to ACS and MCS Axis Objects. |
| `I_KinematicGroup` | Interface | - | [interfaces.md](SPT_Kinematic/interfaces.md#i_kinematicgroup) | The Kinematic Group manages the basic function of the Kinematic Transformations Library. It builds and manipulates the Kinematic Object. |
| `I_Kinematic` | Interface | - | [interfaces.md](SPT_Kinematic/interfaces.md#i_kinematic) | Interface implements basic robotic functions for the Kinematic Object. |
| `I_KinematicCm` | Interface | - | [interfaces.md](SPT_Kinematic/interfaces.md#i_kinematiccm) | Interface Implements Coordinated Motion functions. |
| `I_KinematicCamming` | Interface | - | [interfaces.md](SPT_Kinematic/interfaces.md#i_kinematiccamming) | Interface to implement all Cam Table related functions. |
| `FB_KinematicAxisRef` | FunctionBlock | (implements `I_KinematicAxisRef`) | [functionblocks.md](SPT_Kinematic/functionblocks.md#fb_kinematicaxisref) | Serves as basis to connect Kinematic to all ACS and MCS Axis. The FB is prepared to DOF=6. Configured DOF needs to be set in Property DegreesOfFreedomConfigured. Default is DOF=6. |
| `FB_KinematicGroup` | FunctionBlock | (extends `FB_ComponentBase`, implements `I_KinematicGroup`) | [functionblocks.md](SPT_Kinematic/functionblocks.md#fb_kinematicgroup) | Serves as manager for all Kinematic Group functions. Requires to be linked to desired kinematic transformation object via NCTOPLC_NCICHANNEL_REF and PLCTONC_NCICHANNEL_REF. |
| `FB_ComponentKinematicBase` | FunctionBlock | (extends `FB_KinematicGroup`, implements `I_Kinematic`) | [functionblocks.md](SPT_Kinematic/functionblocks.md#fb_componentkinematicbase) | Serves as Functionblock for basic Robotic functions such as moving Joint Axis and Cartesian Axis. This FB also manages the correct implementation of the Kinematic Boot-up and Enabling sequence. |
| `FB_KinematicMotionAmpBase` | FunctionBlock | (extends `FB_BaseFB`, implements `I_KinematicCm`) | [functionblocks.md](SPT_Kinematic/functionblocks.md#fb_kinematicmotionampbase) | Manages functions of TF5420 Advanced Motion Package Pick-Place. Functions as add-on to Kinematic Module for Cartesian Coordinated Movements for Robot Systems up to DOF=4. |
| `FB_ComponentKinematicMotionAmp` | FunctionBlock | (extends `FB_ComponentKinematicBase`, implements `I_KinematicCm`) | [functionblocks.md](SPT_Kinematic/functionblocks.md#fb_componentkinematicmotionamp) | Wrapper to integrate Basic Kinematic functions with FB_KinematicMotionAmpBase Extends functions for movement with Teach Point Management. |
| `FB_KinematicCamming` | FunctionBlock | (Extends `FB_CyclicFB` implements `I_KinematicCamming`) | [functionblocks.md](SPT_Kinematic/functionblocks.md#fb_kinematiccamming) | This FB provides the basic functionality for MC_Camming to move an axes system via cam tables. It implements and uses TF5050. |
| `FB_ComponentKinematicMotionCamming` | FunctionBlock | (Extends `FB_ComponentKinematicBase` implements `I_KinematicCamming`) | [functionblocks.md](SPT_Kinematic/functionblocks.md#fb_componentkinematicmotioncamming) | Functions as add-on to Kinematic Module for Joint and Cartesian Coordinated Movements in Robot Systems up to DOF=6. It uses the functions of Camming to create Cam Tables for movement paths and therefore enables coordinated movement for axes |
| `E_KinematicDOF` | Enum | - | [duts.md](SPT_Kinematic/duts.md#e_kinematicdof) | - |
| `E_AcsJoint` | Enum | - | [duts.md](SPT_Kinematic/duts.md#e_acsjoint) | - |
| `E_McsAxis` | Enum | - | [duts.md](SPT_Kinematic/duts.md#e_mcsaxis) | - |
| `ST_KinematicPosition` | Struct | - | [duts.md](SPT_Kinematic/duts.md#st_kinematicposition) | - |
| `ST_KinematicMotionParameter` | Struct | - | [duts.md](SPT_Kinematic/duts.md#st_kinematicmotionparameter) | - |
| `ST_KinematicMotionParameterValues` | Struct | - | [duts.md](SPT_Kinematic/duts.md#st_kinematicmotionparametervalues) | - |
| `ST_BasePoint` | Struct | - | [duts.md](SPT_Kinematic/duts.md#st_basepoint) | - |
| `ST_KinematicComponentAmp_CmGroupState` | Struct | - | [duts.md](SPT_Kinematic/duts.md#st_kinematiccomponentamp_cmgroupstate) | - |
| `ST_AmpPoint` | Struct | - | [duts.md](SPT_Kinematic/duts.md#st_amppoint) | Advanced Motion Pack Space Point incl. required parameter for move. This struct can be used to create Machine Point Management System (e.g. Teaching). |
| `ST_CamTableSlaveDynamics` | Struct | - | [duts.md](SPT_Kinematic/duts.md#st_camtableslavedynamics) | - |
| `Parameter_Kinematic` | Symbol | - | [globals.md](SPT_Kinematic/globals.md#parameter_kinematic) | - |
| `KINEMATIC_CONSTANTS` | Symbol | - | [globals.md](SPT_Kinematic/globals.md#kinematic_constants) | - |

## SPT_MotionControl (20)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `I_BasicAxis` | Interface | (extends `I_CyclicFB`) | [interfaces.md](SPT_MotionControl/interfaces.md#i_basicaxis) | Defines basic required functionality for a basic NC axis. |
| `I_BasicSlaveAxis` | Interface | (extends `I_BasicAxis`) | [interfaces.md](SPT_MotionControl/interfaces.md#i_basicslaveaxis) | Defines basic required functionality for a basic NC axis plus gearing functions. |
| `I_CamSlaveAxis` | Interface | (extends `I_BasicAxis`) | [interfaces.md](SPT_MotionControl/interfaces.md#i_camslaveaxis) | Defines basic required functionality for a basic NC axis plus camming functions. |
| `I_MotionSequence` | Interface | (extends `I_BaseFB`) | [interfaces.md](SPT_MotionControl/interfaces.md#i_motionsequence) | Defines basic required functionality for external sequence of any sort. |
| `FB_BasicAxis` | FunctionBlock | (extends `FB_CyclicFB`, implements `I_BasicAxis`) | [functionblocks.md](SPT_MotionControl/functionblocks.md#fb_basicaxis) | Complete implementation of I_BasicAxis. For use as a PackML component, use FB_Component_BasicAxis. |
| `FB_BasicSlaveAxis` | FunctionBlock | (extends `FB_BasicAxis`, implements `I_BasicSlaveAxis`) | [functionblocks.md](SPT_MotionControl/functionblocks.md#fb_basicslaveaxis) | Complete implementation of I_BasicSlaveAxis. For use as a PackML component, use FB_Component_BasicSlaveAxis. |
| `FB_CamSlaveAxis` | FunctionBlock | (extends `FB_BasicAxis`, implements `I_CamSlaveAxis`) | [functionblocks.md](SPT_MotionControl/functionblocks.md#fb_camslaveaxis) | Complete implementation of I_CamSlaveAxis. For use as a PackML component, use FB_Component_CamSlaveAxis. |
| `FB_HomeRoutine_AbsHoming` | FunctionBlock | - | [functionblocks.md](SPT_MotionControl/functionblocks.md#fb_homeroutine_abshoming) | 1FUNCTION_BLOCK FINAL FB_HomeRoutine_AbsHoming EXTENDS FB_CyclicFB IMPLEMENTS I_MotionSequence Use with multi-turn absolute encoder to make current position read as 0.0 using position bias parameter of the NC encoder object. A persistent va |
| `FB_HomeRoutine_HardStop` | FunctionBlock | - | [functionblocks.md](SPT_MotionControl/functionblocks.md#fb_homeroutine_hardstop) | Sets torque limit and moves axis at a set velocity toward specified end of travel. When a mechanical interference is detected via increasing position lag, sets home to interference position. |
| `FB_HomeRoutine_SetPosition` | FunctionBlock | - | [functionblocks.md](SPT_MotionControl/functionblocks.md#fb_homeroutine_setposition) | Sets current axis position equal to HomePosition property. |
| `FB_HomeRoutine_SetZeroHere` | FunctionBlock | - | [functionblocks.md](SPT_MotionControl/functionblocks.md#fb_homeroutine_setzerohere) | Sets current axis position to 0.0 |
| `FB_ResetRoutine_CoEDrive` | FunctionBlock | - | [functionblocks.md](SPT_MotionControl/functionblocks.md#fb_resetroutine_coedrive) | Issues a basic MC_Reset command against the assigned axis. Default behavior for FB_BasicAxis, FB_BasicSlaveAxis. |
| `FB_ResetRoutine_SoEDrive` | FunctionBlock | - | [functionblocks.md](SPT_MotionControl/functionblocks.md#fb_resetroutine_soedrive) | Issues a SoE reset command, followed by MC_Reset. For use with AX5000 drives. |
| `E_CamAxisState` | Enum | - | [duts.md](SPT_MotionControl/duts.md#e_camaxisstate) | - |
| `E_CamSyncMode` | Enum | - | [duts.md](SPT_MotionControl/duts.md#e_camsyncmode) | When StartSync() is called, a modulo move will be performed to position the slave according to the selected cam table. ST_CamParameters.SyncMode specifies how this move should be executed. 1 2 3 4 5 6 7 8TYPE E_CamSyncMode : ( eCamSyncMode_ |
| `ST_AbsHomeParameters` | Struct | - | [duts.md](SPT_MotionControl/duts.md#st_abshomeparameters) | - |
| `ST_CamParameters` | Struct | - | [duts.md](SPT_MotionControl/duts.md#st_camparameters) | - |
| `ST_CamPoints` | Struct | - | [duts.md](SPT_MotionControl/duts.md#st_campoints) | - |
| `ST_StepBlockLagBasedParameters` | Struct | - | [duts.md](SPT_MotionControl/duts.md#st_stepblocklagbasedparameters) | - |
| `Parameters_MotionControl` | Globals/Parameters | - | [globals.md](SPT_MotionControl/globals.md#parameters_motioncontrol) | - |

## SPT_Utilities (16)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `I_TraceListener` | Interface | - | [interfaces.md](SPT_Utilities/interfaces.md#i_tracelistener) | Defines basic required functionality trace listener function blocks |
| `I_Tree_IndexBased` | Interface | - | [interfaces.md](SPT_Utilities/interfaces.md#i_tree_indexbased) | Defines basic required functionality index-based trees |
| `I_JsonFileHandler` | Interface | - | [interfaces.md](SPT_Utilities/interfaces.md#i_jsonfilehandler) | Defines basic methods for json file handling. |
| `FB_FIFO_ULINT_Array` | FunctionBlock | - | [functionblocks.md](SPT_Utilities/functionblocks.md#fb_fifo_ulint_array) | - |
| `FB_MessageListener` | FunctionBlock | (`FINAL`, extends `Tc3_EventLogger.FB_ListenerBase2`) | [functionblocks.md](SPT_Utilities/functionblocks.md#fb_messagelistener) | Internal function block whose purpose is to listen to the event logger, filtering only trace messages. Parses events into ST_TraceMessage which is then passed up to the parent function block via callback (FB_TraceListenerBase). |
| `FB_SimpleRateLimiter` | FunctionBlock | - | [functionblocks.md](SPT_Utilities/functionblocks.md#fb_simpleratelimiter) | Limits the rate of change of Y toward TargetValue in both the positive and negative direction. |
| `FB_TraceListenerBase` | FunctionBlock | (Abstract, extends `FB_CyclicFB`, implements `I_TraceListener`) | [functionblocks.md](SPT_Utilities/functionblocks.md#fb_tracelistenerbase) | Base trace log listener block which can be inherited to provide alternate means of relaying trace messages. Contains local instance of FB_MessageListener which will automatically handle event filtering. |
| `FB_Tree_IndexBased` | FunctionBlock | (Implements `I_Tree_IndexBased`) | [functionblocks.md](SPT_Utilities/functionblocks.md#fb_tree_indexbased) | Stores parent-child relationships of a 'tree' of nodes by name. |
| `FB_Component_JsonFileHandler` | FunctionBlock | - | [functionblocks.md](SPT_Utilities/functionblocks.md#fb_component_jsonfilehandler) | Basic handler for Json files. LoadFile() will load document or create file in Path if not existent. |
| `F_ApplyScaling` | Function | - | [functions.md](SPT_Utilities/functions.md#f_applyscaling) | Generic analog scaling function |
| `F_CompareLREAL` | Function | - | [functions.md](SPT_Utilities/functions.md#f_comparelreal) | Returns true if Val1 and Val2 are within +/- Tolerance of each other. |
| `F_CompareREAL` | Function | - | [functions.md](SPT_Utilities/functions.md#f_comparereal) | Returns true if Val1 and Val2 are within +/- Tolerance of each other. |
| `F_LREAL_RoundToPlace` | Function | - | [functions.md](SPT_Utilities/functions.md#f_lreal_roundtoplace) | Returns In rounded to DecimalPlaces. |
| `ST_ScalingParameters` | Struct | - | [duts.md](SPT_Utilities/duts.md#st_scalingparameters) | - |
| `ST_TraceMessage` | Struct | - | [duts.md](SPT_Utilities/duts.md#st_tracemessage) | - |
| `ST_Tree_IndexBased_Node` | Struct | - | [duts.md](SPT_Utilities/duts.md#st_tree_indexbased_node) | - |

## SPT_NCI (9)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `I_NciChannel` | Interface | - | [interfaces.md](SPT_NCI/interfaces.md#i_ncichannel) | Connection to Nci Channel, access to Channel IO via this interface. |
| `I_NciBase` | Interface | - | [interfaces.md](SPT_NCI/interfaces.md#i_ncibase) | Interface for basic NCI functions as Load/Start and Stop Interpreter. |
| `FB_Component_NciBase` | FunctionBlock | (extends `FB_ComponentBase`, implements `I_NciChannel` and `I_NciBase`) | [functionblocks.md](SPT_NCI/functionblocks.md#fb_component_ncibase) | Serves as manager for NCI basic functions as Load/Start and Stop the NCI channel. |
| `FB_Component_NciReadWriteRParameter` | FunctionBlock | (extends `FB_Component_NciParameterBase`, implements `I_NciChannel`) | [functionblocks.md](SPT_NCI/functionblocks.md#fb_component_ncireadwriterparameter) | - |
| `ST_NciChannel` | Struct | - | [duts.md](SPT_NCI/duts.md#st_ncichannel) | - |
| `ST_NciBase_HMI` | Struct | - | [duts.md](SPT_NCI/duts.md#st_ncibase_hmi) | - |
| `ST_NciBase_Config` | Struct | - | [duts.md](SPT_NCI/duts.md#st_ncibase_config) | - |
| `ST_NciBase_Command` | Struct | - | [duts.md](SPT_NCI/duts.md#st_ncibase_command) | - |
| `ST_NciBase_Status` | Struct | - | [duts.md](SPT_NCI/duts.md#st_ncibase_status) | - |

## SPT_Diagnostic (28)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `I_SafetyBase` | Interface | - | [interfaces.md](SPT_Diagnostic/interfaces.md#i_safetybase) | - |
| `I_SafetyReset` | Interface | (extends `I_CyclicFB`) | [interfaces.md](SPT_Diagnostic/interfaces.md#i_safetyreset) | - |
| `I_SafetySimulation` | Interface | (extends `I_SafetyBase`) | [interfaces.md](SPT_Diagnostic/interfaces.md#i_safetysimulation) | - |
| `I_Diagnostic` | Interface | - | [interfaces.md](SPT_Diagnostic/interfaces.md#i_diagnostic) | - |
| `I_EtherCatMaster` | Interface | (extends `I_ComponentBase`) | [interfaces.md](SPT_Diagnostic/interfaces.md#i_ethercatmaster) | Interface for basic EtherCat Master information. |
| `I_SyncUnitTask` | Interface | (extends `I_CyclicFB`) | [interfaces.md](SPT_Diagnostic/interfaces.md#i_syncunittask) | - |
| `FB_Component_Safety_Base` | FunctionBlock | (extends `FB_ComponentBase`, implements `I_SafetyBase`, `I_SafetySimulation`) | [functionblocks.md](SPT_Diagnostic/functionblocks.md#fb_component_safety_base) | This FB provides the Basis for each Safety Diagnostic function block thereafter. Each Safety Diagnosis FB is a Component within the Framework and can be registered in EMs or Machine Modules. |
| `FB_Component_Safety_Group` | FunctionBlock | (extends `FB_Component_Safety_Base`) | [functionblocks.md](SPT_Diagnostic/functionblocks.md#fb_component_safety_group) | Evaluate Safety Group status and provide Run bit required for each Safety Group. |
| `FB_Component_Safety_AndOrFB` | FunctionBlock | (extends `FB_Component_Safety_Base`) | [functionblocks.md](SPT_Diagnostic/functionblocks.md#fb_component_safety_andorfb) | - |
| `FB_Component_Safety_ConnectionFB` | FunctionBlock | (extends `FB_Component_Safety_Base`) | [functionblocks.md](SPT_Diagnostic/functionblocks.md#fb_component_safety_connectionfb) | - |
| `FB_Component_Safety_EdmFB` | FunctionBlock | (extends `FB_Component_Safety_Base`) | [functionblocks.md](SPT_Diagnostic/functionblocks.md#fb_component_safety_edmfb) | - |
| `FB_Component_Safety_EstopFB` | FunctionBlock | (extends `FB_Component_Safety_Base`) | [functionblocks.md](SPT_Diagnostic/functionblocks.md#fb_component_safety_estopfb) | Property ActiveName can be used to change Alarm message from default pressed!. |
| `FB_Component_Safety_MonFB` | FunctionBlock | (extends `FB_Component_Safety_Base`) | [functionblocks.md](SPT_Diagnostic/functionblocks.md#fb_component_safety_monfb) | Property ActiveName can be used to change Alarm message from default pressed!. |
| `FB_Component_Devices` | FunctionBlock | (extends `FB_ComponentBase`, implements `I_Diagnostic`) | [functionblocks.md](SPT_Diagnostic/functionblocks.md#fb_component_devices) | Reads all Devices available in runtime and assigns correct evaluating FB. |
| `FB_Component_EtherCatMaster` | FunctionBlock | (extends `FB_ComponentBase`, implements `I_EtherCatMaster`) | [functionblocks.md](SPT_Diagnostic/functionblocks.md#fb_component_ethercatmaster) | Function Block to diagnose connected EtherCat Master. The FB will read the Master configuration, evaluate the states of each slave and the master itself. In case of an anomaly or fault it will be displayed as an Event. |
| `FB_SyncUnitTask` | FunctionBlock | (extends `FB_CyclicFB`, implements `I_SyncUnitTask`) | [functionblocks.md](SPT_Diagnostic/functionblocks.md#fb_syncunittask) | This FB evaluates the SyncUnit assigned by the linked inputs. In case of the SyncUnit not providing valid input Data an event will be displayed with the affected Slaves. |
| `ST_SafetyStateDiag` | Struct | - | [duts.md](SPT_Diagnostic/duts.md#st_safetystatediag) | - |
| `E_ComponentSafetyConnection_State` | Enum | - | [duts.md](SPT_Diagnostic/duts.md#e_componentsafetyconnection_state) | - |
| `E_ComponentSafetyEdm_State` | Enum | - | [duts.md](SPT_Diagnostic/duts.md#e_componentsafetyedm_state) | - |
| `E_ComponentSafetyEStop_State` | Enum | - | [duts.md](SPT_Diagnostic/duts.md#e_componentsafetyestop_state) | - |
| `E_ComponentSafetyGroup_Diag` | Enum | - | [duts.md](SPT_Diagnostic/duts.md#e_componentsafetygroup_diag) | - |
| `E_ComponentSafetyGroup_State` | Enum | - | [duts.md](SPT_Diagnostic/duts.md#e_componentsafetygroup_state) | - |
| `E_ComponentSafetyMon_State` | Enum | - | [duts.md](SPT_Diagnostic/duts.md#e_componentsafetymon_state) | - |
| `E_ComponentSafetyOrAnd_State` | Enum | - | [duts.md](SPT_Diagnostic/duts.md#e_componentsafetyorand_state) | - |
| `ST_EtherCatMasterInfo` | Struct | - | [duts.md](SPT_Diagnostic/duts.md#st_ethercatmasterinfo) | - |
| `ST_EtherCatSyncUnitTaskInfo` | Struct | - | [duts.md](SPT_Diagnostic/duts.md#st_ethercatsyncunittaskinfo) | - |
| `ST_EtherCatMaster_HMI` | Struct | - | [duts.md](SPT_Diagnostic/duts.md#st_ethercatmaster_hmi) | - |
| `ST_EtherCatMaster_Status` | Struct | - | [duts.md](SPT_Diagnostic/duts.md#st_ethercatmaster_status) | - |

## SPT_XPlanar (8)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `FB_Component_XPlanar` | FunctionBlock | - | [functionblocks.md](SPT_XPlanar/functionblocks.md#fb_component_xplanar) | (extends FB_ComponentBase) Function block that allows for an implementation of and XPlanar system as a component of a Machine. |
| `FB_XPlanarMover` | FunctionBlock | - | [functionblocks.md](SPT_XPlanar/functionblocks.md#fb_xplanarmover) | Complete implementation of I_XPlanarMover for control of an XPlanar mover. |
| `FB_MoverQueue` | FunctionBlock | - | [functionblocks.md](SPT_XPlanar/functionblocks.md#fb_moverqueue) | Function Block to handle a queueing of movers in a station. |
| `FB_XPlanarStationBase` | FunctionBlock | - | [functionblocks.md](SPT_XPlanar/functionblocks.md#fb_xplanarstationbase) | Complete implementation of I_XPlanarStation for configuring and controlling a processing point on the XPlanar table. |
| `FB_XPlanarTrackSegment` | FunctionBlock | - | [functionblocks.md](SPT_XPlanar/functionblocks.md#fb_xplanartracksegment) | Complete implementation of I_XPlanarTrack for configuring and building planar track segments in NC |
| `I_XPlanarMover` | Interface | - | [interfaces.md](SPT_XPlanar/interfaces.md#i_xplanarmover) | Defines required functionality for an XPlanar mover. |
| `I_XPlanarStation` | Interface | - | [interfaces.md](SPT_XPlanar/interfaces.md#i_xplanarstation) | Defines a specified area of a track where a mover is going to be processed. |
| `I_XPlanarTrack` | Interface | - | [interfaces.md](SPT_XPlanar/interfaces.md#i_xplanartrack) | Defines functionality of a specified track segment |

## SPT_XTS (22)

| Symbol | Kind | Signature / Inheritance | Source | Summary |
| --- | --- | --- | --- | --- |
| `E_ApplicationStationState` | Enum | - | [duts.md](SPT_XTS/duts.md#e_applicationstationstate) | - |
| `E_Colors_ARGB` | Enum | - | [duts.md](SPT_XTS/duts.md#e_colors_argb) | - |
| `E_MoverAssignmentRecoverySource` | Enum | - | [duts.md](SPT_XTS/duts.md#e_moverassignmentrecoverysource) | - |
| `E_XTSState` | Enum | - | [duts.md](SPT_XTS/duts.md#e_xtsstate) | - |
| `ST_GearInPosCAParameters` | Struct | - | [duts.md](SPT_XTS/duts.md#st_gearinposcaparameters) | - |
| `ST_MoveDynamics` | Struct | - | [duts.md](SPT_XTS/duts.md#st_movedynamics) | - |
| `ST_XTSStationConfig` | Struct | - | [duts.md](SPT_XTS/duts.md#st_xtsstationconfig) | - |
| `FB_XTS_QueueStation` | FunctionBlock | (`FINAL`, extends `FB_XTS_StationBase`) | [examplestations.md](SPT_XTS/examplestations.md#fb_xts_queuestation) | A queue station will always accept movers from an upstream station, as long as the number of currently assigned movers doesn't exceed MaxNumberOfMovers. Upon accepting a new mover, it is commanded to move to the first Stop Position (any oth |
| `FB_XTS_SimpleStation` | FunctionBlock | (`FINAL`, extends `FB_XTS_StationBase`) | [examplestations.md](SPT_XTS/examplestations.md#fb_xts_simplestation) | SimpleStations have one or many Stop Positions defined by the XTS Configurator. The number of Stop Positions dictates how many movers the station will accept at a time. A simple state machine is implemented: |
| `FB_Component_XPU` | FunctionBlock | (`FINAL`, extends `FB_ComponentBase`, implements `I_XTS_Xpu`) | [functionblocks.md](SPT_XTS/functionblocks.md#fb_component_xpu) | Wrapper component for XPU TcCOM object and all of the children TcCOMs beneath. |
| `FB_MoverQueue` | FunctionBlock | - | [functionblocks.md](SPT_XTS/functionblocks.md#fb_moverqueue) | Helper function block that holds a buffer of I_XTS_Mover for use by applications stations. Assignment of movers from one station to the next happens internal to the XPU. Application stations should use the properties listed below to gain ac |
| `FB_TrackingRegister_Movers` | FunctionBlock | - | [functionblocks.md](SPT_XTS/functionblocks.md#fb_trackingregister_movers) | Helper function block used to track different operations performed on movers. |
| `FB_XTS_StationBase` | FunctionBlock | (abstract, extends `FB_PackML_BaseModule`, implements `I_XTS_ApplicationStation`) | [functionblocks.md](SPT_XTS/functionblocks.md#fb_xts_stationbase) | Provides a basic implementation of I_XTS_ApplicationStation. Being ABSTRACT, this function block must be extended and cannot be instantiated directly. The default behavior can be overridden by its descendants. |
| `Parameters_XTS` | Globals/Parameters | - | [globals.md](SPT_XTS/globals.md#parameters_xts) | - |
| `I_XTS_ApplicationStation` | Interface | - | [interfaces.md](SPT_XTS/interfaces.md#i_xts_applicationstation) | Application Stations are the function blocks that hold the actual logic of a machine station. They are responsible for positioning movers and performing any other operations on the part(s) being conveyed. |
| `I_XTS_InfoStation` | Interface | - | [interfaces.md](SPT_XTS/interfaces.md#i_xts_infostation) | An InfoStation is a zone which spans a part, as defined by a Start and End position along the part. Additionally, stop positions can be defined relative to the Start position. |
| `I_XTS_Mover` | Interface | (extends `I_CyclicFB`) | [interfaces.md](SPT_XTS/interfaces.md#i_xts_mover) | Defines basic required functionality for an XTS mover. |
| `I_XTS_Part` | Interface | - | [interfaces.md](SPT_XTS/interfaces.md#i_xts_part) | A part is a collection of XTS motor modules, typically segmented by infeed modules. An XTS system is comprised of one or many parts. |
| `I_XTS_StationNeighbor` | Interface | - | [interfaces.md](SPT_XTS/interfaces.md#i_xts_stationneighbor) | - |
| `I_XTS_Track` | Interface | - | [interfaces.md](SPT_XTS/interfaces.md#i_xts_track) | A track is a logical path that XTS movers exist on. Tracks are defined by including one or many parts. The datum point of a track is typically the upstream side of the first part. Multiple tracks can exist in the same XTS system, and can al |
| `I_XTS_Xpu` | Interface | - | [interfaces.md](SPT_XTS/interfaces.md#i_xts_xpu) | - |
| `FB_Machine` | FunctionBlock | - | [quickstart.md](SPT_XTS/quickstart.md#fb_machine) | Create a function block FB_Machine which extends FB_PackML_BaseModule. Instantiate FB_Component_XPU and station equipment modules. Create configuration structures for each of the stations as well as an array for assigning the station instan |
