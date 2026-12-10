---
title: "Data Types"
category: "SPT_Utilities"
source_html: "SPT_Utilities/duts.html"
symbols: ["ST_ScalingParameters", "ST_TraceMessage", "ST_Tree_IndexBased_Node"]
---

# DUTs

## ST_ScalingParameters

```iecst
TYPE ST_ScalingParameters :
    STRUCT
        Input_Minimum  : LREAL := 0;
        Input_Maximum  : LREAL := 100;
        Output_Minimum : LREAL := 0;
        Output_Maximum : LREAL := 4096;
    END_STRUCT
END_TYPE
```

## ST_TraceMessage

```iecst
TYPE ST_TraceMessage :
    STRUCT
        Timestamp : T_MaxString;
        Source    : T_MaxString;
        Context   : T_MaxString;
        ScanCount : UDINT;
        Flags     : UDINT;
        Message   : T_MaxString;
        Json      : T_MaxString;
    END_STRUCT
END_TYPE
```

## ST_Tree_IndexBased_Node

```iecst
TYPE ST_Tree_IndexBased_Node :
    STRUCT
        Name       : STRING;
        ChildCount : DINT;
        Parent     : DINT;
        Children   : ARRAY[0..15] OF DINT;
        Depth      : DINT;
    END_STRUCT
END_TYPE
```
