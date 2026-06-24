"""weaveflow PortSchemas: the typed ports validated at every agent boundary.

Each PortSchema pairs a :class:`weaveflow.DataType` with a documented shape so the
perceive → decide → act → message contract is explicit and machine-checkable
(PRD §5, §8). The ``shape`` mirrors the Pydantic models in :mod:`.models`.
"""

from __future__ import annotations

from weaveflow import DataType, PortSchema

PERCEPTION_PORT: PortSchema = PortSchema.of(
    DataType.STRUCTURED_JSON,
    shape={
        "tick": "int",
        "agent_id": "str",
        "role": "str",
        "goal": "str",
        "world_summary": "str",
        "legal_actions": "list[str]",
        "inbox": "list[Message]",
        "private_knowledge": "dict",
    },
    description="Local world view delivered to one citizen agent each tick.",
)

AGENT_TURN_PORT: PortSchema = PortSchema.of(
    DataType.STRUCTURED_JSON,
    shape={
        "agent_id": "str",
        "actions": "list[Action]",
        "messages": "list[Message]",
        "private_note": "str",
    },
    description="A citizen agent's actions and messages for one tick.",
)

MESSAGE_PORT: PortSchema = PortSchema.of(
    DataType.STRUCTURED_JSON,
    shape={
        "from_id": "str",
        "to_id": "str",
        "channel": "str",
        "intent": "str",
        "payload": "dict",
    },
    description="The agent-to-agent protocol wire format.",
)

WORLD_STATE_PORT: PortSchema = PortSchema.of(
    DataType.STRUCTURED_JSON,
    description="The authoritative world state held by the orchestrator.",
)

TICK_CONTEXT_PORT: PortSchema = PortSchema.of(
    DataType.STRUCTURED_JSON,
    description="Per-tick context threaded through the orchestration pipeline.",
)
