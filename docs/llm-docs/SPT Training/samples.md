---
title: "Samples"
category: "SPT Training"
source_html: "SPT Training/samples.html"
---

# Samples

https://github.com/im-luka/markdown-cheatsheet

https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/quickstart-for-writing-on-github

https://github.com/markdown-templates/markdown-emojis

https://squidfunk.github.io/mkdocs-material/reference/content-tabs/#anchor-links--or-even-me

> **NOTE**
>
> Fixed

> **NOTE**
>
> Collapsible

> **NOTE: Interfaces**
>
> Test text

> **INFO: Check this out**
>
> Test text

> **WARNING: Watch out!!**
>
> Don't do it!

> **EXAMPLE**
>
> `Cool Code Here`

> **NOTE: Dig into the source**
>
> Put text and markup here

> **TIP: Cool Tip**
>
> The + sign expands the block by default

> **SUCCESS**
>
> Green Check Mark

> **FAILURE**
>
> Test

> **QUESTION**
>
> Test

> **DANGER**
>
> Test

> **ABSTRACT**
>
> Test

> **BUG**
>
> Text

> **QUOTE**
>
> Text

> **TASK**
>
> - Green Checked Circle
> - Gray Checked Circle

**[Tab 1]**

Tab 1 Text

**[Tab 2]**

> **BUG**
>
> Text

```mermaid
classDiagram
    I_BaseFB <|-- I_CyclicFB
    FB_BaseFB ..|> I_BaseFB    
    FB_CyclicFB --|> FB_BaseFB
    FB_CyclicFB ..|> I_CyclicFB

    class I_BaseFB{
        <<Interface>>
        +BOOL Busy
        +BOOL Error
        +UDINT ErrorID
    }

    class I_CyclicFB{
        <<Interface>>
        +BOOL InitComplete
        +CyclicLogic()
    }

    class FB_BaseFB{
        <<Abstract>>
        Trace()
        TraceWithJson()
        Marker()
    }

    class FB_CyclicFB{
        <<Abstract>>
    }
```

```iecst
    If SendMsg then
        SendMsg := FALSE;
        fbInfoMsg.Send(0);
    END_IF
```

```iecst
    If SendMsg then
        SendMsg := FALSE;
        fbInfoMsg.Send(0);
    END_IF
```

```iecst
    If SendMsg then
        SendMsg := FALSE;
        fbInfoMsg.Send(0);
    END_IF
```

Combining attributes Title1`Code in block`

Code Differences - the red background is difficult to see in dark mode 1 2`-old code +new code`

> Note
>
> > Note

Images can be dragged in from the explorer

![Trace](../../../Getting_Started/assets/Trace.png)
*Logged Trace Message*

![Trace](../../../Getting_Started/assets/Trace.png)

Logged Trace Message

***Bold Text*** *Italic Text*

| ![Drawing](../../../Getting_Started/assets/TMC_VFFSDemo.png) Machine Module Events ![Drawing](../../../Getting_Started/assets/TMC_PullWheels.png)Submodule Events ![Drawing](../../../Getting_Started/assets/TMC_ComponentBasicAxis.png)Component Events |
| --- |

External Links: [VFFS Demo PLC](https://github.com/Beckhoff-USA-Community/PackML_PLC_Example)

Local Link in another folder: [E_AlarmResponse](../../../SPT_Base_Types/duts.html#e_alarmresponse)

Local link in same folder: [E_AlarmResponse](../../SPT Training/duts.md#e_alarmresponse)

Referenced Link - for use when the page is printed [github.com](https://github.com/Beckhoff-USA-Community/SPT-Libraries)[[1]](#1)

Open link in new tab [Beckhoff InfoSys - PackML Documentation](https://infosys.beckhoff.com/content/1033/tcplclib_tc3_packml_v2/index.html?id=275001912676038534)

Footnote: This has a footnote[^[1](#fn:1)].

| **Method** | **Property** | **Input** | **Output** | **InOut (cyclic)** |
| --- | --- | --- | --- | --- |
| Reset | Position (mm) | Enable | Error | Axis Reference |
| Move(Pos,Vel) | Position (inch) |  | Error ID |  |
| Stop |  |  | Busy |  |
|  |  |  | Ready |  |

The same for outputs, `Axis1.Error` or `Axis1.GetError()`.

## References

[1] https://github.com/Beckhoff-USA-Community/SPT-Libraries

---
**Footnotes:**
[^1]: This is the footnote.
