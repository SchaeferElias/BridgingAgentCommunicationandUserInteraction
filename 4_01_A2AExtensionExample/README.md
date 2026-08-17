# A2A HITL Extension Example

A runnable deterministic A2A agent that demonstrates the **HITL protocol as an A2A extension**.

The agent exposes:

- an **Agent Card** at `/.well-known/agent-card.json` whose
  `capabilities.extensions` array declares the HITL extension, and
- a **JSON-RPC** endpoint at `/` handling the `SendMessage` method.

It demonstrates the two dimensions of the binding. A keyword in the incoming
message selects one of three HITL cases, and the `callerType` declared in the
message metadata selects how the task state is handled.

| Message keyword | HITL case | Behaviour |
|---|---|---|
| `notify`  | notification | empty `interactions`, no response expected, task completed at once |
| `input`   | input request | asks the user to supply a value |
| `approve` | approval request | asks the user to approve, edit, or reject an operation |

| `callerType` | Task state |
|---|---|
| `human` (default) | `TASK_STATE_INPUT_REQUIRED`, request on the status message |
| `system` | `TASK_STATE_WORKING` with an `awaitingHumanInput` annotation, request on a separate message |

For the input and approval cases, a follow-up message carrying a HITL response
as a `DataPart` completes the task.

## Files

- `agent.py` — the `HitlAgentExecutor` that raises HITL requests over the
  extension and consumes their responses.
- `server.py` — builds the a2a server
- `hitl_a2a.py` — a2a agent itself, builds the HITL request payload for
  each case and validates payloads against the request and response schemas.
- `request.schema.json`, `response.schema.json` — copies of the HITL protocol
  schemas, kept alongside the example so it is self-contained.
- `bruno/` — a Bruno collection covering the two caller types and the three cases.

## Setup

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

## Run the server

```bash
./.venv/bin/uvicorn server:app --host 127.0.0.1 --port 8000
```

The server listens on `http://127.0.0.1:8000`.

## Calling the agent

Fetch the agent card:

```bash
curl http://127.0.0.1:8000/.well-known/agent-card.json
```

Raise an approval request as a human caller:

```bash
curl -X POST http://127.0.0.1:8000/ \
  -H 'Content-Type: application/json' \
  -H 'A2A-Version: 1.0' \
  -d '{
    "jsonrpc": "2.0",
    "id": "1",
    "method": "SendMessage",
    "params": {
      "message": {
        "messageId": "msg-1",
        "role": "ROLE_USER",
        "parts": [ { "text": "approve the payment run" } ],
        "metadata": {
          "https://example.org/a2a/extensions/hitl/v1": { "callerType": "human" }
        }
      }
    }
  }'
```

The response is a task in `TASK_STATE_INPUT_REQUIRED` whose status message
carries the HITL request as a `DataPart` with the media type
`application/a2a-hitl+json`. Sending a HITL response back on a further message
that references the same `taskId` completes the task.

## Bruno

Open the `bruno/` folder as a collection, select the `Local` environment, and
run the requests in order. Requests 2 to 7 cover the two caller types across the
notification, input, and approval cases. Request 4 or 7 stores the pending task
identifiers, after which request 8 sends a HITL response back and completes the
task.
