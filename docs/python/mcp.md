# MCP server

The optional MCP server exposes project introspection, saved-run diagnostics,
and execution tools over stdio. Install the `mcp` extra to use it. The
[`uptimely-mcp` command](../guides/ai-setup.md) starts the server for a project.

Use `create_server` to bind a server to an existing `ServerState`. The
available tool arguments and behavior are documented in the
[MCP tool reference](../ai/tools.md#tool-reference).

::: uptimely.mcp.server
    options:
      heading_level: 2
      show_root_heading: true
      members: [create_server, main]

::: uptimely.mcp.state
    options:
      heading_level: 2
      show_root_heading: true
      members: [ServerState]
