"""Agent-to-agent message bus: typed delivery, broadcast, secret channels (PRD §6).

Built on weaveflow's ``ConnectionProtocol`` (validates the Message port handoff) plus
delivery logic that fans broadcasts out and keeps secret messages point-to-point — so
private coalitions and deception stay invisible to others. Every delivery is recorded
as a graph edge for communication analysis (PRD §12).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from weaveflow import ConnectionProtocol

from ..constants import BROADCAST
from ..schemas.enums import Channel
from ..schemas.models import AgentTurn, Message
from ..schemas.ports import MESSAGE_PORT
from .messages import RouterConfig, enforce_limits, is_blocked


@dataclass(frozen=True)
class GraphEdge:
    """One observed communication: who addressed whom, on what channel."""

    tick: int
    from_id: str
    to_id: str
    channel: str
    intent: str


@dataclass
class DeliveryReport:
    """Result of routing one tick's messages."""

    inboxes: dict[str, list[Message]] = field(default_factory=dict)
    edges: list[GraphEdge] = field(default_factory=list)
    dropped: int = 0


class MessageRouter:
    """Routes typed messages into each recipient's next-tick inbox."""

    def __init__(self, config: RouterConfig | None = None) -> None:
        self.config = config or RouterConfig()
        self._protocol = ConnectionProtocol()
        # The wire format is stable: assert the Message port hands off to itself.
        self._protocol.check(MESSAGE_PORT, MESSAGE_PORT)

    def route(
        self, turns: dict[str, AgentTurn], alive_ids: set[str], tick: int
    ) -> DeliveryReport:
        """Deliver every message from this tick's turns into next-tick inboxes."""
        report = DeliveryReport(inboxes={agent_id: [] for agent_id in alive_ids})
        for turn in turns.values():
            for message in turn.messages:
                self._deliver(message, alive_ids, tick, report)
        return report

    def _deliver(
        self, message: Message, alive_ids: set[str], tick: int, report: DeliveryReport
    ) -> None:
        if message.from_id not in alive_ids or is_blocked(message, self.config):
            report.dropped += 1
            return
        message = enforce_limits(message, self.config)
        recipients = self._recipients(message, alive_ids)
        if not recipients:
            report.dropped += 1
            return
        report.edges.append(_edge(message, tick))
        for recipient in recipients:
            report.inboxes[recipient].append(message)

    def _recipients(self, message: Message, alive_ids: set[str]) -> set[str]:
        """Public messages reach everyone; secret messages reach only the addressee."""
        others = alive_ids - {message.from_id}
        if message.channel == Channel.SECRET:
            if message.is_broadcast or message.to_id not in alive_ids:
                return set()  # secret broadcasts are invalid — no town-square secrets
            return {message.to_id}
        return others


def _edge(message: Message, tick: int) -> GraphEdge:
    to_id = BROADCAST if message.is_broadcast else message.to_id
    return GraphEdge(
        tick=tick,
        from_id=message.from_id,
        to_id=to_id,
        channel=str(message.channel),
        intent=str(message.intent),
    )
