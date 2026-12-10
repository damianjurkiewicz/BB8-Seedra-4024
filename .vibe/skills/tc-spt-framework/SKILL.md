---
name: tc-spt-framework
description: Load this skill whenever implementing or modifying SPT Framework code (Beckhoff SPT Base Types / PackML) in TwinCAT 3.1.4024.65 — Machine Modules, Equipment Modules (Submodules), Components, PackML state machines, interface-based Dependency Injection, FB_TcAlarm/EventLogger alarms, ADSRLOG debug traces, or TcUnit unit tests with interface mocks. Covers FB_PackML_BaseModule / FB_ComponentBase / FB_CyclicFB inheritance, CyclicLogic()/Initialize()/SUPER^ lifecycle, RegisterSubmodule/RegisterComponent, I_... interfaces, Properties, and the strict rule: dependencies only via interfaces (never POINTER TO / ADR() / ^ / REF= in module logic).
---

# SPT Framework (TwinCAT 3.1.4024.65) — architektura, wzorce, szablony, testy

Skill obowiązuje dla projektów na **TwinCAT 3.1 Build 4024.65** (TcXaeShell.DTE.15.0). ZAKAZ składni TwinCAT 4026+.
Język kodu: IEC 61131-3 Structured Text (ST). Identyfikatory: zgodnie ze skillem `tc-naming-conventions` (FB_, I_, ST_, E_, prefiksy węgierskie dla zmiennych, PascalCase dla metod/properties).
Źródła lokalne: `C:\local-SPT-Libraries\docs`, `C:\Users\Ewelina\Documents\SPT_V4_Samples`, `C:\Users\Ewelina\Documents\PackML_PLC_Example`, kod wzorcowy: projekt Seedra (`BB8-Seedra-4024`).

## 1. Hierarchia dziedziczenia

```
FB_CyclicFB
├── FB_PackML_BaseModule  (IMPLEMENTS I_PackML_BaseModule)   ← Machine Module ORAZ każdy Equipment Module (Submodule)
│     └── FB_Machine            EXTENDS FB_PackML_BaseModule            (Seedra: Machine/FB_Machine.TcPOU)
│     └── FB_GantryXYZ          EXTENDS FB_PackML_BaseModule IMPLEMENTS I_GantryConfigProvider
├── FB_ComponentBase      (IMPLEMENTS I_ComponentBase)       ← każdy Component
│     └── FB_Cylinder           EXTENDS FB_ComponentBase IMPLEMENTS I_Cylinder
│     └── FB_NciChannel         EXTENDS FB_ComponentBase IMPLEMENTS I_NciChannelBase
└── (helper FB bez PackML)     EXTENDS FB_CyclicFB IMPLEMENTS I_...
      └── FB_ExecutorBase       EXTENDS FB_CyclicFB IMPLEMENTS I_MachiningExecutor, I_BB8Specification
      └── FB_RecipeBase         IMPLEMENTS I_RecipeBuilder   (samodzielny, bez bazy)
```

Zasady:
- **Machine Module i Equipment Module dziedziczą po `FB_PackML_BaseModule`** (biblioteka SPT Base Types). PackML definiuje Machine/Equipment/Component; SPT używa nazwy *Submodule* zamiast Equipment Module, żeby móc grupować EM w wielu poziomach.
- **Component dziedziczy po `FB_ComponentBase`** i implementuje własny interfejs `I_...`.
- Submoduły i komponenty rejestrujemy w rodzicu przez interfejsy: `RegisterSubmodule(...)` przyjmuje `I_PackML_BaseModule`, `RegisterComponent(...)` przyjmuje `I_ComponentBase`.
- Helpery (executory, buildery, writer-y) nie mają maszyny stanów PackML — dziedziczą po `FB_CyclicFB` (lub są samodzielne) i implementują `I_...`.

## 2. Cykl życia: CyclicLogic() / Initialize() / metody stanów PackML

### 2.1 CyclicLogic() — WZORZEC OBOWIĄZKOWY

Każdy moduł i komponent, który nadpisuje `CyclicLogic()`, MUSI mieć na początku:

```st
METHOD PUBLIC CyclicLogic
IF NOT _InitComplete THEN
    _InitComplete := Initialize();
    RETURN;
END_IF

SUPER^.CyclicLogic();   // wywołanie bazy — uruchamia maszynę stanów i cykliczne wywołania zarejestrowanych submodułów/komponentów

// ... własna logika modułu ...

// aktualizacja severity alarmów — ZAWSZE PO SUPER^.CyclicLogic()!
// (baza resetuje _CurrentAlarmSeverity do Verbose, więc przed SUPER^ wynik zostałby nadpisany)
_CurrentAlarmSeverity := F_GetMaxSeverityRaised(Alarms := ModuleAlarms, CurrentSeverity := _CurrentAlarmSeverity);
_Error := _CurrentAlarmSeverity >= TcEventSeverity.Error;
END_METHOD
```

### 2.2 Initialize() — wzorzec sekwencyjny (CASE DescendantSequenceState)

```st
METHOD PROTECTED Initialize : BOOL
VAR
    i : UDINT;
END_VAR
Initialize := FALSE;   // OBOWIĄZKOWE na początku!
CASE DescendantSequenceState OF
    0:
        // Rejestracja submodułów i komponentów — PRZED SUPER^.Initialize()
        RegisterSubmodule(GantryXYZ);
        RegisterComponent(AxisX);
        RegisterComponent(CylinderMain);

        _LogModeChanges  := FALSE;
        _LogStateChanges := FALSE;
        DescendantSequenceState := DescendantSequenceState + 10;

    10:
        // ... kolejne kroki konfiguracji (kopiowanie nazw trybów, przekazanie configu, DI) ...
        DescendantSequenceState := DescendantSequenceState + 10;

    20:
        // OSTATNI KROK — wywołanie bazy, bez tego InitComplete nigdy nie będzie TRUE
        IF SUPER^.Initialize() THEN
            DescendantSequenceState := DescendantSequenceState + 10;
        END_IF

    30:
        Initialize := TRUE;
END_CASE
END_METHOD
```

Uwagi:
- W SPT V4 deklarujemy w rodzicu tablice inicjalizacyjne interfejsów:
  `ipSubModules_Init : ARRAY[1..Parameters_PackML_Base.MAX_NO_OF_SUBMODULES] OF I_PackML_BaseModule := [];`
  `ipComponents_Init : ARRAY[1..Parameters_PackML_Base.MAX_NO_OF_COMPONENTS] OF I_ComponentBase := [];`
  Instancje przekazujemy do `RegisterSubmodule` / `RegisterComponent`, a baza przepisuje je do wewnętrznych tablic `ipSubModules` / `ipComponents`.
- `Initialize()` wykonuje się przez wiele skanów (stąd CASE + `DescendantSequenceState`), aż zwróci TRUE.

### 2.3 Metody stanów PackML (acting states)

`FB_PackML_BaseModule` ma metodę dla każdego stanu: `Starting`, `Execute`, `Holding`, `Suspending`, `Completing`, `Stopping`, `Aborting`, `Resetting`, `Clearing`.
W EM nadpisujemy tylko potrzebne stany. Wzorzec (z Seedra FB_Machine/FB_GantryXYZ):

```st
METHOD PROTECTED Execute
CASE _CurrentMode OF
    E_PMLUnitMode.ePMLUnitMode_Production:
        CASE SequenceState OF
            0:
                NoStateTasksToComplete := FALSE;
                // ... własna logika kroku 0 ...
                SequenceState := 10;
            10:
                // ... akcja; gdy skończona:
                IF warunekZakończenia THEN
                    StateTasksComplete := TRUE;
                    StateComplete();          // wyjście ze stanu "acting"
                END_IF
        END_CASE

    E_PMLUnitMode.ePMLUnitMode_Maintenance, E_PMLUnitMode.ePMLUnitMode_Manual:
        StateTasksComplete := TRUE;           // tryby nieprodukcyjne — brak akcji
END_CASE

SUPER^.Execute();   // ZAWSZE na końcu metody stanu!
END_METHOD
```

- Stany "acting" (Starting/Execute/Completing/Aborting/Resetting/Clearing/...) kończą się przez `StateComplete()` (lub `StateTasksComplete := TRUE`), stany "waiting" przechodzą przez komendę `ChangeState(...)`.
- Nie wywołuj `StateComplete()` "na zapas" — gdy nie jesteś pewien, wywołaj `SUPER^.Metoda()` po własnym kodzie i pozwól bazie to obsłużyć.
- Na poziomie Machine Module zazwyczaj NIE nadpisujemy metod stanów, jeśli nie trzeba — wystarczy `CyclicLogic()`.
- Inne często nadpisywane metody: `HMICommunication()`, `HMIPermissions()`, `SubModuleMonitor()` (moduły), `Monitoring()`, `CreateEvents()`, `Clearing()`.

### 2.4 Komendy PackML i Control Source

```st
THIS^.ChangeState(E_PMLCommand.ePMLCommand_Start);   // /ePMLCommand_Abort, ePMLCommand_Reset, ePMLCommand_Stop, ePMLCommand_Clear ...
GantryXYZ.ChangeState(E_PMLCommand.ePMLCommand_Start); // komenda w dół hierarchii do submodułu
```

Control Source (HMI/przyciski/OPC) dziedziczy `FB_ControlSource`, implementuje `I_PackML_ExternalController` i rejestruje się w Machine Module:
`IF NOT ControlSource_HMI.Registered THEN Seedra.RegisterExternalController(ControlSource_HMI); END_IF` — w `Initialize()` głównego POU (MAIN).

## 3. Dependency Injection — ZASADA ARCHITEKTONICZNA (KRYTYCZNA)

**Wszystkie zależności (komponenty, submoduły, usługi, buildery, writer-y) wstrzykujemy WYŁĄCZNIE przez interfejsy `I_...`** — przez `PROPERTY` lub metody inicjalizujące (`FB_init` / `Initialize()` / dedykowane metody jak `InitializeFactory`).

**BEZWZGLĘDNY ZAKAZ** w logice modułów, komponentów i testów:
- `POINTER TO`, `ADR()` + dereferencja `^`, `REFERENCE TO ... REF=`.
- Zamiast tego: zmienna typu interfejsu + kontrola `IF ipX <> 0 THEN ... END_IF` przed każdym użyciem.

Jedyne dopuszczalne wyjątki to miejsca wymuszone sygnaturą bibliotek:
- `pInitEvent := ADR(TC_EVENTS.Xxx.InitReferenceEvent)` w `CreateEvents()` (powiązanie klasy zdarzeń TMC),
- `REFERENCE TO FB_TcEvent` w callbackach listenera `Tc3_EventLogger` (`OnAlarmRaised` itp.),
- `REFERENCE TO ARRAY [...]` w property interfejsu przekazującym tablicę (np. `I_RecipeBuilder.HolesDrill`).

Przykłady DI z Seedra:

```st
// Fabryka zwraca interfejs buildera; wstrzyknięcie do submodułu przez property:
GantryXYZ.RecipeBuilder := RecipeFactory.GetBuilder(GantryXYZ.ProgramIdRequested);

// Przekazanie tego samego interfejsu w dół do executorów (property w FB_ExecutorBase):
ExecutorCutX.RecipeBuilder := _RecipeBuilder;

// Wstrzyknięcie writer-a geometrii do buildera (I_GeometryWriter):
_RecipeBuilder.GeometryWriter := ExecTangentialFeed;

// Wstrzyknięcie przez metodę inicjalizującą:
RecipeFactory.InitializeFactory(Config := ConfigManager.Config, ConfigProvider := GantryXYZ);

// Zawsze przed użyciem interfejsu:
IF _RecipeBuilder <> 0 THEN
    _RecipeBuilder.Build();
    IF _RecipeBuilder.Done THEN ... END_IF
END_IF
```

## 4. Interfejsy `I_...` i Properties

Interfejs deklarujemy w pliku `.TcIO`:

```st
INTERFACE I_Cylinder
PROPERTY Error    : BOOL
PROPERTY Extended : BOOL
PROPERTY Retracted : BOOL
METHOD Extend
METHOD Retract
END_INTERFACE
```

FB implementujący interfejs: `FUNCTION_BLOCK FB_Cylinder EXTENDS FB_ComponentBase IMPLEMENTS I_Cylinder`.
Property w FB — nazwa PascalCase, backing field wg konwencji projektu (w klasach SPT i Seedra pola powiązane z bazą mają prefix `_`, np. `_Extended`; nowe własne pola wg `tc-naming-conventions`):

```st
PROPERTY RecipeBuilder : I_RecipeBuilder
VAR
END_VAR
RecipeBuilder := _RecipeBuilder;      // GET
---
VAR
END_VAR
_RecipeBuilder := RecipeBuilder;      // SET — tu możemy też propagować dalej (patrz FB_GantryXYZ: property RecipeBuilder rozsyła _RecipeBuilder do wszystkich executorów)
```

## 5. Alarmy, komunikaty, logowanie

**Podział logów (ważne):**
- **Debug / trace podczas developmentu** → `ADSRLOG` / `ADSLOGSTR` (Tc2_System), np. `Tc2_System.ADSLOGSTR(ADSLOG_MSGTYPE_INFO, 'Seedra.Gantry step %d', nStep);`
- **Logi maszyny i operatora (produkcja)** → `Tc3_EventLogger`: klasy zdarzeń w TMC + `FB_TcAlarm` + listener (`FB_ListenerBase2`).

### 5.1 Alarmy komponentu/modułu (FB_TcAlarm)

```st
VAR
    CylinderAlarms : ARRAY[1..CYLINDER_ALARM_COUNT] OF FB_TcAlarm;
END_VAR
VAR CONSTANT
    CYLINDER_ALARM_COUNT : INT := 3;   // indeks 1 = InitReferenceEvent (nie podnoszony ręcznie)
END_VAR

// CreateEvents — OBOWIĄZKOWO przy nadpisaniu:
METHOD PROTECTED CreateEvents
F_CreateAllEventsInClass(
    Alarms     := CylinderAlarms,
    ClassSize  := SIZEOF(TC_EVENTS.CylinderAlarms),
    pInitEvent := ADR(TC_EVENTS.CylinderAlarms.InitReferenceEvent),
    Prefix     := Name);          // lub _Name w komponencie
SUPER^.CreateEvents();
END_METHOD

// Podnoszenie alarmu — ZAWSZE z guardem bRaised (inaczej co cykl nowy event):
IF _Extending AND MovementTimer.Q AND NOT CylinderAlarms[E_CylinderAlarms.ExtendTimeout].bRaised THEN
    RaiseAlarmWithStrings(CylinderAlarms[E_CylinderAlarms.ExtendTimeout], '', '');
    // lub: F_RaiseAlarmWithStringParameters(Alarm := ..., String_1 := Name, String_2 := ..., String_3 := ...);
END_IF

// Kasowanie:
CylinderAlarms[E_CylinderAlarms.ExtendTimeout].Clear(0, 0);
// lub całej klasy w Clearing/Reset: F_ClearAllEventsInClass(Alarms := CylinderAlarms);
```

- W komponencie warunki alarmowe umieszczamy w `Monitoring()` (wywoływane cyklicznie przez bazę) i na końcu dajemy `SUPER^.Monitoring();`.
- Severity zbiorcza — patrz §2.1 (po `SUPER^.CyclicLogic()`).
- Reakcja na alarmy na poziomie modułu: `SubModuleMonitor()` z `CASE _ParentFaultResponseDefinitions[CurrentAlarmSeverity] OF E_AlarmResponse.Abort_Immediate: AbortImmediate(); ...` (patrz FB_Machine.SubModuleMonitor).

### 5.2 Listener EventLoggera (Seedra: FB_EventLoggerListener)

```st
fbListenerFilter.Clear().Severity.GreaterThan(0);
hrListener := fbMessageListener.Subscribe2(fbListenerFilter);   // w Initialize
// w CyclicLogic: fbMessageListener.Execute();
// callbacki: OnAlarmRaised / OnMessageSent / OnAlarmCleared / OnAlarmConfirmed (REFERENCE TO FB_TcEvent — wyjątek od zakazu REF=)
// pobieranie tekstu: fbRequestEventText.Request(eventClass := fbEvent.EventClass, nEventId := fbEvent.nEventId, nLangId := TcLcid.en_US, ipArgs := fbEvent.ipArguments);
```

## 6. Szablony kodu (TwinCAT 3.1.4024.65, ST)

### 6.1 Szkielet Komponentu (EXTENDS FB_ComponentBase IMPLEMENTS I_...)

```st
FUNCTION_BLOCK FB_ExampleComponent EXTENDS FB_ComponentBase IMPLEMENTS I_ExampleComponent
VAR
    // stan (pola powiązane z bazą — prefix '_' jak w SPT)
    _Error  : BOOL;
    _Busy   : BOOL;
    _Done   : BOOL;

    // zależność wstrzykiwana WYŁĄCZNIE przez interfejs
    _ipConfig : I_ExampleConfigProvider;

    // alarmy komponentu (klasa z TMC)
    ExampleAlarms : ARRAY[1..EXAMPLE_ALARM_COUNT] OF FB_TcAlarm;

    fbTimer : TON;
END_VAR

VAR CONSTANT
    EXAMPLE_ALARM_COUNT : INT := 3;
END_VAR

// ---------- DI przez property ----------
PROPERTY ConfigProvider : I_ExampleConfigProvider
VAR
END_VAR
ConfigProvider := _ipConfig;
---
VAR
END_VAR
_ipConfig := ConfigProvider;

// ---------- CreateEvents ----------
METHOD PROTECTED CreateEvents
F_CreateAllEventsInClass(
    Alarms     := ExampleAlarms,
    ClassSize  := SIZEOF(TC_EVENTS.ExampleAlarms),
    pInitEvent := ADR(TC_EVENTS.ExampleAlarms.InitReferenceEvent),
    Prefix     := _Name);
SUPER^.CreateEvents();
END_METHOD

// ---------- CyclicLogic ----------
METHOD PUBLIC CyclicLogic
IF NOT _InitComplete THEN
    _InitComplete := Initialize();
    RETURN;
END_IF

// własna logika cykliczna; interfejs używamy tylko po sprawdzeniu <> 0
IF _ipConfig <> 0 THEN
    // np. _ipConfig.GlobalOffsetX ...
END_IF

SUPER^.CyclicLogic();

// severity ZAWSZE po SUPER^
_CurrentAlarmSeverity := F_GetMaxSeverityRaised(Alarms := ExampleAlarms, CurrentSeverity := _CurrentAlarmSeverity);
_Error := _CurrentAlarmSeverity >= TcEventSeverity.Error;
END_METHOD

// ---------- Initialize ----------
METHOD PROTECTED Initialize : BOOL
// własna inicjalizacja (jednorazowa lub pierwszy skan)
_busy := FALSE;
Initialize := SUPER^.Initialize();   // baza woła CreateEvents()
END_METHOD

// ---------- Monitoring — tu podnosimy alarmy ----------
METHOD PROTECTED Monitoring
_Busy := /* warunek pracy */;

IF /* warunek błędu */ AND NOT ExampleAlarms[E_ExampleAlarms.Timeout].bRaised THEN
    RaiseAlarmWithStrings(ExampleAlarms[E_ExampleAlarms.Timeout], '', '');
END_IF

SUPER^.Monitoring();
END_METHOD

// ---------- Reset/Clearing — tu kasujemy alarmy ----------
METHOD PROTECTED Clearing
F_ClearAllEventsInClass(Alarms := ExampleAlarms);
SUPER^.Clearing();
END_METHOD

// ---------- metody interfejsu ----------
METHOD DoWork : BOOL
DoWork := FALSE;
IF _ipConfig <> 0 THEN
    _Busy := TRUE;
    DoWork := TRUE;
END_IF
END_METHOD

PROPERTY Done : BOOL
VAR
END_VAR
Done := _Done;
END_FUNCTION_BLOCK
```

### 6.2 Szkielet Equipment Module (Submodule) z DI przez interfejsy

```st
FUNCTION_BLOCK FB_ExampleModule EXTENDS FB_PackML_BaseModule IMPLEMENTS I_ExampleModule
VAR
    // submoduły (jeśli są) — rejestrowane przez interfejs I_PackML_BaseModule
    ipSubModules_Init : ARRAY[1..Parameters_PackML_Base.MAX_NO_OF_SUBMODULES] OF I_PackML_BaseModule := [];

    // komponenty — deklaracja instancji, rejestracja przez RegisterComponent
    CylinderMain : FB_Cylinder := (Name := 'CylinderMain');
    ipComponents_Init : ARRAY[1..Parameters_PackML_Base.MAX_NO_OF_COMPONENTS] OF I_ComponentBase := [];

    // DI: zależności tylko przez interfejsy
    _ipRecipeBuilder : I_RecipeBuilder;

    ModuleAlarms : ARRAY[1..MODULE_ALARM_COUNT] OF FB_TcAlarm;
END_VAR

VAR CONSTANT
    MODULE_ALARM_COUNT : INT := 4;
END_VAR

// ---------- DI przez property ----------
PROPERTY RecipeBuilder : I_RecipeBuilder
VAR
END_VAR
RecipeBuilder := _ipRecipeBuilder;
---
VAR
END_VAR
_ipRecipeBuilder := RecipeBuilder;

// ---------- CreateEvents ----------
METHOD PROTECTED CreateEvents
F_CreateAllEventsInClass(
    Alarms     := ModuleAlarms,
    ClassSize  := SIZEOF(TC_EVENTS.ExampleModule),
    pInitEvent := ADR(TC_EVENTS.ExampleModule.InitReferenceEvent),
    Prefix     := Name);
SUPER^.CreateEvents();
END_METHOD

// ---------- CyclicLogic ----------
METHOD PUBLIC CyclicLogic
IF NOT _InitComplete THEN
    _InitComplete := Initialize();
    RETURN;
END_IF

SUPER^.CyclicLogic();   // baza wywołuje CyclicLogic zarejestrowanych komponentów/submodułów

// własna logika; komponenty wywołujemy bezpośrednio (są naszymi dziećmi)...
CylinderMain.CyclicLogic();   // (jeśli nie zarejestrowany) — zazwyczaj baza to robi przez RegisterComponent

// ...a zależności zewnętrzne tylko przez interfejs i tylko po <> 0:
IF _ipRecipeBuilder <> 0 THEN
    IF _ipRecipeBuilder.Done THEN
        // ...
    END_IF
END_IF

_CurrentAlarmSeverity := F_GetMaxSeverityRaised(Alarms := ModuleAlarms, CurrentSeverity := _CurrentAlarmSeverity);
_Error := _CurrentAlarmSeverity >= TcEventSeverity.Error;
END_METHOD

// ---------- Initialize ----------
METHOD PROTECTED Initialize : BOOL
Initialize := FALSE;
CASE DescendantSequenceState OF
    0:
        RegisterComponent(CylinderMain);
        _LogModeChanges  := FALSE;
        _LogStateChanges := FALSE;
        DescendantSequenceState := DescendantSequenceState + 10;
    10:
        IF SUPER^.Initialize() THEN
            DescendantSequenceState := DescendantSequenceState + 10;
        END_IF
    20:
        Initialize := TRUE;
END_CASE
END_METHOD

// ---------- stan PackML: Execute ----------
METHOD PROTECTED Execute
CASE _CurrentMode OF
    E_PMLUnitMode.ePMLUnitMode_Production:
        CASE SequenceState OF
            0:
                NoStateTasksToComplete := FALSE;
                IF _ipRecipeBuilder <> 0 THEN
                    _ipRecipeBuilder.Build();
                    SequenceState := 10;
                ELSE
                    ChangeState(E_PMLCommand.ePMLCommand_Abort);  // brak zależności = błąd
                END_IF
            10:
                IF _ipRecipeBuilder <> 0 AND _ipRecipeBuilder.Done THEN
                    StateTasksComplete := TRUE;
                    StateComplete();
                ELSIF _ipRecipeBuilder <> 0 AND _ipRecipeBuilder.Error THEN
                    ChangeState(E_PMLCommand.ePMLCommand_Abort);
                END_IF
        END_CASE
    E_PMLUnitMode.ePMLUnitMode_Maintenance, E_PMLUnitMode.ePMLUnitMode_Manual:
        StateTasksComplete := TRUE;
END_CASE
SUPER^.Execute();
END_METHOD

// ---------- stan PackML: Aborting ----------
METHOD PROTECTED Aborting
CASE _CurrentMode OF
    E_PMLUnitMode.ePMLUnitMode_Production:
        CASE SequenceState OF
            0:
                NoStateTasksToComplete := FALSE;
                CylinderMain.Retract();
                SequenceState := 10;
            10:
                IF CylinderMain.Retracted THEN
                    StateTasksComplete := TRUE;
                    StateComplete();
                END_IF
        END_CASE
    E_PMLUnitMode.ePMLUnitMode_Maintenance, E_PMLUnitMode.ePMLUnitMode_Manual:
        StateTasksComplete := TRUE;
END_CASE
SUPER^.Aborting();
END_METHOD

// ---------- Clearing: kasowanie alarmów ----------
METHOD PROTECTED Clearing
F_ClearAllEventsInClass(Alarms := ModuleAlarms);
SUPER^.Clearing();
END_METHOD
END_FUNCTION_BLOCK
```

Rejestracja submodułu w Machine Module (rodzicu): instancja w VAR + `RegisterSubmodule(GantryXYZ);` w kroku 0 `Initialize()` FB_Machine.

### 6.3 Test jednostkowy TcUnit + mock interfejsu

Mock implementuje TEN SAM interfejs co prawdziwy komponent (inaczej nie da się go podstawić pod property typu interfejsu). Mock liczy wywołania w `VAR_OUTPUT` i ma "pokrętła" w `VAR_INPUT`:

```st
// ===== Mock interfejsu I_Cylinder (TESTS/Mocks) =====
FUNCTION_BLOCK FB_MockCylinder IMPLEMENTS I_Cylinder
VAR
    _Extended  : BOOL;
    _Retracted : BOOL := TRUE;
    _Error     : BOOL;
END_VAR
VAR_INPUT
    FailOnExtendCount : INT := 0;   // pokrętło: na którym wywołaniu Extend ma sfailować
END_VAR
VAR_OUTPUT
    ExtendCallCount  : INT;
    RetractCallCount : INT;
END_VAR

PROPERTY Error : BOOL
VAR
END_VAR
Error := _Error;
---
METHOD Extend
ExtendCallCount := ExtendCallCount + 1;
IF FailOnExtendCount > 0 AND ExtendCallCount = FailOnExtendCount THEN
    _Error := TRUE; _Extended := FALSE;
ELSE
    _Extended := TRUE; _Retracted := FALSE;
END_IF
---
PROPERTY Extended : BOOL
VAR
END_VAR
Extended := _Extended;
---
METHOD Retract
_Extended := FALSE; _Retracted := TRUE;
RetractCallCount := RetractCallCount + 1;
---
PROPERTY Retracted : BOOL
VAR
END_VAR
Retracted := _Retracted;
END_FUNCTION_BLOCK
```

```st
// ===== Suite testowa =====
FUNCTION_BLOCK FB_ExampleModule_Test EXTENDS TcUnit.FB_TestSuite
VAR
    ModuleUnderTest : FB_ExampleModule;
    MockCylinder    : FB_MockCylinder;
    MockBuilder     : FB_MockRecipeBuilder;   // mock I_RecipeBuilder
END_VAR

// ciało FB wywołuje wszystkie metody testowe (rejestracja przez TEST(...))
Test_Execute_Completes_WhenBuilderDone();
Test_Execute_Aborts_WhenBuilderMissing();

METHOD Test_Execute_Completes_WhenBuilderDone
VAR_INST
    Step : INT := 0;   // krokowa maszyna stanów testu (test trwa wiele cykli)
END_VAR

TEST('Test_Execute_Completes_WhenBuilderDone');

// 1. ARRANGE — DI mocków przez interfejsy (property)
ModuleUnderTest.RecipeBuilder := MockBuilder;
MockBuilder.MockDone := TRUE;

// 2. ACT — symulacja cykli PLC
ModuleUnderTest.CyclicLogic();

CASE Step OF
    0:
        ModuleUnderTest.CyclicLogic();
        Step := 10;
    10:
        ModuleUnderTest.CyclicLogic();
        // 3. ASSERT
        AssertTrue(Condition := ModuleUnderTest.CurrentState = E_PMLState.ePMLState_Complete,
                   Message := 'Moduł nie doszedł do Complete mimo Done z buildera!');
        AssertEquals_INT(Expected := 1, Actual := MockBuilder.BuildCallCount,
                         Message := 'Build() powinien być wywołany dokładnie raz!');
        TEST_FINISHED();   // OBOWIĄZKOWE — bez tego runner czeka do timeoutu!
END_CASE
END_METHOD

METHOD Test_Execute_Aborts_WhenBuilderMissing
TEST('Test_Execute_Aborts_WhenBuilderMissing');
// brak DI: RecipeBuilder zostaje 0 (interfejs niepodpięty)
ModuleUnderTest.RecipeBuilder := 0;
ModuleUnderTest.CyclicLogic();
AssertTrue(Condition := ModuleUnderTest.CurrentState = E_PMLState.ePMLState_Aborting
                        OR ModuleUnderTest.CurrentState = E_PMLState.ePMLState_Aborted,
           Message := 'Brak wstrzykniętego buildera powinien wywołać Abort!');
TEST_FINISHED();
END_METHOD
END_FUNCTION_BLOCK
```

Program uruchamiający testy (`TESTS.TcPOU`):

```st
PROGRAM TESTS
VAR
    ExampleModule_Test : FB_ExampleModule_Test;
    Cylinder_Test      : FB_Cylinder_Test;
END_VAR

ExampleModule_Test();   // wywołanie instancji rejestruje jej metody testowe
Cylinder_Test();
TcUnit.RUN();           // uruchomienie wszystkich zarejestrowanych testów
END_PROGRAM
```

Uruchomienie (pełny build + aktywacja + TcUnit):
```powershell
& "C:\Program Files (x86)\TcUnit-Runner\LaunchTcUnit.bat" -t PlcTask -a 127.0.0.1.1.1 -u 5
```

Zasady testów TcUnit w SPT:
- Suite: `EXTENDS TcUnit.FB_TestSuite`; każdy blok `TEST('...')` MUSI zakończyć się `TEST_FINISHED();`.
- Testy wielotaktowe: `VAR_INST Step : INT := 0;` + `CASE Step OF ...` (jak w `FB_Cylinder_Test`); DUT wywołujemy przez `CyclicLogic()` co "cykl" testu, czasem w pętli `FOR i := 1 TO 10 DO DUT.CyclicLogic(); END_FOR`.
- Wzorzec Arrange / Act / Assert z komentarzami (patrz testy Seedra).
- Mocki wstrzykujemy przez te same property interfejsów co w produkcji — dlatego DI jest kluczowe.
- Asserty: `AssertTrue / AssertFalse(Condition := ..., Message := '...')`, `AssertEquals_UDINT(Expected := ..., Actual := ..., Message := ...)` itp.
- Gdy mock musi zachować się jak komponent SPT (baza woła CreateEvents itp.) — mock dziedziczy `FB_ComponentBase` i implementuje interfejs (patrz `FB_MockNciChannel`); prosty mock implementuje tylko `I_...` (patrz `FB_MockCylinder`, `FB_MockGeometryWriter`).

## 7. „Writer” w Seedra (I_GeometryWriter)

Wzorzec writer-a: interfejs `I_GeometryWriter` (`AddStartPoint/AddLine/AddArc/Clear/EnableTangentialFollowing/EndTable : BOOL`) implementowany przez prawdziwy executor `FB_Exec_Tangential_FeedTable` (zapis geometrii do NCI feed table) i mockowany przez `FB_MockGeometryWriter` (same liczniki + ostatnie parametry w VAR_OUTPUT). Builder (`FB_RecipeBase IMPLEMENTS I_RecipeBuilder`) nie zna konkretnego writer-a — dostaje go przez `PROPERTY GeometryWriter : I_GeometryWriter`, a Gantry wstrzykuje: `_RecipeBuilder.GeometryWriter := ExecTangentialFeed;` — zawsze z kontrolą `IF _GeometryWriter <> 0 THEN` przed wywołaniem.

## 8. Najczęstsze błędy przy implementacji SPT — CHECKLISTA

1. **Brak `SUPER^.CyclicLogic()`** w nadpisanej metodzie — przerywa cały łańcuch wywołań cyklicznych (submoduły/komponenty przestają być aktualizowane, maszyna stanów nie działa).
2. **Brak na początku CyclicLogic**: `IF NOT _InitComplete THEN _InitComplete := Initialize(); RETURN; END_IF` — Initialize nigdy się nie wykona.
3. **Brak `Initialize := FALSE;`** na początku metody `Initialize()` lub **brak `SUPER^.Initialize()` jako ostatni krok** CASE — `_InitComplete` nigdy nie będzie TRUE, moduł "wisi" w inicjalizacji.
4. **Rejestracja komponentów/submodułów po `SUPER^.Initialize()`** lub w ogóle — musi być w pierwszych krokach (krok 0), przed wywołaniem bazy.
5. **Zależność po typie konkretnym zamiast interfejsu** (np. `RecipeBuilder : FB_RecipeBase` zamiast `I_RecipeBuilder`) — uniemożliwia DI i mockowanie w testach.
6. **Użycie interfejsu bez sprawdzenia `IF ipX <> 0 THEN`** — crash w runtime, gdy zależność nie została wstrzyknięta (np. `RecipeBuilder := 0`).
7. **Użycie `POINTER TO` / `ADR()` / `^` / `REF=` w logice** modułu/komponentu/testu — zakaz architektoniczny (wyjątki tylko wymuszone przez biblioteki, patrz §3).
8. **`F_GetMaxSeverityRaised` PRZED `SUPER^.CyclicLogic()`** — baza resetuje `_CurrentAlarmSeverity` do Verbose, więc severity „się gubi”; alarmy mogą być podnoszone/kasowane w nieskończoność.
9. **Podnoszenie alarmu bezifié guarda `AND NOT Alarm.bRaised`** — event logowany co każdy cykl PLC; kasowanie bez warunku też generuje spam (`AlarmCleared` co cykl).
10. **Brak `SUPER^.Monitoring()` / `SUPER^.CreateEvents()` / `SUPER^.Clearing()`** w odpowiednich metodach komponentu.
11. **W stanach „acting” brak `StateTasksComplete := TRUE; StateComplete();`** (lub samego `SequenceState := ...`) — stan się nie kończy / maszyna skacze w kółko.
12. **Brak gałęzi `E_PMLUnitMode.ePMLUnitMode_Maintenance, ePMLUnitMode_Manual:`** w CASE `_CurrentMode` — stan zawisa w trybach nieprodukcyjnych.
13. **Wywołanie `SUPER^.Stan()` w złym miejscu** — konwencja: własny kod najpierw, `SUPER^` na końcu metody stanu (dla severity patrz punkt 8).
14. **W teście TcUnit brak `TEST_FINISHED();`** — TcUnit-Runner wisi do timeoutu; brak wywołania `DUT.CyclicLogic()` w pętli testu — logika krokowa nie idzie do przodu.
15. **Mock nie implementuje tego samego interfejsu co DUT** — błąd kompilacji przy podstawieniu pod property; mock dziedziczący `FB_ComponentBase` bez `IMPLEMENTS I_...` też się nie nada.
16. **Zapomniana rejestracja suite-a w `PROGRAM TESTS`** lub zakomentowane `TcUnit.RUN();` — testy się nie wykonują.
17. **Logowanie „dla maszyny/operatora” przez ADSRLOG** — ADSRLOG tylko do debugowania; produkcyjne alarmy/komunikaty wyłącznie przez Tc3_EventLogger (`FB_TcAlarm` + klasy TMC + listener).
18. **Ręczne `StateComplete()` zamiast `SUPER^.Metoda()`** gdy nie ma ku temu powodu — baza sama wywołuje StateComplete; ręczne wywołanie może podwójnie zakończyć stan.

## 9. Pipeline zmian w projekcie TwinCAT (skrót z AGENTS.md)

1. Przed generowaniem kodu: `get_context_pack(stage="pre_generation", ...)` + `get_effective_oop_policy(...)` z `twincat-validator`; `intent_profile="oop"` dla modułów/komponentów SPT.
2. Nowe pliki `.TcPOU/.TcIO/.TcDUT/.TcGVL` — tylko przez `generate_skeleton` (zachowanie GUID/CDATA); edycje tylko wewnątrz `<![CDATA[ ... ]]>`.
3. Każdy nowy plik zarejestruj w `.plcproj` (`<Compile Include="..."><SubType>Code</SubType></Compile>`).
4. Walidacja: `process_twincat_single` / `process_twincat_batch`, potem drugi przebieg (determinism gate: `content_changed == false`, `blocking_count == 0`).
5. Testy: `LaunchTcUnit.bat -t PlcTask -a 127.0.0.1.1.1 -u 5` → exit code 0.
6. Git: branch `ai/<nazwa>`, bez artefaktów (`_CompileInfo`, `_Boot`, `*.bak`, `*.tpzip`), commit z podpisem Mistral Vibe, push + PR przez `gh pr create`.
