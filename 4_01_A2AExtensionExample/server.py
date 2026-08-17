"""A2A server entry point"""

from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes.agent_card_routes import create_agent_card_routes
from a2a.server.routes.jsonrpc_routes import create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentExtension, AgentSkill
from a2a.utils.constants import DEFAULT_RPC_URL
from starlette.applications import Starlette

from agent import HitlAgentExecutor
from hitl_a2a import hitl_extension_declaration


def build_agent_card() -> AgentCard:
    """builds agent card"""
    declaration = hitl_extension_declaration()
    hitl_extension = AgentExtension(
        uri=declaration["uri"],
        description=declaration["description"],
        required=declaration["required"],
        params=declaration["params"],
    )
    return AgentCard(
        name="HITL Extension Agent",
        description="An A2A agent that demonstrates the HITL protocol extension.",
        version="0.1.0",
        capabilities=AgentCapabilities(streaming=False, extensions=[hitl_extension]),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[
            AgentSkill(
                id="hitl",
                name="Human-in-the-loop",
                description="Raises a HITL request as a notification, an input request, or an approval request.",
                tags=["hitl", "demo"],
                examples=["notify me", "input needed", "approve the payment run"],
            ),
        ],
    )


def build_app() -> Starlette:
    """builds the Starlette app"""
    card = build_agent_card()
    handler = DefaultRequestHandler(
        agent_executor=HitlAgentExecutor(),
        task_store=InMemoryTaskStore(),
        agent_card=card,
    )
    routes = [
        *create_agent_card_routes(card),
        *create_jsonrpc_routes(handler, DEFAULT_RPC_URL),
    ]
    return Starlette(routes=routes)


app = build_app()
