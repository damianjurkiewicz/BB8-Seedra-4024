#!/usr/bin/env python3
"""MCP server `tc-project`: LLM-friendly digest of the TwinCAT PLC project.

Exposes the static project map built by tools/tc_map.py over MCP (stdio
transport, FastMCP). The index is rebuilt on every call (parsing ~100 small
XML files takes milliseconds), so results are always fresh - no cached
digest to go stale. Raw .Tc*/.TcVIS/.tsproj/.tmc XML is never returned;
only distilled plain text (type graph, HMI bindings, system summary, ST
code-search hits). Library types stay opaque external references.

Register in mcp_config.json:
  "tc-project": { "command": "python", "args": ["tools/tc_project_mcp.py"] }
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp.server.fastmcp import FastMCP

from tc_map import ProjectIndex

mcp = FastMCP(
    "tc-project",
    instructions=(
        "Static map of the TwinCAT 3.1.4024 PLC project (sources, HMI, system "
        "config) as plain text - no XML noise. Start with `project_overview` "
        "as point zero, then drill down with `type_detail`, `relations`, "
        "`search_code`, `visu_overview`/`visu_detail`, `system_overview`. "
        "Library FBs (Tc2_*, SPT) are black boxes listed under 'externals'."
    ),
)


def _index():
    return ProjectIndex()


@mcp.tool()
def project_overview() -> str:
    """Whole-project digest: type graph one-liners, external library refs,
    HMI screens with bound PLC symbols, tasks/NC/IO summary. Point zero."""
    return _index().render_overview()


@mcp.tool()
def type_detail(name: str) -> str:
    """Full detail of one POU/interface/DUT/GVL: header, EXTENDS/IMPLEMENTS,
    VAR members with type classification, method + property signatures,
    and its graph relations. No method bodies."""
    return _index().render_type(name)


@mcp.tool()
def relations(name: str) -> str:
    """Outgoing and incoming edges of one type: extends / implements /
    has-member (typed VAR members pointing at project types)."""
    return _index().render_relations(name)


@mcp.tool()
def search_code(pattern: str, max_hits: int = 100) -> str:
    """Regex-search ST code inside CDATA of all project .Tc* files.
    Returns file : block:line : text. Use to find usages/call sites."""
    return _index().render_search(pattern, max_hits)


@mcp.tool()
def visu_overview() -> str:
    """All HMI screens (.TcVIS) with VAR_IN_OUT, contained visualizations
    and bound PLC symbols - the HMI -> PLC binding edges."""
    return _index().render_visu(None)


@mcp.tool()
def visu_detail(name: str) -> str:
    """One HMI screen in detail: VAR_IN_OUT vars, contained frames, and the
    full list of PLC symbols its elements bind to."""
    return _index().render_visu(name)


@mcp.tool()
def system_overview() -> str:
    """System configuration from the .tsproj: PLC tasks (priority, cycle,
    disabled), NC axes/channels, EtherCAT IO terminals, link counts, and the
    number of files registered in the .plcproj."""
    return _index().render_system()


if __name__ == "__main__":
    mcp.run(transport="stdio")
