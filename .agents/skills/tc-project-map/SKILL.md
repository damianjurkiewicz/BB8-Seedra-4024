---
name: tc-project-map
description: Load this skill when working in a TwinCAT 3.1.4024 PLC repo that ships tools/tc_map.py and the tc-project MCP server (registered in mcp_config.json). It defines the mandatory "point zero" workflow: before answering any question about project structure, architecture, types, HMI bindings, or code location, query the tc-project MCP tools instead of reading raw .Tc*/.TcVIS/.tsproj/PLC.tmc XML. Covers the tool inventory (project_overview, type_detail, relations, search_code, visu_overview, visu_detail, system_overview), the CLI equivalents, and the rules: library types are black boxes, PLC.tmc is runtime-only (tc_tmc.py), never parse XML ad hoc.
---

# TwinCAT project map — LLM-friendly project digest (point zero)

For TwinCAT 3.1.4024 repos containing `tools/tc_map.py` (+ `tc_common.py`,
`.tcdevloop.json` at the repo root) and the `tc-project` MCP server in
`mcp_config.json`. The same index is available as a CLI.

## Rule 0 — point zero before every structural question

**Never read raw `.Tc*` / `.TcVIS` / `.tsproj` / `PLC.tmc` / `.TcCD` files
wholesale into context.** They are XML-wrapped and multi-MB; that noise burns
tokens and confuses reasoning. Always go through the digest layer first:

1. `project_overview` (MCP) — the whole project in one plain-text digest:
   type graph one-liners, external library refs, HMI screens with bound PLC
   symbols, tasks/NC/IO summary. Start here for any "how is this project
   structured / where does X live / what implements Y" question.
2. Then drill down: `type_detail(name)`, `relations(name)`,
   `search_code(pattern)`, `visu_overview()` / `visu_detail(name)`,
   `system_overview()`.

CLI equivalents (run from the repo root):
`python tools/tc_map.py overview|type <N>|relations <N>|search <pat>|visu [N]|system [--json]`

## What the map contains (and what it deliberately excludes)

- **Included**: project-local `.TcPOU/.TcIO/.TcDUT/.TcGVL` under `plcDir`
  (ST parsed out of CDATA): kind, EXTENDS / IMPLEMENTS, VAR members with
  type classification, method + property signatures, graph edges
  (`extends` / `implements` / `has-member`); `.TcVIS` screens with
  `VAR_IN_OUT`, contained frames and bound PLC symbols (HMI->PLC edges);
  `.tsproj` summary (tasks, NC axes/channels, IO terminals, links);
  `.plcproj` file count.
- **Black boxes**: anything under `_Libraries` and unknown uppercase types
  (`MC_Home`, `TON`, SPT base classes, ...) appear only as external leaf
  names under `externals` — never expanded. Do not read library sources to
  "fill in" the map; use the `spt-docs` / `beckhoff-infosys` MCP servers for
  library API questions.
- **Excluded on purpose**: `PLC.tmc` (compiled runtime symbol DB — use
  `tools/tc_tmc.py` / ADS tools only for live-runtime questions, never for
  architecture), `Class Diagram.TcCD` (manually maintained VS artifact,
  can be stale — the source-parsed graph is the source of truth),
  `SAFETY/` project, `_CompileInfo/`, `_Boot/`, images.

## Typical flows

- "Where is X defined / who uses X?" -> `search_code("X")` then
  `relations("X")` / `type_detail("X")`.
- "What does screen V_Main bind to?" -> `visu_detail("V_Main")`.
- "Which FB extends FB_ComponentBase / implements I_Cylinder?" ->
  `relations("FB_ComponentBase")` / `relations("I_Cylinder")` (incoming
  edges) or `search_code("EXTENDS FB_ComponentBase")`.
- "What tasks/NC/IO exist?" -> `system_overview()`.
- Reading an actual method body: only after `type_detail` points at the
  file — then extract just that POU's CDATA (the map's `search_code` gives
  `file : block:line`); do not cat whole multi-hundred-KB files.

## Freshness

The MCP server rebuilds the index on every call (~0.1 s for ~100 files), so
results always match the working tree — no cached digest to go stale. The
CLI builds the same index per invocation.
