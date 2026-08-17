# OpenUI Viewer

A single self-contained HTML file that renders an OpenUI Lang document once, so a
pasted interface can be inspected visually.

## Usage

Open `index.html` in any browser. No build step and no dependencies.

1. Paste an OpenUI Lang document into the left pane.
2. Click **Render**.
3. The interface appears on the right.

## Accepted input

An OpenUI Lang document as emitted by `../5_02_hitl_openui_converter/hitl_to_openui.py`:
one `id = Expression` assignment per line, forming an adjacency list rooted at a
`root = ...` statement, with reactive `$state` declarations at the top.

Inputs are two-way bound to their `$state` variable, so edits update a shared
state object. A `Button` whose `Action` contains `@ToAssistant` logs the
interaction and the live `$state` snapshot to the browser console on click,
mirroring how a host would intercept the message.

## Rendered catalogue

The viewer renders the components the converter emits: the containers `Stack`,
`Form`, and `FormControl`, and the leaf components `TextContent`, `Label`,
`Input`, `TextArea`, `Select`, `RadioGroup`, `CheckBoxGroup`, `SwitchGroup`,
`Slider`, `DatePicker`, `Button`, and `Buttons`. Any other component type is
shown as a labelled placeholder rather than being rendered, since implementing
the full library is out of scope.

## User interaction

Inputs are two-way bound to their `$state` variable. Editing a field writes the
new value into a shared state object, so any later interaction reports the live
values.

When an `Action` containing `@ToAssistant` is triggered, the viewer:

1. Reads the `@ToAssistant` message argument from the action.
2. Takes a snapshot of the live `$state` object, which reflects all edits made in
   the rendered fields.
3. Logs `[OpenUI @ToAssistant] <message> <state-snapshot>` to the browser
   console, mirroring how a host would intercept the message.

The interaction is only logged. It is not sent back to an agent.

## Scope

The viewer renders a document once and is read-only with respect to the agent.
It does not evaluate `Query` or `Mutation` data expressions and does not stream
incremental updates.
