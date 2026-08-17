from typing import Any


def hitl_to_a2ui(request: dict) -> list[dict]:
    """ translates a HITL request into an A2UI v0.9 message stream """
    surface_id = request["id"]
    components: list[dict[str, Any]] = []
    root_children: list[str] = []

    # add heading
    components.append(
        {"id": "heading", "component": "Text", "text": request["name"], "variant": "h3"}
    )
    root_children.append("heading")

    # add description
    if request.get("description"):
        components.append(
            {
                "id": "description",
                "component": "Text",
                "text": request["description"],
                "variant": "body",
            }
        )
        root_children.append("description")

    # add arguments, each as a Column group of a Text label and its input component
    edit_allowed = "edit" in request.get("interactions", [])
    for argument in request.get("arguments", []):
        group = _argument_to_group(argument, edit_allowed)
        components.extend(group)
        root_children.append(group[0]["id"])

    # add a message group of a Text label and its TextField when the request allows a free-text response message
    message_allowed = request.get("allowResponseMessage", False)
    if message_allowed:
        components.extend([
            {"id": "message_divider", "component": "Divider", "axis": "horizontal"},
            {
                "id": "message_group",
                "component": "Column",
                "children": ["label_message", "message"],
            },
            {
                "id": "label_message",
                "component": "Text",
                "text": "Message",
                "variant": "caption",
            },
            {
                "id": "message",
                "component": "TextField",
                "value": {"path": "/message"},
                "textFieldType": "shortText",
            },
        ])
        root_children.append("message_divider")
        root_children.append("message_group")

    # add interactions as buttons
    button_ids: list[str] = []
    for interaction in request.get("interactions", []):
        button = _interaction_to_button(interaction, message_allowed)
        components.append(button)
        button_ids.append(button["id"])
    components.append(
        {"id": "buttons_row", "component": "Row", "children": button_ids}
    )
    root_children.append("buttons_row")

    # Root Column wrapping everything in order
    components.insert(
        0, {"id": "root", "component": "Column", "children": root_children}
    )

    # create data model to prefill input component with current values
    data_model: dict[str, Any] = {
        "id": surface_id,
        "args": {
            arg["name"]: arg["value"]
            for arg in request.get("arguments", [])
            if "value" in arg
        },
    }

    # add correlationData to data model if present in request
    if "correlationData" in request:
        data_model["correlationData"] = request["correlationData"]

    # add an empty message slot to the data model when the response message is allowed
    if message_allowed:
        data_model["message"] = ""

    # return A2UI message stream, to create surface, update (create) components, and update data model
    return [
        {"version": "v0.9", "createSurface": {"surfaceId": surface_id, "catalogId": "basic"}},
        {"version": "v0.9", "updateComponents": {"surfaceId": surface_id, "components": components}},
        {"version": "v0.9", "updateDataModel": {"surfaceId": surface_id, "path": "/", "value": data_model}},
    ]


def _argument_to_group(argument: dict, edit_allowed: bool) -> list[dict]:
    """ maps a single HITLArgument to a Column group of a Text label and its control"""
    name = argument["name"]
    group_id = f"arg_{name}"
    label_id = f"label_{name}"

    if edit_allowed and argument.get("editable", True):
        control = [_argument_to_input(argument)]
    else:
        control = _argument_to_readonly(argument)

    label = {
        "id": label_id,
        "component": "Text",
        "text": name,
        "variant": "caption",
    }
    group_children = [label_id]
    extra: list[dict] = []

    # optional per-argument description
    if argument.get("description"):
        description_id = f"description_{name}"
        extra.append({
            "id": description_id,
            "component": "Text",
            "text": argument["description"],
            "variant": "caption",
        })
        group_children.append(description_id)

    group_children.append(control[0]["id"])
    group = {
        "id": group_id,
        "component": "Column",
        "children": group_children,
    }
    return [group, label, *extra, *control]


def _argument_to_readonly(argument: dict) -> list[dict]:
    """ maps a single HITLArgument to a read-only display of its current value """
    name = argument["name"]
    comp_id = f"input_{name}"
    path = {"path": f"/args/{name}"}
    arg_type = argument["type"]
    value = argument.get("value")

    # single-select enum: radio-style list of all options, selected one marked
    if arg_type == "string" and "enum" in argument:
        return _readonly_options(comp_id, argument["enum"], [value],
                                 "radio_button_checked", "radio_button_unchecked")

    # multi-select enum: checkbox-style list of all options, selected ones marked
    if arg_type == "array" and "enum" in argument.get("items", {}):
        selected = value if isinstance(value, list) else []
        return _readonly_options(comp_id, argument["items"]["enum"], selected,
                                 "check_box", "check_box_outline_blank")

    # boolean: Icon and Text
    if arg_type == "boolean":
        icon_id = f"{comp_id}_icon"
        text_id = f"{comp_id}_text"
        return [
            {
                "id": comp_id,
                "component": "Row",
                "children": [icon_id, text_id],
            },
            {
                "id": icon_id,
                "component": "Icon",
                "name": "check_box" if value else "check_box_outline_blank",
            },
            {
                "id": text_id,
                "component": "Text",
                "text": "true" if value else "false",
                "variant": "body",
            },
        ]

    # date / date-time: formatted Text 
    string_format = argument.get("format")
    if string_format in ("date", "date-time"):
        return [{
            "id": comp_id,
            "component": "Text",
            "text": _format_datetime(value, string_format),
            "variant": "body",
        }]

    # other value: plain text 
    return [{
        "id": comp_id,
        "component": "Text",
        "text": path,
        "variant": "body",
    }]


def _readonly_options(comp_id: str, options: list, selected: list,
                      on_icon: str, off_icon: str) -> list[dict]:
    """ builds a Column listing every option as an Icon and Text, marking the selected ones """
    components: list[dict] = []
    row_ids: list[str] = []
    for index, option in enumerate(options):
        icon_id = f"{comp_id}_icon_{index}"
        text_id = f"{comp_id}_text_{index}"
        row_id = f"{comp_id}_opt_{index}"
        is_selected = option in selected
        components.append({
            "id": icon_id,
            "component": "Icon",
            "name": on_icon if is_selected else off_icon,
        })
        components.append({
            "id": text_id,
            "component": "Text",
            "text": option,
            "variant": "body",
        })
        components.append({
            "id": row_id,
            "component": "Row",
            "children": [icon_id, text_id],
        })
        row_ids.append(row_id)
    container = {"id": comp_id, "component": "Column", "children": row_ids}
    return [container, *components]


def _format_datetime(value, string_format: str) -> str:
    """ formats an ISO date or date-time value into a clean human-readable string """
    if not isinstance(value, str) or not value:
        return ""
    text = value.replace("Z", "")
    date_part, _, time_part = text.partition("T")
    year, month, day = (date_part.split("-") + ["", "", ""])[:3]
    months = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
              "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    try:
        readable_date = f"{int(day)} {months[int(month)]} {year}"
    except (ValueError, IndexError):
        return value
    if string_format == "date-time" and time_part:
        return f"{readable_date}, {time_part[:5]} UTC"
    return readable_date


def _argument_to_input(argument: dict) -> dict:
    """ maps a single HITLArgument to its A2UI input component """
    name = argument["name"]
    comp_id = f"input_{name}"
    path = {"path": f"/args/{name}"}
    arg_type = argument["type"]

    # single-select enum: string type carrying an "enum" list
    if arg_type == "string" and "enum" in argument:
        options = [{"label": option, "value": option} for option in argument["enum"]]
        return {
            "id": comp_id,
            "component": "ChoicePicker",
            "options": options,
            "selections": path,
            "maxAllowedSelections": 1,
        }

    # multi-select enum: array type carrying items.enum
    if arg_type == "array" and "enum" in argument.get("items", {}):
        options = [{"label": option, "value": option} for option in argument["items"]["enum"]]
        return {
            "id": comp_id,
            "component": "ChoicePicker",
            "options": options,
            "selections": path,
            "maxAllowedSelections": len(options),
        }

    # boolean: CheckBox with text label for title
    if arg_type == "boolean":
        return {
            "id": comp_id,
            "component": "CheckBox",
            "label": name,
            "value": path,
        }

    # number: Slider when a min and max bound is defined, else a numeric TextField
    if arg_type == "number":
        if "minimum" in argument and "maximum" in argument:
            return {
                "id": comp_id,
                "component": "Slider",
                "value": path,
                "minValue": argument["minimum"],
                "maxValue": argument["maximum"],
            }
        return {
            "id": comp_id,
            "component": "TextField",
            "value": path,
            "textFieldType": "number",
        }

    # date / date-time string: DateTimeInput
    string_format = argument.get("format")
    if string_format in ("date", "date-time"):
        return {
            "id": comp_id,
            "component": "DateTimeInput",
            "value": path,
            "enableDate": True,
            "enableTime": string_format == "date-time",
        }

    # string: TextField
    return {
        "id": comp_id,
        "component": "TextField",
        "value": path,
        "textFieldType": "shortText",
    }


def _interaction_to_button(interaction: str, message_allowed: bool = False) -> dict:
    """Map an interaction name to its A2UI Button component."""
    variant = {"approve": "primary", "reject": "danger"}.get(interaction, "secondary")
    context = {
        "id": {"path": "/id"},
        "correlationData": {"path": "/correlationData"},
    }
    if interaction == "edit":
        context["args"] = {"path": "/args"}
    if interaction == "reject" and message_allowed:
        context["message"] = {"path": "/message"}
    return {
        "id": f"btn_{interaction}",
        "component": "Button",
        "text": interaction.capitalize(),
        "variant": variant,
        "action": {
            "event": {
                "name": interaction,
                "context": context,
            }
        },
    }