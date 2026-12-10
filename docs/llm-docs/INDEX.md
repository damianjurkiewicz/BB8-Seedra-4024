# SPT Application Framework — LLM Documentation Index

Compiled **128** pages and **223** API symbols into clean Markdown.

- See [API_INDEX.md](API_INDEX.md) for a symbol-by-symbol reference (`FB_*`, `I_*`, `ST_*`, `E_*`, `F_*`).

## Getting_Started

Architecture overview, PackML/TR88 concepts, setup, design guide, and SPT Framework basics.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [V4 Release Notes](Getting_Started/V4Release.md) | 17 | - | With the release of PackML V3 for TwinCAT 3.1.4026, the SPT Libraries have moved to V4.0 to support the new PackML standard. |
| [Setup](Getting_Started/setup.md) | 39 | - | These libraries go hand-in-hand with the VFFS Demo PLC. |
| [Video Tutorials](Getting_Started/Videos.md) | 35 | - | These Videos cover the creation, intent, choices and usage of the SPT Libraries: |
| [Design Guide](Getting_Started/DesignGuide.md) | 359 | - | The ideal approach is to have program components that are standardized, easily transferred to different machines, flexible enough to be customized and modified, and re-usable so th... |
| [PackML Overview](Getting_Started/PackML Overview.md) | 112 | - | According to the OMAC website - PackML is an automation standard developed by the OMAC and adopted by ISA as TR88.00.02 that makes it easier to transfer and retrieve consistent mac... |
| [SPT Framework](Getting_Started/SPT Framework.md) | 217 | - | The SPT framework utilizes the PackML libraries in order to allow for a defined set of states in which the control code can be organized. A key element of developing machine contro... |
| [SPT Event Logger](Getting_Started/SPT Event Logger.md) | 136 | `FB_TraceLog`, `F_CreateAllEventsInClass`, `F_GetMaxSeverityRaised`, `F_RaiseAlarmWithStringParameters` | The event logger is large topic that is comprised of many pieces. The documentation covers many situations that are not necessary to start using the event logger. The SPT Framework... |
| [What is PackML?](Getting_Started/Getting_Started.md) | 195 | - | According to the OMAC website - PackML is an automation standard developed by the OMAC and adopted by ISA as TR88.00.02 that makes it easier to transfer and retrieve consistent mac... |

## References

External reference materials including PackML / ISA-TR88 standard overview.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [TR88 Standard](References/PackML.md) | 114 | - | TR88.00.02 is an implmentation guide/techchnical report for implmenting ANSI/ISA 88 for discrete machine control. For full factory control ISA 95 (Enterprise Control System Integra... |

## V4 Release Notes

V4.0 requirements, new features, breaking changes from V3, library pinning, known issues, and samples.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Requirements](V4 Release Notes/Requirements.md) | 11 | - | SPT V4 requires the use of **TwinCAT 3.1.4026** and **PackML V3** |
| [New Features](V4 Release Notes/NewFeatures.md) | 17 | - | PackML V3 provides the ability to change states from Held and/or Suspended without having to pass through the Execute state. |
| [Breaking Changes](V4 Release Notes/BreakingChanges.md) | 103 | `E_PMLProtectedUnitMode`, `E_PMLUnitMode`, `E_PMLState`, `E_PMLCommand` | Naming optimizations were made to the PackML standard which will require changes to the PackML Modes, States, and Commands. The following changes were made: |
| [Pinning Libraries](V4 Release Notes/PinningLibraries.md) | 21 | - | For those with both SPT V3 and V4 libraries installed, the SPT V4 libraries will be used by default. This is indicated by the * in the Library Manager. It is important to pin the l... |
| [Known Issues](V4 Release Notes/KnownIssues.md) | 19 | - | The V_MachineModule has not been updated to include a button for the new Complete command. |
| [Samples](V4 Release Notes/Samples.md) | 11 | - | V4 Samples are available in the V4 Samples repository. |

## SPT Training

Step-by-step training modules: conventions, PackML states/modes, control sources, alarms/events, and component design.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Conventions](SPT Training/Conventions.md) | 52 | - | On Screen components such as Menu items will be in Helvetica (for example File menu) TwinCAT code will be in sans-serif Lucida (for example VAR, END_VAR) when used in the text or a... |
| [Prerequisites and Resources](SPT Training/Prerequisites.md) | 26 | - | Experience with TwinCAT XAE and XAR (4024 or 4026) |
| [Overview](SPT Training/Overview.md) | 29 | - | The SPT Framework is a collection of libraries that facilitates the creation of standardized machine code and can be reused on future projects due to its modularity and flexibility... |
| [PackML Modes and States](SPT Training/PackMLModeAndStates.md) | 90 | - | The PackML standard allows for 32 possible modes. Within the Tc3_PackML_V2 library there is a Global Constant named MaxUnitMode and declared as an integer with an Initial value of ... |
| [Modules, Submodules, and Components](SPT Training/ModulesSubmodulesAndComponents.md) | 124 | - | The idea of the modules is to logically separate the parts of the machine into controllable pieces based on their mechanical and functional dependencies. The hierarchy used helps t... |
| [Starting a new Repository](SPT Training/StartingNewRepo.md) | 118 | - | The repository is a location to store files and information about those files, including a history of the changes made. We use GitHub for our examples and SPT Libraries because it ... |
| [SPT Libraries](SPT Training/SPT_Libraries.md) | 43 | - | The SPT Libraries are stored publicly on github.com^[1]. This allows everyone easy access to the latest releases and a central location for everyone to access the libraries, docume... |
| [SPT Library Parameters](SPT Training/LibraryParams.md) | 61 | - | Parameters are a special type of Constant Global Variable, but can be changed in the library. Parameters are used to set the various array sizes and properties which need to be fix... |
| [Initialize and CyclicLogic](SPT Training/InitializeAndCyclicLogic.md) | 32 | - | The Initialize() and CyclicLogic() methods are used by both the FB_PackML_BaseModule and the FB_ComponentBase. These are extended to create Machine Modules, Equipment Modules, and ... |
| [Machine Code Progression](SPT Training/MachineCodeProgression.md) | 126 | - | There are several different ways to plan your machine code. The following is just one option that has evolved over time as it has been applied to several different projects across ... |
| [Guide](SPT Training/Components/ComponentGuide.md) | 9 | - | Please see the Guide to write a Component in the Components section. |
| [Overview](SPT Training/Components/TypesOfComponents.md) | 14 | - | There are several types of components that can be created. The following are the types of components that can be created in SPT: |
| [Self-Contained](SPT Training/Components/SelfContained.md) | 203 | - | These are components that are created from scratch, with no preexisting code other than the FB_ComponentBase. They can be a simple component for a single output, or a more complex ... |
| [Extending an Existing Component](SPT Training/Components/ExtendingExisting.md) | 44 | - | Now that we have a working component, we will use it to build another component. With 2 solenoids we can build a cylinder. We do have the choice of building a complex component tha... |
| [Wrapping an Existing Function Block](SPT Training/Components/WrappingFB.md) | 9 | - | Wrapping an Existing Function Block |
| [Wrapping a Library](SPT Training/Components/WrappingLibrary.md) | 9 | - | Wrapping a Library |
| [Overview](SPT Training/Components/SOLIDOverview.md) | 29 | - | By adhering to the SOLID principles, you can create components that are easier to maintain, test, and extend, ultimately leading to a more robust and flexible system. The idea of S... |
| [Examples](SPT Training/Components/SOLIDExamples.md) | 21 | - | The following examples demonstrate the application of SOLID principles in creating reusable components. Each example focuses on a specific component type, illustrating how to imple... |
| [Digital Output](SPT Training/Components/Examples/DigitalOutput.md) | 74 | - | A simple Digital Output component can be created using the SOLID principles outlined in the SOLID Overview document. This example will demonstrate how to create a reusable Digital ... |
| [Solenoid Bank](SPT Training/Components/Examples/SolenoidBank.md) | 114 | - | A solenoid bank will often be used in industrial automation to control multiple pneumatic actuators. Some vendors provide a single word as the output for controlling multiple solen... |
| [Digital Input](SPT Training/Components/Examples/DigitalInput.md) | 61 | - | A simple Digital Input component can be created using the SOLID principles outlined in the SOLID Overview document. This example will demonstrate how to create a reusable Digital I... |
| [Single Output](SPT Training/Components/Examples/CylinderSingleOutput.md) | 115 | - | A cylinder component can be created using the SOLID principles outlined in the SOLID Overview document. This example will demonstrate how to create a reusable Cylinder component th... |
| [Dual Output](SPT Training/Components/Examples/CylinderDualOutput.md) | 114 | - | We can modify the Cylinder component to use two digital outputs for controlling a double-acting pneumatic cylinder. This example will demonstrate how to create a reusable Cylinder ... |
| [Dual Output with Sensor Feedback](SPT Training/Components/Examples/CylinderDualOutputWithFeedback.md) | 190 | - | In order to add sensor feedback to the CylinderDualOutput component, we could modify the existing interface to include sensor inputs for position feedback. This would allow us to v... |
| [Overview](SPT Training/ControlSource.md) | 28 | - | A Control Source provides a way to connect an external controller to a specific FB_PackML_BaseModule, this could be the Machine Module or any Equipment module. The external compone... |
| [Trace Messages](SPT Training/Alarms/TraceMessages.md) | 43 | - | Trace messages can be used to log messages to the Output window. Any Function Block that inherits from the FB_BaseFB in the SPT Base Types library will be able to use the Trace() m... |
| [Event Logger](SPT Training/Alarms/EventLogger.md) | 25 | - | The framework uses the Event Logger for its Alarms. While this provides a great deal of flexibility, it also provides some complexity. At a minimum there are 2 separate parts of th... |
| [Simple Alarms](SPT Training/Alarms/SimpleAlarms.md) | 156 | - | Alarms require a tmc file that contains generic information and configuration about the Event Class, along with PLC code to assign an Alarm function block to an Event Class, and th... |
| [Component Alarms](SPT Training/Alarms/ComponentAlarms.md) | 179 | - | This section will build upon the information covered in the Simple Alarms above; however, we will now implement alarms at the component level within the SPT Framework. If you did n... |
| [Monitoring Alarms](SPT Training/Alarms/MonitoringAlarms.md) | 209 | - | This section is a continuation of the principles covered in SPT Framework Alarms section above. |
| [Resetting Alarms](SPT Training/Alarms/ResettingAlarms.md) | 147 | - | If there are no Components of the Machine then we can clear the Machine Alarms and let the SUPER^.Clearing() handle the rest. But if the Machine Module has one or more components t... |
| [Safety Monitoring](SPT Training/SafetyMonitoring.md) | 121 | - | Safety hardware, along with TwinSAFE Groups and Function Blocks, can be monitored through their available State and Diag variables. The SPT Diagnostic library provides the necessar... |
| [Sample Code](SPT Training/SampleCode.md) | 41 | - | SPT VM Axis: Displays how an axis in one EM can be coupled to an axis in another EM. |
| [AlarmsAndEvents](SPT Training/Alarms/AlarmsAndEvents.md) | 7 | - | AlarmsAndEvents |
| [PackMLStateMachine](SPT Training/PackMLStateMachine.md) | 9 | - | Calling the state methods Using SequenceState and DesendentSequenceState |
| [Project settings](SPT Training/StartingNewTwinCATProject.md) | 57 | - | Project settings |
| [Samples](SPT Training/samples.md) | 194 | - | https://github.com/im-luka/markdown-cheatsheet |

## SPT_Base_Types

Core framework base classes and interfaces (FB_BaseFB, FB_CyclicFB, FB_ComponentBase, FB_PackML_BaseModule, alarms, PackML tags).

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Overview](SPT_Base_Types/index.md) | 336 | - | Throughout the framework libraries a common pattern is used for initialization routines and how they are called. |
| [Interfaces](SPT_Base_Types/interfaces.md) | 191 | `I_BaseFB`, `I_CyclicFB`, `I_ComponentBase`, `I_PackML_BaseModule` (+2) | Defines the most basic functionality of any function block used within the framework |
| [Function Blocks](SPT_Base_Types/functionblocks.md) | 717 | `FB_BaseFB`, `FB_ComponentBase`, `FB_ControlSource`, `FB_CyclicFB` (+2) | (abstract, implements I_BaseFB) |
| [Data Types](SPT_Base_Types/duts.md) | 281 | `E_AlarmResponse`, `E_PMLUnitMode`, `ST_ComponentBase_HMI`, `ST_ComponentBase_Config` (+8) | Data Types |
| [Globals/Parameters](SPT_Base_Types/globals.md) | 46 | `Parameters_PackML_Base`, `Parameters_Tracing`, `Tracing` | Globals/Parameters |
| [Changelog](SPT_Base_Types/changelog.md) | 211 | - | - Changed of Data Type to address warning for Implicit conversion in FB_NextAvailablePackMLCommands.GetCommands |

## SPT_Components

Standard machine components: cylinders, sensors, solenoid banks, Modbus RTU, motion control, and vision components.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Overview](SPT_Components/index.md) | 26 | - | Collection of function blocks implementing I_ComponentBase. All components follow the pattern laid out in HMI DUT Pattern. |
| [Cylinders](SPT_Components/cylinders.md) | 186 | `I_Solenoid`, `FB_DoubleSolenoid`, `FB_DoubleSolenoidFeedback`, `FB_SingleSolenoid` (+9) | Defines basic required functionality of all cylinders. |
| [MODBUS-RTU](SPT_Components/modbusrtu.md) | 185 | `FB_Component_ModbusRTUMaster`, `I_ModbusConsumer`, `I_ModbusProvider`, `ST_ModbusOperation` (+2) | Contains required function blocks and logic to implement a Modbus-RTU master. Single and multi-drop configurations are supported. |
| [Motion Control](SPT_Components/motioncontrol.md) | 106 | `FB_Component_BasicAxis`, `FB_Component_BasicSlaveAxis`, `FB_Component_CamSlaveAxis`, `ST_AxisBase_HMI` (+3) | Wrapper function block adding I_ComponentBase properties and methods to FB_BasicAxis. All motion method calls have the same signature as FB_BasicAxis. |
| [PackML Event](SPT_Components/PackMLEvent.md) | 118 | `ST_EventInfo`, `ST_PackML_aEventInfo`, `ST_PackML_aMsgState`, `FB_ListenerBase2` | This function block is used as a component usually at the machine level. This component will listen to the TcEvents and add them to the Pack ML Admin tags as needed. |
| [Sensors](SPT_Components/sensors.md) | 117 | `I_DigitalSensorBase`, `FB_DigitalSensor`, `E_DebounceMode`, `E_SensorSimulationMode` (+4) | 1FUNCTION_BLOCK FB_DigitalSensor EXTENDS FB_ComponentBase IMPLEMENTS I_DigitalSensorBase Basic digital input processor for digital signals. Includes locally-defined HardwareInput A... |
| [FB_SolenoidBankBase](SPT_Components/examples/solenoidbankbase.md) | 141 | - | This function block will allow you to use a network and any number of cylinders to write to the memory as needed. In this sample, we will use a Festo CPX-FB38 64Byte. This module f... |
| [Guide to write a Component](SPT_Components/ComponentGuide.md) | 260 | - | It is necessary to be familiar with the Design Guide of the SPT Framework. |
| [Changelog](SPT_Components/changelog.md) | 249 | - | - NC superimposed moves |
| [VisionBlob](SPT_Components/Vision/VisionBlob.md) | 158 | - | VisionBlob |
| [VisionConcept](SPT_Components/Vision/VisionConcept.md) | 70 | - | This is the documentation on the SPT Vision Library objects. |
| [VisionDetection](SPT_Components/Vision/VisionDetection.md) | 74 | `FB_VisionDetection`, `E_VisionTools` | The concept is that this FB and its methods will use the base class to take a picture and the process it and return elements that fit the processing with the following Results as a... |
| [VisionPLC](SPT_Components/Vision/VisionPLC.md) | 57 | `FB_PlcCameraBase` | The PLC Camera Base handles the PLC to Camera interaction. By separating the PLC task and Vision task, the PLC task is allowed to run at a faster clock cycle than the Vision task s... |
| [VisionPlayback](SPT_Components/Vision/VisionPlayback.md) | 104 | `FB_VideoPlaybackControl`, `GVL_Images2Video`, `FB_ListenerBase2`, `I_CyclicFB & I_BaseFB` | This is a function block to add the feature of buffering the images from a vision system and then stitch them together to create a video. In order to do this, the PLC will communic... |
| [Vision Task](SPT_Components/Vision/VisionTask.md) | 134 | `FB_VisionBase` | The design is to have a Vision Base object that can have all things needed to setup and run a camera and take a picture. Then the extended classes would be implement the ProcessIma... |

## SPT_Vision

TwinCAT Vision concept, PLC task, vision task, blob processing, detection, and playback.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Overview](SPT_Vision/VisionConcept.md) | 70 | - | This is the documentation on the SPT Vision Library objects. |
| [Vision Task](SPT_Vision/VisionTask.md) | 134 | `FB_VisionBase` | The design is to have a Vision Base object that can have all things needed to setup and run a camera and take a picture. Then the extended classes would be implement the ProcessIma... |
| [PLC Task](SPT_Vision/VisionPLC.md) | 57 | `FB_PlcCameraBase` | The PLC Camera Base handles the PLC to Camera interaction. By separating the PLC task and Vision task, the PLC task is allowed to run at a faster clock cycle than the Vision task s... |
| [Overview](SPT_Vision/VisionDetection.md) | 74 | `FB_VisionDetection`, `E_VisionTools` | The concept is that this FB and its methods will use the base class to take a picture and the process it and return elements that fit the processing with the following Results as a... |
| [Vison Processing Blob](SPT_Vision/VisionBlob.md) | 158 | - | Vison Processing Blob |
| [Overview](SPT_Vision/VisionPlayback.md) | 104 | `FB_VideoPlaybackControl`, `GVL_Images2Video`, `FB_ListenerBase2`, `I_CyclicFB & I_BaseFB` | This is a function block to add the feature of buffering the images from a vision system and then stitch them together to create a video. In order to do this, the PLC will communic... |
| [Changelog](SPT_Vision/changelog.md) | 53 | - | - Using TwinCAT 3.1.4026 |

## SPT_Event_Logger

TwinCAT Event Logger wrapper functions and integration.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Overview](SPT_Event_Logger/index.md) | 9 | - | Contain helper functions for interacting with the Tc3_EventLogger library. |
| [Functions](SPT_Event_Logger/functions.md) | 98 | `F_ClearAllEventsInClass`, `F_CreateAllEventsInClass`, `F_GetMaxSeverityRaised`, `F_RaiseAlarm` (+3) | Clears any events within Alarms that may have been raised. |
| [Changelog](SPT_Event_Logger/changelog.md) | 53 | - | - Events Function Block |

## SPT_Kinematic

Kinematic transformations and coordinated motion components.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Overview](SPT_Kinematic/index.md) | 172 | - | Integration of Beckhoff Kinematic Transformation TF511x into SPT-Framework. |
| [Quickstart](SPT_Kinematic/quickstart.md) | 106 | - | This manual requires a basic understanding of the SPT-Library functions. To utilize the SPT_Kinematic library, the Beckhoff Advanced Motion Package needs to be installed. The packa... |
| [Example Code](SPT_Kinematic/exampleCode.md) | 603 | - | E.g. Scara or Delta. Can be used for Kinematics up to DOF=4. |
| [Interfaces](SPT_Kinematic/interfaces.md) | 119 | `I_KinematicAxisRef`, `I_KinematicGroup`, `I_Kinematic`, `I_KinematicCm` (+1) | Interface to access connection to ACS and MCS Axis Objects. |
| [Function Blocks](SPT_Kinematic/functionblocks.md) | 627 | `FB_KinematicAxisRef`, `FB_KinematicGroup`, `FB_ComponentKinematicBase`, `FB_KinematicMotionAmpBase` (+3) | (implements I_KinematicAxisRef) |
| [Data Types](SPT_Kinematic/duts.md) | 189 | `E_KinematicDOF`, `E_AcsJoint`, `E_McsAxis`, `ST_KinematicPosition` (+6) | Advanced Motion Pack Space Point incl. required parameter for move. This struct can be used to create Machine Point Management System (e.g. Teaching). |
| [Globals/Parameters](SPT_Kinematic/globals.md) | 38 | `Parameter_Kinematic`, `KINEMATIC_CONSTANTS` | Globals/Parameters |
| [Changelog](SPT_Kinematic/changelog.md) | 89 | - | - Using TwinCAT 3.1.4026 |

## SPT_MotionControl

Single-axis and multi-axis motion control components, DUTs, interfaces, and parameters.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Overview](SPT_MotionControl/index.md) | 209 | - | General-purpose NC axis wrapper function blocks. This function block can be used without any PackML-related functions and does not by itself implement any of the component model in... |
| [Interfaces](SPT_MotionControl/interfaces.md) | 153 | `I_BasicAxis`, `I_BasicSlaveAxis`, `I_CamSlaveAxis`, `I_MotionSequence` | (extends I_CyclicFB) |
| [Function Blocks](SPT_MotionControl/functionblocks.md) | 376 | `FB_BasicAxis`, `FB_BasicSlaveAxis`, `FB_CamSlaveAxis`, `FB_HomeRoutine_AbsHoming` (+5) | (extends FB_CyclicFB, implements I_BasicAxis) |
| [Data Types](SPT_MotionControl/duts.md) | 144 | `E_CamAxisState`, `E_CamSyncMode`, `ST_AbsHomeParameters`, `ST_CamParameters` (+2) | When StartSync() is called, a modulo move will be performed to position the slave according to the selected cam table. ST_CamParameters.SyncMode specifies how this move should be e... |
| [Globals/Parameters](SPT_MotionControl/globals.md) | 19 | `Parameters_MotionControl` | Globals/Parameters |
| [Changelog](SPT_MotionControl/changelog.md) | 133 | - | - FB_HomeRoutine_AbsHoming |

## SPT_Utilities

Utility function blocks, helper functions, interfaces, and data types.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Overview](SPT_Utilities/index.md) | 9 | - | Miscellaneous functions and function blocks for a variety of common tasks. |
| [Interfaces](SPT_Utilities/interfaces.md) | 60 | `I_TraceListener`, `I_Tree_IndexBased`, `I_JsonFileHandler` | Defines basic required functionality trace listener function blocks |
| [Function Blocks](SPT_Utilities/functionblocks.md) | 345 | `FB_FIFO_ULINT_Array`, `FB_MessageListener`, `FB_SimpleRateLimiter`, `FB_TraceListenerBase` (+2) | Adds Entry to the buffer. Returns TRUE on success, FALSE if buffer is full. |
| [Functions](SPT_Utilities/functions.md) | 70 | `F_ApplyScaling`, `F_CompareLREAL`, `F_CompareREAL`, `F_LREAL_RoundToPlace` | Generic analog scaling function |
| [Data Types](SPT_Utilities/duts.md) | 51 | `ST_ScalingParameters`, `ST_TraceMessage`, `ST_Tree_IndexBased_Node` | Data Types |
| [Changelog](SPT_Utilities/changelog.md) | 102 | - | - FB_Component_JsonFileHandler: changed internal datatype that was creating a warning message when compiling |

## SPT_NCI

Numerical Control Interpolation (NCI) components, interfaces, and data types.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Overview](SPT_NCI/index.md) | 64 | - | Component to use functionalities of Beckhoff NCI TF5100 within the SPT Framework. |
| [Interfaces](SPT_NCI/interfaces.md) | 60 | `I_NciChannel`, `I_NciBase` | Connection to Nci Channel, access to Channel IO via this interface. |
| [Function Blocks](SPT_NCI/functionblocks.md) | 129 | `FB_Component_NciBase`, `FB_Component_NciReadWriteRParameter` | (extends FB_ComponentBase, implements I_NciChannel and I_NciBase) |
| [Data Types](SPT_NCI/duts.md) | 68 | `ST_NciChannel`, `ST_NciBase_HMI`, `ST_NciBase_Config`, `ST_NciBase_Command` (+1) | Data Types |
| [Changelog](SPT_NCI/changelog.md) | 41 | - | - Using TwinCAT 3.1.4026 |

## SPT_Diagnostic

Hardware and EtherCAT diagnostic function blocks, interfaces, and data types.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Overview](SPT_Diagnostic/index.md) | 27 | - | This collection of Function Blocks targets the evaluation of the TwinCat Systems which provide extended Diagnostic information. |
| [Interfaces](SPT_Diagnostic/interfaces.md) | 89 | `I_SafetyBase`, `I_SafetyReset`, `I_SafetySimulation`, `I_Diagnostic` (+2) | (extends I_CyclicFB) |
| [Function Blocks](SPT_Diagnostic/functionblocks.md) | 125 | `FB_Component_Safety_Base`, `FB_Component_Safety_Group`, `FB_Component_Safety_AndOrFB`, `FB_Component_Safety_ConnectionFB` (+6) | (extends FB_ComponentBase, implements I_SafetyBase, I_SafetySimulation) |
| [Data Types](SPT_Diagnostic/duts.md) | 193 | `ST_SafetyStateDiag`, `E_ComponentSafetyConnection_State`, `E_ComponentSafetyEdm_State`, `E_ComponentSafetyEStop_State` (+8) | Data Types |
| [Changelog Diagnostic](SPT_Diagnostic/changelog_diagnostic.md) | 35 | - | - Using TwinCAT 3.1.4026 |
| [Changelog EtherCAT](SPT_Diagnostic/changelog_ethercat.md) | 26 | - | - Replaced EC_MAX_SLAVES with Parameter_EtherCATMaster.EC_MAX_SLAVES |

## SPT_XPlanar

Beckhoff XPlanar planar motor system components, interfaces, and globals.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Changelog](SPT_XPlanar/changelog.md) | 47 | - | - Movers queuing in stations |
| [Function Blocks](SPT_XPlanar/functionblocks.md) | 115 | `FB_Component_XPlanar`, `FB_XPlanarMover`, `FB_MoverQueue`, `FB_XPlanarStationBase` (+1) | (extends FB_ComponentBase) Function block that allows for an implementation of and XPlanar system as a component of a Machine. |
| [Interface Properties (ip)](SPT_XPlanar/globals.md) | 15 | - | Arrays of Mover, Track Segment, and Station interfaces for use within the application. |
| [Overview](SPT_XPlanar/index.md) | 116 | - | A modular XPlanar control component function block with minimal overhead built on the XPlanar Standard and XPlanar Utility libraries that can easily scale to custom and/or larger p... |
| [Interfaces](SPT_XPlanar/interfaces.md) | 97 | `I_XPlanarMover`, `I_XPlanarStation`, `I_XPlanarTrack` | Defines required functionality for an XPlanar mover. |

## SPT_XTS

Beckhoff XTS eXtended Transport System components (XPU, movers, stations), DUTs, quickstart, and examples.

| Page | Lines | Symbols | Summary |
| --- | ---: | ---: | --- |
| [Changelog](SPT_XTS/changelog.md) | 58 | - | - Track management functionality |
| [DUTs](SPT_XTS/duts.md) | 250 | `E_ApplicationStationState`, `E_Colors_ARGB`, `E_MoverAssignmentRecoverySource`, `E_XTSState` (+3) | DUTs |
| [Example Stations](SPT_XTS/examplestations.md) | 200 | `FB_XTS_QueueStation`, `FB_XTS_SimpleStation` | While XTS is constantly being used in more complex and interesting ways, many applications are relatively basic: a closed loop with various "stations" along the track where movers ... |
| [Function Blocks](SPT_XTS/functionblocks.md) | 190 | `FB_Component_XPU`, `FB_MoverQueue`, `FB_TrackingRegister_Movers`, `FB_XTS_StationBase` | (FINAL, extends FB_ComponentBase, implements I_XTS_Xpu) |
| [Globals/Parameters](SPT_XTS/globals.md) | 57 | `Parameters_XTS` | Globals/Parameters |
| [Overview](SPT_XTS/index.md) | 96 | - | The XPU component serves as a wrapper to functions and classes provided by the Tc3_XTS_Utility library. |
| [Interfaces](SPT_XTS/interfaces.md) | 178 | `I_XTS_ApplicationStation`, `I_XTS_InfoStation`, `I_XTS_Mover`, `I_XTS_Part` (+3) | Application Stations are the function blocks that hold the actual logic of a machine station. They are responsible for positioning movers and performing any other operations on the... |
| [QuickStart](SPT_XTS/quickstart.md) | 252 | `FB_Machine` | This process can take a few different paths, but the end goal is to have the XTS system laid out in your TwinCAT project. This layout should include: |
| [GetMovers()](SPT_XTS/stationprogrammingnotes.md) | 133 | - | InfoStations (internal to XPU component) are responsible for delivering to the Application Station a buffer of interface pointers which the Application Station then uses to command... |
