# CrewAI HITL Integration

Shows how a native CrewAI `@before_tool_call` hook is translated into the unified
HITL protocol and back. A CrewAI agent guards its `send_email` tool with the hook;
when the agent calls it, the hook intercepts the call, translates it into a
schema-validated HITL request, reads a HITL response from the console, and applies
that response to the tool call before it executes.

## Files

- `pyproject.toml` — project metadata; `crewai run` kicks off `main.run()`.
- `src/crew_ai_hitl_example/crew.py` — the agent, its two tools (`get_weather`,
  `send_email`), and the `@before_tool_call` hook that gates `send_email`.
- `src/crew_ai_hitl_example/hitl_bridge.py` — the deterministic, LLM-free
  translation core between the intercepted tool call and the HITL request/response.
- `src/crew_ai_hitl_example/main.py` — `run()` entry point; reads the prompt.
- `request.schema.json`, `response.schema.json` — copies of the HITL protocol
  schemas.

## HITL gate

`send_email` is wrapped by `@before_tool_call(tools=["send_email"])`
`get_weather` tool has no hook and always runs.

## Setup

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -e ".[anthropic]"
```

`.env` must contain the proxy credentials:

```
ANTHROPIC_BASE_URL=...
ANTHROPIC_AUTH_TOKEN=...
ANTHROPIC_DEFAULT_HAIKU_MODEL=claude-haiku-latest
```

## Run

```bash
export VIRTUAL_ENV="$PWD/.venv"
set -a; . ./.env; set +a
./.venv/bin/crewai run
```

Enter a prompt (e.g. asking to email someone). When the agent reaches
`send_email` the run pauses and prints the HITL request as JSON. Paste a HITL
response referencing the same `id`:

```json
{ "id": "call-send_email", "interaction": "approve" }
```
```json
{ "id": "call-send_email", "interaction": "edit", "args": [ { "name": "subject", "value": "Lunch tomorrow" } ] }
```
```json
{ "id": "call-send_email", "interaction": "reject" }
```