"""Hisn's three tools: asset lookup, runbook search, related-alert count. You write this file."""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from hisn.retrieval import search_runbooks  # re-exported: tests import it from here too

__all__ = ["lookup_asset", "related_alerts", "search_runbooks", "TOOLS", "TOOL_SCHEMAS"]


def lookup_asset(host: str) -> dict:
    """Owner, criticality and environment of a host.

    Match ignoring case and surrounding spaces. Known host: the asset's fields (from
    hisn/data/assets.json) plus `"known": True`. Unknown host: `{"host": host, "known": False}`.
    """
    normalized = host.strip().lower()
    assets_path = Path(__file__).resolve().parent / "data" / "assets.json"
    assets = json.loads(assets_path.read_text(encoding="utf-8"))
    for asset in assets:
        if asset["host"].strip().lower() == normalized:
            return {**asset, "known": True}
    return {"host": host, "known": False}


def related_alerts(rule_id: str, agent: str, around: str, window_minutes: int = 60) -> dict:
    """Count alerts with the same rule on the same agent in the window before a time.

    Alerts from hisn/data/alerts.jsonl with the same `rule.id` and `agent.name` (agent compared
    ignoring case), with `around - window_minutes <= timestamp <= around` (both ends inclusive).
    Returns `{"count": int, "alert_ids": [...]}` in file order.
    `ValueError` unless `1 <= window_minutes <= 1440`.
    """
    if isinstance(window_minutes, bool) or not isinstance(window_minutes, int):
        raise ValueError("window_minutes must be an integer")
    if not 1 <= window_minutes <= 1440:
        raise ValueError("window_minutes must be between 1 and 1440")

    around_dt = datetime.fromisoformat(around.replace("Z", "+00:00"))
    start_dt = around_dt - timedelta(minutes=window_minutes)
    alert_ids: list[str] = []
    alerts_path = Path(__file__).resolve().parent / "data" / "alerts.jsonl"
    with alerts_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            alert = json.loads(line)
            if str(alert["rule"]["id"]) != str(rule_id):
                continue
            if str(alert["agent"]["name"]).strip().lower() != str(agent).strip().lower():
                continue
            timestamp = datetime.fromisoformat(alert["timestamp"].replace("Z", "+00:00"))
            if start_dt <= timestamp <= around_dt:
                alert_ids.append(alert["id"])
    return {"count": len(alert_ids), "alert_ids": alert_ids}


# You write these two:
#
# TOOLS: dict mapping each tool's name to the Python function above (plus search_runbooks from
#        retrieval.py), so the agent loop can call `TOOLS[name](**arguments)`.
# TOOL_SCHEMAS: a list of three dicts {"name", "description", "input_schema"}, one per tool, in
#        the same shape `hisn/server.py` and the agent loop expect: `input_schema` is a JSON
#        Schema object with "type": "object", "properties", "required" and
#        "additionalProperties": False. Parameter types are only "string" or "integer".
TOOLS: dict = {
    "lookup_asset": lookup_asset,
    "search_runbooks": search_runbooks,
    "related_alerts": related_alerts,
}

TOOL_SCHEMAS: list = [
    {
        "name": "lookup_asset",
        "description": lookup_asset.__doc__.strip(),
        "input_schema": {
            "type": "object",
            "properties": {"host": {"type": "string"}},
            "required": ["host"],
            "additionalProperties": False,
        },
    },
    {
        "name": "search_runbooks",
        "description": search_runbooks.__doc__.strip(),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "k": {"type": "integer"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "related_alerts",
        "description": related_alerts.__doc__.strip(),
        "input_schema": {
            "type": "object",
            "properties": {
                "rule_id": {"type": "string"},
                "agent": {"type": "string"},
                "around": {"type": "string"},
                "window_minutes": {"type": "integer"},
            },
            "required": ["rule_id", "agent", "around"],
            "additionalProperties": False,
        },
    },
]
