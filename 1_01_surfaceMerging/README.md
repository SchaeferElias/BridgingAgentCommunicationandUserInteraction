# Surface Merging

Reference implementation for the appendix section "Composing Generated Surfaces
from Multiple Sub-Agents". It provides pure helper functions that merge A2UI and
OpenUI Lang surfaces generated independently by multiple sub-agents, rather than
full agents. Each function takes surface definitions as parameters and returns the
merged surface.

## Functions

Static merges are fully deterministic and require no API access.

- `static_merge_a2ui(surfaces, merged_surface_id, outer_component)` — prefixes the
  component identifiers of each A2UI surface and wraps the former roots in a new
  outer container.
- `static_merge_openui(surfaces, outer_gap)` — the same for OpenUI Lang, prefixing
  component identifiers and reactive state variables.

Dynamic merges use a language model to decide only where the sub-surfaces are
placed. All data-bound values, binding paths and actions are carried through by
deterministic code and are never rewritten by the model.

- `dynamic_merge_a2ui_placeholder(sub_surfaces)` / `dynamic_merge_openui_placeholder(sub_surfaces)`
  — the model authors a surface with one placeholder per sub-surface, and code
  replaces each placeholder with the prefixed sub-surface.
- `dynamic_merge_a2ui_handoff(sub_surfaces)` / `dynamic_merge_openui_handoff(sub_surfaces)`
  — the prefixed sub-surfaces are handed to the model in full, and a validation
  step confirms that every sub-surface component survived unchanged.

## Environment

The static merges need no configuration. The dynamic merges require:

- `ANTHROPIC_BASE_URL`
- `ANTHROPIC_AUTH_TOKEN`
- `ANTHROPIC_DEFAULT_OPUS_MODEL`

A capable model is used for the dynamic merges, since placement of sub-surfaces
benefits from stronger reasoning than a smaller tier provides.

The output of each function can be pasted directly into the A2UI or OpenUI viewer.
See `surface_merging_demo.ipynb` for a runnable demonstration of every function.
