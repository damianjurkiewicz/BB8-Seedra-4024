---
title: "Data Types"
category: "SPT_NCI"
source_html: "SPT_NCI/duts.html"
symbols: ["ST_NciChannel", "ST_NciBase_HMI", "ST_NciBase_Config", "ST_NciBase_Command", "ST_NciBase_Status"]
---

# DUTs

### ST_NciChannel

```iecst
TYPE ST_NciChannel :
    STRUCT
        NcToPLC AT %I* : NCTOPLC_NCICHANNEL_REF;
        PlcToNc AT %Q* : PLCTONC_NCICHANNEL_REF;
    END_STRUCT
END_TYPE
```

### ST_NciBase_HMI

```iecst
TYPE ST_NciBase_HMI :
    STRUCT
        Config  : ST_NciBase_Config;
        Command : ST_NciBase_Command;
        Status  : ST_NciBase_Status;
    END_STRUCT
END_TYPE
```

### ST_NciBase_Config

```iecst
TYPE ST_NciBase_Config :
    STRUCT
    END_STRUCT
END_TYPE
```

### ST_NciBase_Command

```iecst
TYPE ST_NciBase_Command :
    STRUCT
        BuildGroup         : BOOL;
        DissolveGroup      : BOOL;
        LoadNciProgram     : BOOL;
        ItpStart           : BOOL;
        ItpStop            : BOOL;
        ItpEstopStopOnPath : BOOL;
        Resume             : BOOL;
        SetOverride        : BOOL;
        Override           : UDINT; //Override in 0..1000000 (0..100%)
    END_STRUCT
END_TYPE
```

### ST_NciBase_Status

```iecst
TYPE ST_NciBase_Status :
    STRUCT
        NcToPlc : NCTOPLC_NCICHANNEL_REF;
    END_STRUCT
END_TYPE
```
