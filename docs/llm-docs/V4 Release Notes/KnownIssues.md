---
title: "Known Issues"
category: "V4 Release Notes"
source_html: "V4 Release Notes/KnownIssues.html"
---

# Known Issues

## SPT Base Types

### Visu - V_MachineModule

The V_MachineModule has not been updated to include a button for the new Complete command.

## SPT Utilities

### Trace Listener

Due to the change of Tc3_PackML_V2.ST_Alarm to Tc3_PackML_V3.ST_PMLEvent and the structures that previously used an array of ST_Alarm that are now using a single ST_PMLEvent, the Trace Listener has been removed from the SPT Utilities library. There is currently no replacement for this functionality.
