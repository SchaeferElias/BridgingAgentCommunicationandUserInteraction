"""Bridge between the LangGraph interrupt payload and the HITL protocol.

``HumanInTheLoopMiddleware`` pauses the graph on a guarded tool call and
surfaces ``action_requests`` (tool ``name`` + ``args``); the graph resumes on a
matching list of ``decisions``. These functions translate an ``action_request``
into a HITL request and a HITL response back into a LangGraph decision.
"""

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

_ADVERTISED_INTERACTIONS = ["approve", "edit", "reject"]


def _emit_argument(arg_name: str, value: Any) -> dict:
    """maps a tool-argument value onto a schema-valid HITL argument"""
    if isinstance(value, bool):
        return {"name": arg_name, "type": "boolean", "editable": True, "value": value}
    if isinstance(value, (int, float)):
        return {"name": arg_name, "type": "number", "editable": True, "value": value}
    if isinstance(value, str):
        return {"name": arg_name, "type": "string", "editable": True, "value": value}

    return {
        "name": arg_name,
        "type": "string",
        "editable": True,
        "value": json.dumps(value),
        "description": "Serialised from a non-scalar tool argument (JSON-encoded).",
    }


def action_request_to_hitl(action_request: dict, request_id: str) -> dict:
    """builds a HITL request from a LangGraph action request"""
    name = action_request.get("name") or action_request.get("action")
    args = action_request.get("args", {}) or {}

    arguments = [_emit_argument(arg_name, value) for arg_name, value in args.items()]

    request = {
        "id": request_id,
        "name": f"Review tool call: {name}",
        "description": action_request.get("description", f"Review the {name} tool call."),
        "context": "Raised by the LangChain HumanInTheLoopMiddleware interrupt.",
        "interactions": _ADVERTISED_INTERACTIONS,
        "arguments": arguments,
        "allowResponseMessage": True,
        "correlationData": {"actionName": name, "requestId": request_id},
    }
    _REQUEST_VALIDATOR.validate(request)
    return request


def _deserialize_if_needed(original: Any, edited: Any) -> Any:
    """translates an edited HITL value back to the type of the original tool argument"""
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


def hitl_to_decision(response: dict, action_request: dict) -> dict:
    """translates a HITL response into a LangGraph resume decision"""
    _RESPONSE_VALIDATOR.validate(response)
    interaction = response["interaction"]

    if interaction == "approve":
        return {"type": "approve"}

    if interaction == "reject":
        decision: dict[str, Any] = {"type": "reject"}
        if response.get("message"):
            decision["message"] = response["message"]
        return decision

    original_args = dict(action_request.get("args", {}) or {})
    args = dict(original_args)
    for arg in response.get("args", []):
        name = arg["name"]
        args[name] = _deserialize_if_needed(original_args.get(name), arg["value"])
    return {
        "type": "edit",
        "edited_action": {"name": action_request.get("name"), "args": args},
    }


def validate_request(request: dict) -> None:
    """validates a request against the request schema"""
    _REQUEST_VALIDATOR.validate(request)


def validate_response(response: dict) -> None:
    """validates a response against the response schema"""
    _RESPONSE_VALIDATOR.validate(response)
