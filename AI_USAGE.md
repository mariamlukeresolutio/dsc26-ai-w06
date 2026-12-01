# AI usage

<!-- Replace every comment below with your own words. Short is fine. Your Track Mentor reads it. -->

## Tools I used, and for what
I used Copilot SDK in VS Code and local project tools to inspect the starter, implement
the retrieval/tools/MCP/triage code, and run the test suite.

## Whether my assistant produced MCP v1 code, and how I noticed
No MCP v1 code was used. I checked the installed mcp 2.2.0 API and used
`from mcp.server import MCPServer` with `@server.tool()`, not
`from mcp.server.fastmcp import FastMCP`.

## One hostile model move I thought of that the spec does not mention
A model could use duplicate or unknown tool-call IDs, or malformed response objects. The loop
always echoes the supplied ID into exactly one tool message and validates tool names and
arguments before execution. Responses with no recognized tool-call/final type are treated as
invalid answers and count toward the invalid-output repair limit.
