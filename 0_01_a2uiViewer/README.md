# A2UI Viewer

A single self-contained HTML file that renders an A2UI (v0.9) message once, so a
pasted surface can be inspected visually.

## Usage

Open `index.html` in any browser. No build step and no dependencies.

1. Paste an A2UI message into the left pane.
2. Click **Render**.
3. The surface appears on the right.

## Accepted input

- A single `updateComponents` message object.
- A full v0.9 stream, given either as a JSON array of messages or as
  newline-delimited JSON, mixing `createSurface`, `updateComponents`, and
  `updateDataModel`.

Data bindings of the form `{"path": "/pointer"}` are resolved against the data
model supplied through `updateDataModel`, so bound values are shown in the
rendered fields.

## Rendered catalogue

The viewer renders the basic A2UI catalogue: the containers `Column`, `Row`, and
`List`, and the leaf components `Text`, `Icon`, `TextField`, `CheckBox`,
`ChoicePicker`, `DateTimeInput`, `Slider`, and `Button`. Any other component type
is shown as a labelled placeholder rather than being rendered, since implementing
the full catalogue is out of scope.

## Action events

Some components carry an `action.event` that fires on user interaction. When such
an event is triggered, the viewer:

1. Reads the component's `action.event` (its `name` and `context`).
2. Resolves the context recursively, replacing every `{"path": "/pointer"}`
   binding with the current live value from the data model. Edits made in the
   rendered fields are written back into the data model first, so the resolved
   context reflects the latest values.
3. Logs `[A2UI event] <event.name> <resolved-context>` to the browser console.

The event is only logged. It is not sent back to an agent.

## Scope

The viewer renders a surface once and is read-only. It does not stream
incremental updates after the initial render, and it does not emit action
events back to an agent when a button is pressed.
