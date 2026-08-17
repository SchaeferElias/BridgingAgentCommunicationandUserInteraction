"""Merging of A2UI and OpenUI Lang surfaces

accompanies the appendix section "Composing Generated Surfaces from
Multiple Sub-Agents" of the thesis.
"""

from __future__ import annotations

import copy
import json
import os
import re

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()

DYNAMIC_MERGE_MODEL = os.environ["ANTHROPIC_DEFAULT_OPUS_MODEL"]

client = Anthropic(
    base_url=os.environ["ANTHROPIC_BASE_URL"],
    api_key=os.environ["ANTHROPIC_AUTH_TOKEN"],
)


def invoke(prompt: str, max_tokens: int = 2048) -> str:
    """Send a single user prompt to the model and return the text response."""
    message = client.messages.create(
        model=DYNAMIC_MERGE_MODEL,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text

A2UI_CATALOG = ", ".join(json.load(open("basic_catalog.json"))["components"])


# A2UI -- static merge

def _prefix_a2ui_components(components: list[dict], prefix: str) -> list[dict]:
    """Return a copy of the components with every component id prefixed."""
    prefixed: list[dict] = []
    for component in components:
        new_component = copy.deepcopy(component)
        new_component["id"] = f"{prefix}{component['id']}"
        if "children" in new_component:
            new_component["children"] = [
                f"{prefix}{child}" for child in new_component["children"]
            ]
        if "child" in new_component:
            new_component["child"] = f"{prefix}{new_component['child']}"
        prefixed.append(new_component)
    return prefixed


def _a2ui_root_id(surface: dict, prefix: str) -> str:
    """Return the prefixed id of the root component or first component of an A2UI surface."""
    components = surface["updateComponents"]["components"]
    ids = {component["id"] for component in components}
    root = "root" if "root" in ids else components[0]["id"]
    return f"{prefix}{root}"


def static_merge_a2ui(
    surfaces: dict[str, dict],
    merged_surface_id: str = "merged",
    outer_component: str = "Column",
) -> dict:
    """Statically merge multiple A2UI surfaces into a single surface.

    ``surfaces`` maps a prefix (such as ``"order"``) to an A2UI surface. Each
    surface has its component identifiers prefixed with ``"<prefix>_"`` to avoid
    collisions, and the former roots are wrapped in a new outer container.
    """
    merged_components: list[dict] = []
    former_roots: list[str] = []

    for prefix, surface in surfaces.items():
        surface_dict = copy.deepcopy(surface)
        components = surface_dict["updateComponents"]["components"]
        merged_components.extend(_prefix_a2ui_components(components, f"{prefix}_"))
        former_roots.append(_a2ui_root_id(surface_dict, f"{prefix}_"))

    outer_root = {
        "id": "root",
        "component": outer_component,
        "children": former_roots,
    }
    return {
        "version": "v0.9",
        "updateComponents": {
            "surfaceId": merged_surface_id,
            "components": [outer_root, *merged_components],
        },
    }


# OpenUI Lang -- static merge

def _parse_openui(source: str) -> list[tuple[str, str]]:
    """Parse OpenUI Lang source into an ordered list of (identifier, expression)."""
    statements: list[tuple[str, str]] = []
    for line in source.splitlines():
        if not line.strip():  # empty line
            continue
        match = re.compile(r"^\s*(\$?[A-Za-z_][\w]*)\s*=\s*(.*)$").match(line)
        if not match:  # invalid line
            continue
        statements.append((match.group(1), match.group(2).strip()))
    return statements


def _prefix_openui(source: str, prefix: str) -> tuple[list[tuple[str, str]], str]:
    """Prefix every identifier and state variable in an OpenUI Lang surface.

    Returns the prefixed statements together with the prefixed root identifier.
    Component identifiers gain the plain prefix, while state variables keep their
    leading ``$`` and gain the prefix after it (``$paid`` -> ``$invoice_paid``).

    Only identifier references are rewritten. Quoted string literals are left
    untouched, so that prefixing ``pay = Button("Pay now", Action([@ToAssistant("pay")]))``
    renames the identifier ``pay`` but leaves the literal ``"pay"`` unchanged.
    """
    statements = _parse_openui(source)
    names = [name for name, _ in statements]

    def prefixed_name(name: str) -> str:
        if name.startswith("$"):
            return f"${prefix}{name[1:]}"
        return f"{prefix}{name}"

    rename = {name: prefixed_name(name) for name in names}

    # A single token is either a quoted string or an identifier (optionally a
    # ``$`` state variable). Strings are returned as-is, identifiers are renamed
    # if they are one of the surface names.
    token = re.compile(r'"[^"]*"|\$?[A-Za-z_][\w]*')

    def rewrite_expression(expression: str) -> str:
        def replace_token(match: re.Match) -> str:
            text = match.group(0)
            if text.startswith('"'):
                return text
            return rename.get(text, text)

        return token.sub(replace_token, expression)

    prefixed_statements = [
        (rename[name], rewrite_expression(expression)) for name, expression in statements
    ]

    root = "root" if "root" in names else names[0]
    return prefixed_statements, rename[root]


def _render_openui(statements: list[tuple[str, str]]) -> str:
    """Render OpenUI Lang statements back into source, state variables first."""
    state = [f"{name} = {expr}" for name, expr in statements if name.startswith("$")]
    components = [f"{name} = {expr}" for name, expr in statements if not name.startswith("$")]
    return "\n".join([*state, *components])


def static_merge_openui(
    surfaces: dict[str, str],
    outer_gap: int = 16,
) -> str:
    """Statically merge multiple OpenUI Lang surfaces into a single surface.

    ``surfaces`` maps a prefix to OpenUI Lang source. Each surface has its
    component identifiers and reactive state variables prefixed, and a new outer
    ``root`` statement holds the former roots.
    """
    merged: list[tuple[str, str]] = []
    former_roots: list[str] = []

    for prefix, source in surfaces.items():
        prefixed_statements, prefixed_root = _prefix_openui(source, f"{prefix}_")
        merged.extend(prefixed_statements)
        former_roots.append(prefixed_root)

    outer_root = ("root", f'Stack([{", ".join(former_roots)}], "column", {outer_gap})')
    return _render_openui([outer_root, *merged])


# A2UI Dynamic merge -- placeholder variant

_PLACEHOLDER_A2UI_PROMPT = """You compose a user interface for the following situation.
An orchestrator presents surfaces returned by these sub-agents: {ids}.
Author an A2UI surface (a JSON object with the same shape as the example) that decides
WHERE each sub-surface is placed. For every sub-agent, insert exactly one placeholder
component of the form {{"id": "<id>-ph", "component": "SubSurface", "surfaceId": "<id>"}}.
You MAY add your own layout and heading components around the placeholders, using only these
catalog components: {catalog}.
A heading is a "Text" component with a "variant" such as "h1". A "Card" wraps a single "child",
so to place several components in a card, wrap them in a "Column" and pass that id as the child.
Do NOT invent any content of the sub-surfaces themselves.
Respond with the raw JSON object only. No markdown code fences and no text before or after it.
Example placeholder surface shape:
{{
  "version": "v0.9",
  "updateComponents": {{
    "surfaceId": "merged",
    "components": [
      {{"id": "root", "component": "Column", "children": ["heading", "x-ph"]}},
      {{"id": "heading", "component": "Text", "text": "Overview", "variant": "h1"}},
      {{"id": "x-ph", "component": "SubSurface", "surfaceId": "x"}}
    ]
  }}
}}
"""


def _replace_a2ui_placeholders(
    orchestrator_surface: dict,
    sub_surfaces: dict[str, dict],
) -> dict:
    """Deterministically replace SubSurface placeholders with prefixed sub-surfaces.

    Every component of type ``SubSurface`` referencing ``surfaceId`` ``s`` is
    replaced by the prefixed components of sub-surface ``s``, and any reference to
    the placeholder id in a ``children`` list is rewritten to the prefixed root of
    that sub-surface.
    """
    merged = copy.deepcopy(orchestrator_surface)
    components = merged["updateComponents"]["components"]

    placeholder_to_root: dict[str, str] = {}
    injected: list[dict] = []
    kept: list[dict] = []

    for component in components:
        if component.get("component") == "SubSurface":
            surface_id = component["surfaceId"]
            if surface_id not in sub_surfaces:
                raise ValueError(f"no sub-surface provided for '{surface_id}'")
            sub_dict = copy.deepcopy(sub_surfaces[surface_id])
            prefix = f"{surface_id}_"
            injected.extend(
                _prefix_a2ui_components(
                    sub_dict["updateComponents"]["components"], prefix
                )
            )
            placeholder_to_root[component["id"]] = _a2ui_root_id(sub_dict, prefix)
        else:
            kept.append(component)

    # Rewrite children references from placeholder ids to prefixed sub-surface roots
    for component in kept:
        if "children" in component:
            component["children"] = [
                placeholder_to_root.get(child, child) for child in component["children"]
            ]

    merged["updateComponents"]["components"] = [*kept, *injected]
    return merged


def dynamic_merge_a2ui_placeholder(sub_surfaces: dict[str, dict]) -> dict:
    """Dynamically merge A2UI sub-surfaces using a placeholder."""
    prompt = _PLACEHOLDER_A2UI_PROMPT.format(ids=", ".join(sub_surfaces), catalog=A2UI_CATALOG)
    orchestrator_surface = json.loads(invoke(prompt))
    return _replace_a2ui_placeholders(orchestrator_surface, sub_surfaces)


# OpenUI Dynamic merge -- placeholder variant

_PLACEHOLDER_OPENUI_PROMPT = """You compose a user interface for the following situation.
An orchestrator presents surfaces returned by these sub-agents: {ids}.
Author an OpenUI Lang surface (one ``identifier = expression`` per line, rooted at a
``root`` statement) that decides WHERE each sub-surface is placed. For every sub-agent,
insert exactly one placeholder statement of the form ``<id>_slot = SubSurface("<id>")``
and reference it from the root. You MAY add your own layout and heading statements.
Do NOT invent any content of the sub-surfaces themselves. Return ONLY the OpenUI Lang source.
Example placeholder surface:
root = Stack([x_slot], "column", 12)
x_slot = SubSurface("x")
"""


def _replace_openui_placeholders(
    orchestrator_source: str,
    sub_surfaces: dict[str, str],
) -> str:
    """Deterministically replace SubSurface placeholder statements with sub-surfaces."""
    statements = _parse_openui(orchestrator_source)
    slot_pattern = re.compile(r'SubSurface\(\s*"([^"]+)"\s*\)')

    injected: list[tuple[str, str]] = []
    result: list[tuple[str, str]] = []
    slot_to_root: dict[str, str] = {}

    for name, expr in statements:
        slot_match = slot_pattern.match(expr)
        if slot_match:
            surface_id = slot_match.group(1)
            prefixed_statements, prefixed_root = _prefix_openui(
                sub_surfaces[surface_id], f"{surface_id}_"
            )
            injected.extend(prefixed_statements)
            slot_to_root[name] = prefixed_root
        else:
            result.append((name, expr))

    # Rewrite references to slot identifiers to the prefixed sub-surface roots.
    token = re.compile(r'"[^"]*"|\$?[A-Za-z_][\w]*')

    def rewrite(expression: str) -> str:
        def replace_token(match: re.Match) -> str:
            text = match.group(0)
            if text.startswith('"'):
                return text
            return slot_to_root.get(text, text)

        return token.sub(replace_token, expression)

    rewritten = [(name, rewrite(expr)) for name, expr in result]
    return _render_openui([*rewritten, *injected])


def dynamic_merge_openui_placeholder(sub_surfaces: dict[str, str]) -> str:
    """Dynamically merge OpenUI Lang sub-surfaces using the placeholder variant."""
    ids = ", ".join(sub_surfaces)
    prompt = _PLACEHOLDER_OPENUI_PROMPT.format(ids=ids)
    orchestrator_source = invoke(prompt)
    return _replace_openui_placeholders(orchestrator_source, sub_surfaces)


# A2UI dynamic merge -- full handoff variant

_HANDOFF_A2UI_PROMPT = """You compose a single user interface from the following sub-surfaces,
whose component identifiers have already been prefixed so that they do not collide.
You receive them in full:
{sub_surfaces}
Author one A2UI surface as a JSON object with exactly this shape, where the flat components
list holds a new component with id "root" that arranges the sub-surfaces plus every
sub-surface component:
{{"version": "v0.9", "updateComponents": {{"surfaceId": "purchase", "components": [ ... ]}}}}
You MUST include every given sub-surface component in the components list and reproduce it
UNCHANGED, including every "text", "value", "path" and "action", and reference its id from a
new "root" component. You MAY add your own layout and heading components and interleave the
sub-surfaces freely, using only these catalog components: {catalog}.
A heading is a "Text" component with a "variant" such as "h1". A "Card" wraps a single "child".
Do NOT rename ids and do NOT alter any data or action.
Respond with the raw JSON object only. No markdown code fences and no text before or after it.
"""


def _index_a2ui_components(components: list[dict]) -> dict[str, dict]:
    return {component["id"]: component for component in components}


def _validate_a2ui_handoff(
    merged: dict,
    prefixed_sub_surfaces: dict[str, dict],
) -> dict:
    """Validate a full handoff merge and return it, or raise on any violation."""
    merged_index = _index_a2ui_components(merged["updateComponents"]["components"])
    checked_fields = ("component", "text", "value", "action", "variant", "child", "children")

    for _, sub_dict in prefixed_sub_surfaces.items():
        for original in sub_dict["updateComponents"]["components"]:
            comp_id = original["id"]
            if comp_id not in merged_index:
                raise ValueError(f"merged surface is missing sub-surface component '{comp_id}'")
            produced = merged_index[comp_id]
            for field in checked_fields:
                if original.get(field) != produced.get(field):
                    raise ValueError(
                        f"component '{comp_id}' field '{field}' was altered by the model"
                    )
    return merged


def dynamic_merge_a2ui_handoff(sub_surfaces: dict[str, dict]) -> dict:
    """Dynamically merge A2UI sub-surfaces using the full handoff variant.

    The sub-surfaces are prefixed and handed to the model in full. The model authors
    the merged surface, the deterministic validation step confirms that every
    sub-surface component is present and that its data and actions were preserved.
    """
    prefixed: dict[str, dict] = {}
    for prefix, surface in sub_surfaces.items():
        sub_dict = copy.deepcopy(surface)
        sub_dict["updateComponents"]["components"] = _prefix_a2ui_components(
            sub_dict["updateComponents"]["components"], f"{prefix}_"
        )
        prefixed[prefix] = sub_dict

    handed_over = "\n".join(
        json.dumps(sub_dict["updateComponents"]["components"], indent=2)
        for sub_dict in prefixed.values()
    )
    prompt = _HANDOFF_A2UI_PROMPT.format(sub_surfaces=handed_over, catalog=A2UI_CATALOG)
    merged = json.loads(invoke(prompt))
    return _validate_a2ui_handoff(merged, prefixed)


# OpenUI dynamic merge -- full handoff variant

_HANDOFF_OPENUI_PROMPT = """You compose a single user interface from the following sub-surfaces,
whose identifiers and state variables have already been prefixed so that they do not collide.
You receive them in full:
{sub_surfaces}
Author one OpenUI Lang surface (one ``identifier = expression`` per line, rooted at a new
``root`` statement) that arranges the sub-surfaces. You MUST reproduce every existing
statement UNCHANGED, including state variables, Action expressions and data bindings, and
reference the existing sub-surface roots from your new root. You MAY add your own layout and
heading statements and reorder the sub-surfaces. Do NOT rename identifiers and do NOT alter
any data or action. Return ONLY the OpenUI Lang source.
"""


def _validate_openui_handoff(
    merged_source: str,
    prefixed_statements: list[tuple[str, str]],
) -> str:
    """Validate a full handoff OpenUI merge and return it, or raise on violation."""
    merged = dict(_parse_openui(merged_source))
    for name, expr in prefixed_statements:
        if name not in merged:
            raise ValueError(f"merged surface is missing sub-surface statement '{name}'")
        if merged[name] != expr:
            raise ValueError(f"statement '{name}' was altered by the model")
    return merged_source


def dynamic_merge_openui_handoff(sub_surfaces: dict[str, str]) -> str:
    """Dynamically merge OpenUI Lang sub-surfaces using the full handoff variant."""
    all_prefixed: list[tuple[str, str]] = []
    handed_blocks: list[str] = []
    for prefix, source in sub_surfaces.items():
        prefixed_statements, _ = _prefix_openui(source, f"{prefix}_")
        all_prefixed.extend(prefixed_statements)
        handed_blocks.append(_render_openui(prefixed_statements))

    prompt = _HANDOFF_OPENUI_PROMPT.format(sub_surfaces="\n".join(handed_blocks))
    merged_source = invoke(prompt)
    return _validate_openui_handoff(merged_source, all_prefixed)
