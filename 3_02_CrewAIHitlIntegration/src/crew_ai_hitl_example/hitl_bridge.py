"""Bridge between the CrewAI ``@before_tool_call`` hook and the HITL protocol."""

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_DIR = Path(__file__).resolve().parent

_REQUEST_VALIDATOR = Draft202012Validator(
    json.loads((SCHEMA_DIR / "request.schema.json").read_text()),
    format_checker=FormatChecker(),
)
_RESPONSE_VALIDATOR = Draft202012Validator(
    json.loads((SCHEMA_DIR / "response.schema.json").read_text()),
    format_checker=FormatChecker(),
)


def _emit_argument(name: str, value: Any) -> dict:
    """maps a tool-argument value onto a schema-valid HITL argument"""
    if isinstance(value, bool):
        return {"name": name, "type": "boolean", "editable": True, "value": value}
    if isinstance(value, (int, float)):
        return {"name": name, "type": "number", "editable": True, "value": value}
    if isinstance(value, str):
        return {"name": name, "type": "string", "editable": True, "value": value}

    return {
        "name": name,
        "type": "string",
        "editable": True,
        "value": json.dumps(value),
        "description": "Serialised from a non-scalar tool argument (JSON-encoded).",
    }


def tool_call_to_request(tool_name: str, tool_input: dict, call_id: str) -> dict:
    """builds a HITL request from an intercepted CrewAI tool call"""
    arguments = [_emit_argument(name, value) for name, value in tool_input.items()]

    request = {
        "id": call_id,
        "name": f"Approve tool call: {tool_name}",
        "description": f"The agent is about to call the {tool_name} tool.",
        "context": "Intercepted by the CrewAI @before_tool_call hook before the tool executes.",
        "interactions": ["approve", "edit", "reject"],
        "arguments": arguments,
        "allowResponseMessage": False,
        "correlationData": {"tool": tool_name, "callId": call_id},
    }
    _REQUEST_VALIDATOR.validate(request)
    return request


def _deserialize_if_needed(original: Any, edited: Any) -> Any:
    """coerces an edited HITL value back to the type of the original tool argument"""
    if isinstance(edited, str) and not isinstance(original, str):
        if isinstance(original, bool):
            return edited.strip().lower() in ("true", "1", "yes")
        if isinstance(original, int):
            return int(edited)
        if isinstance(original, float):
            return float(edited)
        if isinstance(original, (list, dict)) or original is None:
            return json.loads(edited)
    return edited


def apply_response(response: dict, tool_input: dict) -> dict:
    """applies a validated HITL response to the intercepted tool input"""
    _RESPONSE_VALIDATOR.validate(response)
    interaction = response["interaction"]

    if interaction == "reject":
        raise Rejected(response.get("message"))

    edited = dict(tool_input)
    for arg in response.get("args", []):
        name = arg["name"]
        edited[name] = _deserialize_if_needed(tool_input.get(name), arg["value"])
    return edited


class Rejected(Exception):
    """raised when the human rejects a HITL request"""


def validate_request(request: dict) -> None:
    """validates a request against the request schema"""
    _REQUEST_VALIDATOR.validate(request)


def validate_response(response: dict) -> None:
    """validates a response against the response schema"""
    _RESPONSE_VALIDATOR.validate(response)
