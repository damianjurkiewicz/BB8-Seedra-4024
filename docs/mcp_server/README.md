# SPT Documentation — LLM Corpus & MCP Server

This directory turns the static MkDocs HTML documentation into:
1. **Clean LLM-friendly Markdown** in `../llm-docs/` (128 pages, YAML frontmatter, GFM tables, `iecst` & `mermaid` code fences, normalized internal `.md` links).
2. **Standard entry points**:
   - `../llms.txt` (`llmstxt.org` index)
   - `../llm-docs/INDEX.md` (categorized table of contents)
   - `../llm-docs/API_INDEX.md` (symbol map for `FB_*`, `I_*`, `ST_*`, `E_*`, `F_*`, `Parameters_*`)
   - `../llm-docs/catalog.json` (structured index)
3. **Local MCP Server** (`server.py`) using Python 3.12 + `mcp` (`FastMCP`, stdio transport).

## Exposed MCP Tools

- `get_overview()` — Returns `llms.txt` framework summary and directory map.
- `list_categories()` — Lists all libraries/categories with page counts.
- `list_pages(category="")` — Lists pages and their indexed API symbols.
- `search_docs(query, category="", limit=10)` — BM25 + symbol/heading-weighted search across all documentation sections.
- `lookup_symbol(name, kind="")` — Instant API lookup (e.g., `FB_ComponentBase`, `I_PackML_BaseModule`, `FB_Component_XPU`).
- `get_doc(path, section="", start_line=1, max_lines=200)` — Section-sliced, line-paginated page reader.

## Exposed MCP Resources

- `spt-docs://llms.txt`
- `spt-docs://index`
- `spt-docs://api-index`
- `spt-docs://page/{path}`

## Adding to Antigravity (`mcp_config.json`)

Copy the contents of `mcp_config.example.json` into `~/.gemini/config/mcp_config.json`:

```json
{
  "mcpServers": {
    "spt-docs": {
      "command": "C:/Users/Ewelina/AppData/Local/Programs/Python/Python312/python.exe",
      "args": [
        "C:/local-SPT-Libraries/docs/mcp_server/server.py"
      ]
    }
  }
}
```

## Rebuilding Markdown After HTML Updates

```powershell
python mcp_server/build_docs.py
```
