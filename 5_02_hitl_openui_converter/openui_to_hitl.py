from typing import Any


def openui_to_hitl(assistant_message: dict, state: dict, hitl_request: dict) -> dict:
    """ translates an intercepted @ToAssistant message plus its $state snapshot back into a HITL response """
    interaction = _interaction(assistant_message)

    response: dict[str, Any] = {
        "id": hitl_request.get("id"),
        "interaction": interaction,
    }

    # only an edit carries changed values; every other interaction reports an empty delta
    if interaction == "edit":
        response["args"] = _changed_args(state or {}, hitl_request)
    else:
        response["args"] = []

    # carry a free-text message when the surface state holds one
    if (state or {}).get("message"):
        response["message"] = state["message"]

    # correlationData echoed from the request
    if "correlationData" in hitl_request:
        response["correlationData"] = hitl_request["correlationData"]

    return response


def _interaction(assistant_message: Any) -> Any:
    """ reads the chosen interaction from the message, accepting a dict payload or a bare string """
    if isinstance(assistant_message, dict):
        return assistant_message.get("interaction")
    return assistant_message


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


def _editable_names(request: dict) -> set:
    """ returns the names of arguments the host rendered as editable inputs """
    edit_allowed = "edit" in (request.get("interactions", []) or [])
    names = set()
    for arg in request.get("arguments", []) or []:
        name = arg.get("name")
        if name is None:
            continue
        if edit_allowed and arg.get("editable", True):
            names.add(name)
    return names


def _changed_args(state: dict, request: dict) -> list:
    """ returns only the editable arguments whose $state value differs from the original """
    originals = _original_values(request)
    editable = _editable_names(request)
    delta = []
    for name, value in state.items():
        if name not in editable:
            continue
        if name not in originals or originals[name] != value:
            delta.append({"name": name, "value": value})
    return delta
