from typing import Any


def hitl_to_openui(request: dict) -> str:
    """ translates a HITL request into an OpenUI Lang document """
    lines: list[str] = []
    state: list[str] = []
    controls: list[str] = []

    edit_allowed = "edit" in request.get("interactions", [])

    # heading and optional description
    heading_id = "heading"
    controls.append(heading_id)
    heading = _text_content(_quote(request["name"]), "large-heavy")

    body: list[str] = [f"{heading_id} = {heading}"]
    if request.get("description"):
        controls.append("description")
        body.append(f"description = {_text_content(_quote(request['description']))}")

    # one FormControl per argument
    argument_lines: list[str] = []
    for argument in request.get("arguments", []):
        control_id, decls, declared_state = _argument_to_control(argument, edit_allowed)
        controls.append(control_id)
        argument_lines.extend(decls)
        state.extend(declared_state)

    # optional message input
    message_allowed = request.get("allowResponseMessage", False)
    message_lines: list[str] = []
    if message_allowed:
        controls.append("message_separator")
        controls.append("ctrl_message")
        state.append("$message = \"\"")
        message_lines.append("message_separator = Separator(\"horizontal\")")
        message_lines.append(f"input_message = Input($message, {_quote('')}, \"text\")")
        message_lines.append(f"ctrl_message = FormControl({_quote('Message')}, input_message)")

    # one Button per interaction, grouped in a Buttons row
    button_ids: list[str] = []
    button_lines: list[str] = []
    for interaction in request.get("interactions", []):
        button_id = f"btn_{interaction}"
        button_ids.append(button_id)
        button_lines.append(f"{button_id} = {_interaction_to_button(interaction)}")
    controls.append("buttons")
    button_lines.append(f"buttons = Buttons([{', '.join(button_ids)}], \"row\")")

    # root Stack wrapping heading, description, argument controls, button row
    root = f"root = Stack([{', '.join(controls)}], \"column\", 16)"

    # $state declarations, root, every referenced component
    lines.extend(state)
    lines.append(root)
    lines.extend(body)
    lines.extend(argument_lines)
    lines.extend(message_lines)
    lines.extend(button_lines)
    return "\n".join(lines)


def _argument_to_control(argument: dict, edit_allowed: bool) -> tuple[str, list[str], list[str]]:
    """ maps a HITLArgument to a FormControl wrapping its input and any $state declaration """
    name = argument["name"]
    control_id = f"ctrl_{name}"
    input_id = f"input_{name}"

    editable = edit_allowed and argument.get("editable", True)
    if editable:
        expression = _argument_to_input(argument, name)
        state = [f"${name} = {_default_literal(argument)}"]
    else:
        expression = _argument_to_readonly(argument)
        state = []

    decls = [f"{input_id} = {expression}"]

    # optional description
    if argument.get("description"):
        description_id = f"desc_{name}"
        decls.append(f"{description_id} = {_text_content(_quote(argument['description']), 'small')}")
        inner = f"Stack([{description_id}, {input_id}], \"column\", 4)"
        inner_id = f"body_{name}"
        decls.append(f"{inner_id} = {inner}")
        decls.append(f"{control_id} = FormControl({_quote(name)}, {inner_id})")
    else:
        decls.append(f"{control_id} = FormControl({_quote(name)}, {input_id})")

    return control_id, decls, state


def _argument_to_input(argument: dict, name: str) -> str:
    """ maps an editable HITLArgument to its OpenUI input """
    arg_type = argument["type"]

    # single-select enum: string type carrying an "enum" list
    if arg_type == "string" and "enum" in argument:
        items = ", ".join(_select_item(option) for option in argument["enum"])
        return f"Select(${name}, [{items}])"

    # multi-select enum: array type carrying items.enum
    if arg_type == "array" and "enum" in argument.get("items", {}):
        items = ", ".join(_check_box_item(option) for option in argument["items"]["enum"])
        return f"CheckBoxGroup(${name}, [{items}])"

    # boolean: single SwitchItem inside a SwitchGroup
    if arg_type == "boolean":
        return f"SwitchGroup(${name}, [SwitchItem({_quote(name)}, \"\", {_quote(name)})])"

    # number: Slider when both bounds are present, else a numeric Input
    if arg_type == "number":
        if "minimum" in argument and "maximum" in argument:
            return f"Slider(${name}, \"continuous\", {argument['minimum']}, {argument['maximum']})"
        rules = _number_rules(argument)
        return f"Input(${name}, {_placeholder(argument)}, \"number\"{rules})"

    # date / date-time string: single-mode DatePicker
    string_format = argument.get("format")
    if string_format in ("date", "date-time"):
        return f"DatePicker(${name}, \"single\")"

    # string with email / uri format: typed Input with the matching validation rule
    if string_format == "email":
        return f"Input(${name}, {_placeholder(argument)}, \"email\", {{ \"email\": True }})"
    if string_format == "uri":
        return f"Input(${name}, {_placeholder(argument)}, \"url\", {{ \"url\": True }})"

    # plain string: text Input
    return f"Input(${name}, {_placeholder(argument)}, \"text\")"


def _argument_to_readonly(argument: dict) -> str:
    """ maps a non-editable HITLArgument to a read-only OpenUI display of its current value """
    arg_type = argument["type"]
    value = argument.get("value")

    # single-select enum: mark the chosen option in a list of all options
    if arg_type == "string" and "enum" in argument:
        selected = [value] if value is not None else []
        return _readonly_options(argument["enum"], selected)

    # multi-select enum: mark every chosen option in a list of all options
    if arg_type == "array" and "enum" in argument.get("items", {}):
        selected = value if isinstance(value, list) else []
        return _readonly_options(argument["items"]["enum"], selected)

    # boolean: literal true / false as text
    if arg_type == "boolean":
        return _text_content(_quote("true" if value else "false"))

    # date / date-time: formatted text
    string_format = argument.get("format")
    if string_format in ("date", "date-time"):
        return _text_content(_quote(_format_datetime(value, string_format)))

    # any other scalar: plain text
    return _text_content(_quote("" if value is None else str(value)))


def _readonly_options(options: list, selected: list) -> str:
    """ renders every option as a marked line """
    children = []
    for option in options:
        mark = "[x] " if option in selected else "[ ] "
        children.append(_text_content(_quote(mark + str(option))))
    return f"Stack([{', '.join(children)}], \"column\", 2)"


def _default_literal(argument: dict) -> str:
    """ renders the initial $state value for an editable argument as an OpenUI Lang literal """
    value = argument.get("value", argument.get("default"))
    arg_type = argument["type"]
    if arg_type == "boolean":
        return "True" if value else "False"
    if arg_type == "number":
        return "0" if value is None else str(value)
    if arg_type == "array":
        items = ", ".join(_quote(str(item)) for item in (value or []))
        return f"[{items}]"
    return _quote("" if value is None else str(value))


def _number_rules(argument: dict) -> str:
    """ builds an optional min / max rules object for an unbounded numeric Input """
    parts = []
    if "minimum" in argument:
        parts.append(f"\"min\": {argument['minimum']}")
    if "maximum" in argument:
        parts.append(f"\"max\": {argument['maximum']}")
    if not parts:
        return ""
    return f", {{ {', '.join(parts)} }}"


def _placeholder(argument: dict) -> str:
    """ returns the argument placeholder as a quoted literal """
    return _quote(argument.get("placeholder", ""))


def _interaction_to_button(interaction: str) -> str:
    """ maps an interaction name to a Button whose action reports it to the assistant """
    variant = {"approve": "primary", "reject": "secondary"}.get(interaction, "tertiary")
    button_type = "destructive" if interaction == "reject" else "normal"
    action = f"Action([@ToAssistant({_quote(interaction)})])"
    label = _quote(interaction.capitalize())
    return f"Button({label}, {action}, {_quote(variant)}, {_quote(button_type)})"


def _select_item(option: str) -> str:
    """ builds a SelectItem with matching value and label """
    return f"SelectItem({_quote(str(option))}, {_quote(str(option))})"


def _check_box_item(option: str) -> str:
    """ builds a CheckBoxItem with label, empty description and its own name """
    return f"CheckBoxItem({_quote(str(option))}, \"\", {_quote(str(option))})"


def _text_content(text: str, size: str = "default") -> str:
    """ builds a TextContent expression with an optional size """
    if size == "default":
        return f"TextContent({text})"
    return f"TextContent({text}, {_quote(size)})"


def _quote(text: str) -> str:
    """ renders a Python string as a double-quoted OpenUI Lang literal """
    escaped = str(text).replace("\\", "\\\\").replace("\"", "\\\"")
    return f"\"{escaped}\""


def _format_datetime(value, string_format: str) -> str:
    """ formats an ISO date or date-time value into a human-readable string """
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
