#!/usr/bin/env python3
"""Drives the live LangGraph HITL flow through the HITL protocol.

Wraps the interrupt/resume flow of a running ``langgraph dev`` server with the
bridge. It sends a prompt that triggers the guarded ``send_email`` tool,
translates the resulting interrupt into a HITL request, reads a HITL response
from the console, and resumes the graph with the corresponding decision.
"""

import json
import sys
import urllib.request

from hitl_bridge import action_request_to_hitl, hitl_to_decision, validate_response

BASE_URL = "http://127.0.0.1:2024"
ASSISTANT_ID = "hitl_agent"


def _post(path: str, body: dict) -> dict:
    """posts a JSON body to the LangGraph server and returns the parsed reply"""
    data = json.dumps(body).encode()
    req = urllib.request.Request(
        f"{BASE_URL}{path}", data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def _read_console_response(request: dict) -> dict:
    """reads a pasted HITL response JSON from the console"""
    print("\n--- HITL request ---")
    print(json.dumps(request, indent=2))
    response = json.loads(input("\nPaste the HITL response JSON: "))
    validate_response(response)
    return response


def main() -> int:
    prompt = input("Prompt: ")

    thread = _post("/threads", {})
    thread_id = thread["thread_id"]

    invoke = _post(
        f"/threads/{thread_id}/runs/wait",
        {
            "assistant_id": ASSISTANT_ID,
            "input": {"messages": [{"role": "user", "content": prompt}]},
        },
    )

    interrupts = invoke.get("__interrupt__") or []
    if not interrupts:
        print("No interrupt was raised")
        return 1

    action_request = interrupts[0]["value"]["action_requests"][0]
    request = action_request_to_hitl(action_request, request_id=f"req-{thread_id[:8]}")
    response = _read_console_response(request)
    decision = hitl_to_decision(response, action_request)

    resumed = _post(
        f"/threads/{thread_id}/runs/wait",
        {"assistant_id": ASSISTANT_ID, "command": {"resume": {"decisions": [decision]}}},
    )
    print("\n--- resumed run ---")
    print(json.dumps(resumed.get("messages", resumed), indent=2)[:2000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
