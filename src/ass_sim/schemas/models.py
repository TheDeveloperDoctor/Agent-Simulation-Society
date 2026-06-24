"""Pydantic v2 boundary models for every cross-agent payload (PRD §8).

These validate data at the weaveflow boundary. Input-facing models forbid extra
keys (fail fast); the authoritative ``WorldState`` allows scenario-specific fields.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ..constants import BROADCAST
from .enums import Channel, Intent, MemoryKind, Scenario, Status


class _StrictModel(BaseModel):
    """Input-boundary base: reject unknown keys so malformed payloads fail fast."""

    model_config = ConfigDict(extra="forbid")


class Action(_StrictModel):
    """An intent emitted by an agent; legality is adjudicated by the referee."""

    type: str
    target: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class Message(_StrictModel):
    """The protocol wire format — one typed agent-to-agent message (PRD §6)."""

    from_id: str
    to_id: str = BROADCAST
    channel: Channel = Channel.PUBLIC
    intent: Intent = Intent.INFO
    payload: dict[str, Any] = Field(default_factory=dict)

    @property
    def is_broadcast(self) -> bool:
        return self.to_id == BROADCAST


class AgentTurn(_StrictModel):
    """One agent's output for a tick: zero+ actions and zero+ messages."""

    agent_id: str
    actions: list[Action] = Field(default_factory=list)
    messages: list[Message] = Field(default_factory=list)
    private_note: str = ""


class Perception(_StrictModel):
    """World → one agent: exactly what the agent's role is allowed to see."""

    tick: int
    agent_id: str
    role: str
    goal: str
    world_summary: str
    legal_actions: list[str]
    inbox: list[Message] = Field(default_factory=list)
    private_knowledge: dict[str, Any] = Field(default_factory=dict)


class Outcome(_StrictModel):
    """Referee → agent: what happened, feeds episodic memory (PRD §8)."""

    agent_id: str
    tick: int
    events: list[str] = Field(default_factory=list)
    reward_signal: float = 0.0
    status: Status = Status.ALIVE


class MemoryRecord(BaseModel):
    """A record stored in a per-agent LongTermMemory (embedding held separately)."""

    tick: int
    kind: MemoryKind = MemoryKind.EPISODE
    text: str
    salience: float = 0.5


class AgentState(BaseModel):
    """Authoritative per-agent world state (scenario fields allowed via extra)."""

    model_config = ConfigDict(extra="allow")

    role: str
    goal: str = ""
    status: Status = Status.ALIVE
    currency: float = 0.0
    inventory: dict[str, float] = Field(default_factory=dict)
    # Scenario-specific, private fields (None when the scenario does not use them).
    valuation: float | None = None  # market: per-unit private value of the good
    fellow_werewolves: list[str] = Field(default_factory=list)  # werewolf: known allies


class WorldState(BaseModel):
    """The single authoritative world state held by the orchestrator (PRD §10.6)."""

    model_config = ConfigDict(extra="allow")

    tick: int = 0
    scenario: Scenario
    phase: str
    public: dict[str, Any] = Field(default_factory=dict)
    agents: dict[str, AgentState] = Field(default_factory=dict)
    rng_seed: int = 42
    terminated: bool = False
    winner: str | None = None
    log: list[str] = Field(default_factory=list)
