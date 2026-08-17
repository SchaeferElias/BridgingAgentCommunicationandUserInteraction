from typing import Any


def a2ui_to_hitl(a2ui_event: dict, hitl_request: dict) -> dict:
    """ translates a resolved A2UI button event back into a HITL response """
    context = a2ui_event.get("context", {}) or {}
    resolved_args = context.get("args", {}) or {}

    response: dict[str, Any] = {
        "id": context.get("id", hitl_request.get("id")),
        "interaction": a2ui_event.get("name"),
    }

    if response["interaction"] == "edit":
        response["args"] = _changed_args(resolved_args, hitl_request)
    else:
        response["args"] = []

    if context.get("message"):
        response["message"] = context["message"]

    if "correlationData" in hitl_request:
        response["correlationData"] = hitl_request["correlationData"]

    if "metadata" in a2ui_event:
        response["metadata"] = a2ui_event["metadata"]

    return response


def _original_values(request: dict) -> dict:
    """ maps argument name to its original value in the request, when present """
    originals: dict[str, Any] = {}
    for arg in request.get("arguments", []) or []:
        name = arg.get("name")
        if name is None:
            continue
        if "value" in arg:
            originals[name] = arg["value"]
    return originals


def _changed_args(resolved_args: dict, request: dict) -> list:
    """ returns only the arguments whose resolved value differs from the original """
    originals = _original_values(request)
    delta = []
    for name, value in resolved_args.items():
        if name not in originals or originals[name] != value:
            delta.append({"name": name, "value": value})
    return delta
