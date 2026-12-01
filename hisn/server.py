"""MCP server exposing Hisn's three tools. You write this file (mcp 2.2.0, the v2 SDK)."""
from __future__ import annotations

from mcp.server import MCPServer
from hisn.tools import lookup_asset as _lookup_asset
from hisn.tools import related_alerts as _related_alerts
from hisn.retrieval import search_runbooks as _search_runbooks

server = MCPServer("hisn-triage")

@server.tool()
def lookup_asset(host: str) -> dict:
    """Look up the owner, criticality, environment, and known status of a host."""
    return _lookup_asset(host)


@server.tool()
def search_runbooks(query: str, k: int = 3) -> list[dict]:
    """Search SOC runbooks and return the best matching runbook entries."""
    return _search_runbooks(query, k)


@server.tool()
def related_alerts(rule_id: str, agent: str, around: str, window_minutes: int = 60) -> dict:
    """Count alerts for the same rule and agent within an inclusive time window."""
    return _related_alerts(rule_id, agent, around, window_minutes)


if __name__ == "__main__":
    server.run()  # stdio transport by default
