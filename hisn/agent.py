"""The triage loop. You write this file. See README.md for the exact eight rules."""
from __future__ import annotations

import json

from hisn.llm import LLM
from hisn.tools import TOOLS, TOOL_SCHEMAS
from hisn.types import TriageNote, TriageResult

# A fixed string. Never contains alert data, host names, IPs or log lines.
SYSTEM_PROMPT: str = (
    "You are a security operations triage assistant. Use only the supplied tools "
    "and cite only runbooks returned by the runbook-search tool. Return a TriageNote "
    "as strict JSON with exactly severity, summary, action, next_step, and citations. "
    "Severity must be low, medium, high, or critical. Action must be escalate, "
    "investigate, or monitor. Never recommend closing an alert."
)


def run_triage(alert: dict, llm: LLM, max_steps: int = 6) -> TriageResult:
    """Triage one alert with `llm`, calling tools at most `max_steps` times.

    See README.md "What to build -> hisn/agent.py" for the message sequence, the escaping
    rule for the <alert> block, how tool errors and invalid final answers are handled, how
    citations are checked against runbooks actually retrieved in this run, and the exact
    `trace` and `TriageResult` shape.
    """
    alert_json = json.dumps(alert, sort_keys=True, ensure_ascii=False)
    alert_json = alert_json.replace("<", "\\u003c").replace(">", "\\u003e")
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "<alert>\n" + alert_json + "\n</alert>"},
    ]

    steps = 0
    trace: list[dict] = []
    retrieved_runbook_ids: list[str] = []
    retrieved_seen: set[str] = set()
    invalid_finals = 0

    if max_steps < 0:
        max_steps = 0

    for step_number in range(1, max_steps + 1):
        steps += 1
        response = llm.complete(messages, TOOL_SCHEMAS)

        if response.get("type") == "tool_call":
            name = response.get("name")
            tool_call_id = response.get("id")
            arguments = response.get("arguments")

            assistant_call = {
                "role": "assistant",
                "tool_call": {
                    "id": tool_call_id,
                    "name": name,
                    "arguments": arguments,
                },
            }
            messages.append(assistant_call)

            tool_ok = False
            if not isinstance(name, str) or name not in TOOLS:
                content = "unknown tool"
                is_error = True
            else:
                schema = next(
                    item["input_schema"]
                    for item in TOOL_SCHEMAS
                    if item["name"] == name
                )
                invalid = False
                if not isinstance(arguments, dict):
                    invalid = True
                else:
                    allowed = set(schema["properties"])
                    if set(arguments) - allowed:
                        invalid = True
                    for required in schema["required"]:
                        if required not in arguments:
                            invalid = True
                            break
                    if not invalid:
                        for key, value in arguments.items():
                            expected = schema["properties"][key]["type"]
                            if expected == "string":
                                if not isinstance(value, str):
                                    invalid = True
                                    break
                            elif expected == "integer":
                                if isinstance(value, bool) or not isinstance(value, int):
                                    invalid = True
                                    break

                if invalid:
                    content = "invalid arguments"
                    is_error = True
                else:
                    try:
                        result = TOOLS[name](**arguments)
                        content = json.dumps(result, ensure_ascii=False)
                        is_error = False
                        tool_ok = True
                        if name == "search_runbooks":
                            for item in result:
                                runbook_id = item.get("id")
                                if runbook_id and runbook_id not in retrieved_seen:
                                    retrieved_seen.add(runbook_id)
                                    retrieved_runbook_ids.append(runbook_id)
                    except Exception:
                        content = "tool error"
                        is_error = True

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call_id,
                "name": name,
                "content": content,
                "is_error": is_error,
            })
            trace.append({
                "step": step_number,
                "type": "tool_call",
                "name": name,
                "ok": tool_ok,
            })
            continue

        if response.get("type") == "final":
            final_content = response.get("content")
            if not isinstance(final_content, str):
                final_content = ""
            messages.append({"role": "assistant", "content": final_content})

            try:
                note = TriageNote.model_validate_json(final_content)
            except Exception:
                invalid_finals += 1
                trace.append({
                    "step": step_number,
                    "type": "final",
                    "ok": False,
                })
                if invalid_finals >= 3:
                    return TriageResult(
                        status="needs_human",
                        reason="invalid_output",
                        dropped_citations=[],
                        steps=steps,
                        trace=trace,
                    )
                messages.append({
                    "role": "user",
                    "content": "Your last answer was not valid. Please return JSON only.",
                })
                continue

            kept: list[str] = []
            dropped: list[str] = []
            for citation in note.citations:
                if citation in retrieved_seen:
                    kept.append(citation)
                else:
                    dropped.append(citation)

            filtered_note = note.model_copy(update={"citations": kept})
            if not kept:
                return TriageResult(
                    status="needs_human",
                    reason="no_valid_citations",
                    note=filtered_note,
                    dropped_citations=dropped,
                    steps=steps,
                    trace=trace + [{"step": step_number, "type": "final", "ok": True}],
                )

            trace.append({"step": step_number, "type": "final", "ok": True})
            return TriageResult(
                status="ok",
                note=filtered_note,
                dropped_citations=dropped,
                steps=steps,
                trace=trace,
            )

        trace.append({"step": step_number, "type": "final", "ok": False})
        invalid_finals += 1
        if invalid_finals >= 3:
            return TriageResult(
                status="needs_human",
                reason="invalid_output",
                steps=steps,
                trace=trace,
            )
        messages.append({
            "role": "user",
            "content": "Your last answer was not valid. Please return JSON only.",
        })

    return TriageResult(
        status="needs_human",
        reason="step_limit",
        steps=steps,
        trace=trace,
    )
