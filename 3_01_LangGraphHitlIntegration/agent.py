"""A minimal LangChain agent with a HITL-protected tool

The agent makes use of two mock tools:

- ``get_weather`` runs freely without any human approval
- ``send_email`` is wrapped by ``HumanInTheLoopMiddleware``
"""

import os

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain.tools import tool
from langchain_anthropic import ChatAnthropic


@tool
def get_weather(city: str) -> str:
    """Return the current weather for a city. Runs without approval."""
    return f"It is 22 degrees and sunny in {city}."


@tool
def send_email(to: str, subject: str, body: str) -> str:
    """Send an email. This tool is protected by human-in-the-loop approval."""
    return f"Email sent to {to} with subject '{subject}'."


def build_model() -> ChatAnthropic:
    """Build the chat model against Anthropic
    environment needs to define ``ANTHROPIC_BASE_URL`` and ``ANTHROPIC_AUTH_TOKEN``
    """
    return ChatAnthropic(
        model=os.environ.get("ANTHROPIC_DEFAULT_HAIKU_MODEL", "claude-haiku-latest"),
        base_url=os.environ["ANTHROPIC_BASE_URL"],
        api_key=os.environ["ANTHROPIC_AUTH_TOKEN"],
    )


def build_agent():
    """creates the agent"""
    hitl = HumanInTheLoopMiddleware(
        interrupt_on={
            "send_email": {
                "allowed_decisions": ["approve", "edit", "reject"],
                "description": "Please review this email before it is sent.",
            },
        },
    )
    
    return create_agent(
        model=build_model(),
        tools=[get_weather, send_email],
        middleware=[hitl],
    )

graph = build_agent()
