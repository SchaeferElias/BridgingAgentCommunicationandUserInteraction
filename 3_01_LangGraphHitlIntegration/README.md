# LangGraph HITL Integration

Shows how a native LangGraph human-in-the-loop interrupt is translated into the
unified HITL protocol and back. A LangGraph agent guards its `send_email` tool
with `HumanInTheLoopMiddleware`; when the agent calls it, the graph pauses and
surfaces an `action_request`. The bridge translates that into a schema-validated
HITL request, and a HITL response back into a LangGraph `approve` / `edit` /
`reject` decision.

The agent is served with the LangGraph CLI (`langgraph dev`), which exposes the
standard LangGraph Platform API.

## Files

- `agent.py` — the LangGraph agent, its two tools (`get_weather`, `send_email`),
  and the `HumanInTheLoopMiddleware` that guards `send_email`.
- `hitl_bridge.py` — the deterministic, LLM-free translation core between the
  LangGraph `action_request`/`decision` and the HITL request/response.
- `hitl_client.py` — drives the live interrupt/resume flow through the bridge.
- `langgraph.json` — CLI config pointing at `agent.py:graph`.
- `request.schema.json`, `response.schema.json` — copies of the HITL
  protocol schemas.

## Setup

```bash
python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt
```

`.env` must contain the proxy credentials:

```
ANTHROPIC_BASE_URL=...
ANTHROPIC_AUTH_TOKEN=...
ANTHROPIC_DEFAULT_HAIKU_MODEL=claude-haiku-latest
```

## Run

```bash
./.venv/bin/langgraph dev --no-browser        # terminal A: serves the graph on :2024
./.venv/bin/python hitl_client.py              # terminal B: runs the interrupt/resume flow
```

The client sends the prompt, the agent calls `send_email` and pauses, the
interrupt is translated into a HITL request, a HITL response is read from the
console (`approve` / `edit` / `reject`), and the graph is resumed with
the matching decision.
