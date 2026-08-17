"""HITL extension implementation for the A2A extension example"""

import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA_DIR = Path(__file__).resolve().parent

EXTENSION_URI = "https://example.org/a2a/extensions/hitl/v1"
HITL_MIME_TYPE = "application/a2a-hitl+json"

_REQUEST_VALIDATOR = Draft202012Validator(
    json.loads((SCHEMA_DIR / "request.schema.json").read_text()),
    format_checker=FormatChecker(),
)
_RESPONSE_VALIDATOR = Draft202012Validator(
    json.loads((SCHEMA_DIR / "response.schema.json").read_text()),
    format_checker=FormatChecker(),
)


def hitl_extension_declaration() -> dict:
    """builds the agent-card capabilities.extensions entry for the HITL extension"""
    return {
        "uri": EXTENSION_URI,
        "description": "Carries human-in-the-loop requests and responses.",
        "required": False,
        "params": {
            "interactions": ["approve", "edit", "reject", "dismiss"],
            "argumentTypes": ["string", "number", "boolean", "array"],
            "honoursTimeout": True,
        },
    }


def validate_response(response: dict) -> None:
    """validates a HITL response payload against the response schema"""
    _RESPONSE_VALIDATOR.validate(response)


def build_hitl_request(case: str, task_id: str, context_id: str) -> dict:
    """builds a demonstration HITL request payload for one of the three cases"""
    correlation = {"a2a.taskId": task_id, "a2a.contextId": context_id}
    if case == "notify":
        request = {
            "id": task_id,
            "name": "Deployment completed",
            "context": "The scheduled deployment of the service has finished successfully.",
            "interactions": [],
            "correlationData": correlation,
        }
    elif case == "input":
        request = {
            "id": task_id,
            "name": "Provide the target environment",
            "description": "The agent needs the environment into which the service is deployed.",
            "interactions": ["approve", "reject"],
            "arguments": [
                {
                    "name": "environment",
                    "description": "The target environment.",
                    "editable": True,
                    "type": "string",
                    "enum": ["dev", "staging", "prod"],
                }
            ],
            "correlationData": correlation,
        }
    elif case == "approve":
        request = {
            "id": task_id,
            "name": "Approve scheduled payment run",
            "description": "The agent is about to release a scheduled payment run.",
            "interactions": ["approve", "edit", "reject"],
            "allowResponseMessage": True,
            "arguments": [
                {
                    "name": "amount",
                    "description": "The total amount to be released.",
                    "editable": True,
                    "type": "number",
                    "value": 12500,
                    "minimum": 0,
                }
            ],
            "correlationData": correlation,
        }
    else:
        raise ValueError(f"unknown case: {case!r} (expected notify, input, or approve)")

    _REQUEST_VALIDATOR.validate(request)
    return request
