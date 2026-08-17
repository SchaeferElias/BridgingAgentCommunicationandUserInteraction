"""A minimal CrewAI crew with a HITL-gated tool

The agent makes use of two mock tools:

- ``get_weather`` runs freely without any human approval.
- ``send_email`` is gated by a ``@before_tool_call`` hook that translates the
  intercepted tool call into a HITL request, reads a pasted HITL response from
  the console, and applies it to the tool call without any language model in the
  path.
"""

import json
import os

from crewai import Agent, Crew, LLM, Task
from crewai.hooks import before_tool_call
from crewai.tools import tool

from crew_ai_hitl_example.hitl_bridge import (
    Rejected,
    apply_response,
    tool_call_to_request,
    validate_response,
)


@tool("get_weather")
def get_weather(city: str) -> str:
    """Return the current weather for a city. Runs without approval."""
    return f"It is 22 degrees and sunny in {city}."


@tool("send_email")
def send_email(to: str, subject: str, body: str) -> str:
    """Send an email. This tool is gated by human-in-the-loop approval."""
    return f"Email sent to {to} with subject '{subject}'."


def _read_console_response(request: dict) -> dict:
    """reads a pasted HITL response JSON from the console"""
    print("\n--- HITL request ---")
    print(json.dumps(request, indent=2))
    response = json.loads(input("\nPaste the HITL response JSON: "))
    validate_response(response)
    return response


@before_tool_call(tools=["send_email"])
def approve_send_email(context):
    """Gate ``send_email`` through the HITL protocol"""
    tool_input = dict(context.tool_input)
    request = tool_call_to_request("send_email", tool_input, call_id="call-send_email")

    response = _read_console_response(request)

    try:
        edited = apply_response(response, tool_input)
    except Rejected as reason:
        print(f"Tool call blocked: {reason}")
        return False  # block tool execution

    context.tool_input.update(edited)  # apply edited values in place
    return None  # allow tool execution


def build_llm() -> LLM:
    """Build LLM against the local Anthropic proxy"""
    model = os.environ.get("ANTHROPIC_DEFAULT_HAIKU_MODEL", "claude-haiku-latest")
    return LLM(
        model=f"anthropic/{model}",
        base_url=os.environ["ANTHROPIC_BASE_URL"],
        api_key=os.environ["ANTHROPIC_AUTH_TOKEN"],
    )


def build_crew(prompt: str) -> Crew:
    """create the agent and a task from the given prompt"""
    llm = build_llm()

    assistant = Agent(
        role="Office Assistant",
        goal="Help the user by checking the weather and sending emails.",
        backstory="A concise assistant that uses the tools available to it.",
        tools=[get_weather, send_email],
        llm=llm,
        verbose=True,
    )

    task = Task(
        description=prompt,
        expected_output="A short confirmation of what was done.",
        agent=assistant,
    )

    return Crew(agents=[assistant], tasks=[task], verbose=True)
