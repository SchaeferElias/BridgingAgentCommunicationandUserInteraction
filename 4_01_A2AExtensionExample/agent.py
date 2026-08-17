"""An A2A agent that demonstrates the HITL protocol extension.

The agent is a deterministic, LLM-free demonstrator of the HITL A2A extension.
It reads a keyword from the incoming message to choose one of three HITL cases,
and the ``callerType`` declared in the message metadata to choose how the task
state is handled:

  - "notify"  -> a pure notification (empty interactions, no response expected).
  - "input"   -> a request that asks the user to supply a value.
  - "approve" -> a request that asks the user to approve, edit, or reject an
                 operation.

  - a human caller  -> the task transitions to ``TASK_STATE_INPUT_REQUIRED`` and
                       the request is on the status message of that transition.
  - a system caller -> the task stays in ``TASK_STATE_WORKING``, is annotated as
                       awaiting human input, and the request is emitted on a
                       separate agent message.

When a follow-up message carries a HITL response as a DataPart, the agent
validates it against the response schema, correlates it to the pending request
through the task identifier, and completes the task.
"""

from google.protobuf.json_format import MessageToDict, ParseDict
from google.protobuf.struct_pb2 import Value

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import Part, Task, TaskState, TaskStatus

from hitl_a2a import (
    EXTENSION_URI,
    HITL_MIME_TYPE,
    build_hitl_request,
    validate_response,
)

PENDING: dict[str, dict] = {}


def _hitl_data_part(payload: dict) -> Part:
    """wraps a HITL payload in an A2A data Part tagged with the HITL media type"""
    value = Value()
    ParseDict(payload, value)
    return Part(data=value, media_type=HITL_MIME_TYPE, metadata={})


def _caller_type(context: RequestContext) -> str:
    """reads the callerType from the message metadata under the extension URI"""
    message = context.message
    if message is None or not message.HasField("metadata"):
        return "human"
    metadata = MessageToDict(message.metadata)
    declaration = metadata.get(EXTENSION_URI) or {}
    caller = declaration.get("callerType", "human")
    return caller if caller in ("human", "system") else "human"


def _incoming_hitl_response(context: RequestContext) -> dict | None:
    """returns the HITL response payload if the incoming message carries one"""
    message = context.message
    if message is None:
        return None
    for part in message.parts:
        if part.WhichOneof("content") == "data" and part.media_type == HITL_MIME_TYPE:
            payload = MessageToDict(part.data)
            if "interaction" in payload:
                return payload
    return None


def _select_case(text: str) -> str:
    """maps a keyword in the incoming text to one of the three HITL cases"""
    lowered = (text or "").lower()
    for case in ("notify", "input", "approve"):
        if case in lowered:
            return case
    return "approve"


class HitlAgentExecutor(AgentExecutor):
    """Emits HITL requests over the A2A extension and consumes their responses."""

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        updater = TaskUpdater(event_queue, context.task_id, context.context_id)

        # a follow-up message carrying a HITL response resolves the pending request
        response = _incoming_hitl_response(context)
        if response is not None:
            await self._handle_response(updater, response)
            return

        # otherwise the incoming message opens a new HITL interaction
        case = _select_case(context.get_user_input())
        request = build_hitl_request(case, context.task_id, context.context_id)
        part = _hitl_data_part(request)

        # the first event on the queue must be the Task itself, before any status update
        if context.current_task is None:
            await event_queue.enqueue_event(
                Task(
                    id=context.task_id,
                    context_id=context.context_id,
                    status=TaskStatus(state=TaskState.TASK_STATE_SUBMITTED),
                )
            )

        if not request.get("interactions"):
            # pure notification: no response expected, so the task is completed at once
            await updater.complete(
                message=updater.new_agent_message(
                    [part], metadata={"extensions": [EXTENSION_URI]}
                )
            )
            return

        PENDING[context.task_id] = request
        caller = _caller_type(context)
        if caller == "human":
            # the request is on the status message of the input_required transition
            message = updater.new_agent_message([part], metadata={"extensions": [EXTENSION_URI]})
            await updater.requires_input(message=message)
        else:
            # system caller, the task keeps working, request travels on a separate message
            await updater.update_status(
                TaskState.TASK_STATE_WORKING,
                message=updater.new_agent_message([part], metadata={"extensions": [EXTENSION_URI]}),
                metadata={EXTENSION_URI: {"awaitingHumanInput": True}},
            )

    async def _handle_response(self, updater: TaskUpdater, response: dict) -> None:
        """validates a HITL response and completes the corresponding task"""
        validate_response(response)
        interaction = response.get("interaction")
        PENDING.pop(updater.task_id, None)
        confirmation = _hitl_data_part(
            {"id": response.get("id"), "acknowledged": interaction}
        )
        await updater.complete(
            message=updater.new_agent_message(
                [confirmation], metadata={"extensions": [EXTENSION_URI]}
            )
        )

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        """not applicable to this demonstrator"""
        return None
