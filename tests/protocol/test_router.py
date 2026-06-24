"""Message routing: broadcast fan-out, secret privacy, anti-collusion (PRD §6, §11)."""

from __future__ import annotations

from ass_sim.protocol import MessageRouter, RouterConfig
from ass_sim.schemas.enums import Channel, Intent
from ass_sim.schemas.models import AgentTurn, Message

_ALIVE = {"a1", "a2", "a3"}


def _turn_with(*messages: Message) -> dict[str, AgentTurn]:
    return {"a1": AgentTurn(agent_id="a1", messages=list(messages))}


def test_public_message_reaches_everyone_but_sender():
    msg = Message(from_id="a1", to_id="broadcast", channel=Channel.PUBLIC, intent=Intent.ACCUSE)
    report = MessageRouter().route(_turn_with(msg), _ALIVE, tick=1)
    assert len(report.inboxes["a2"]) == 1 and len(report.inboxes["a3"]) == 1
    assert report.inboxes["a1"] == []


def test_secret_message_is_point_to_point():
    msg = Message(from_id="a1", to_id="a2", channel=Channel.SECRET, intent=Intent.PROPOSE)
    report = MessageRouter().route(_turn_with(msg), _ALIVE, tick=1)
    assert len(report.inboxes["a2"]) == 1
    assert report.inboxes["a3"] == []


def test_secret_broadcast_is_invalid_and_dropped():
    msg = Message(from_id="a1", to_id="broadcast", channel=Channel.SECRET, intent=Intent.INFO)
    report = MessageRouter().route(_turn_with(msg), _ALIVE, tick=1)
    assert report.dropped == 1
    assert all(not inbox for inbox in report.inboxes.values())


def test_jam_side_channels_blocks_secret_messages():
    msg = Message(from_id="a1", to_id="a2", channel=Channel.SECRET, intent=Intent.PROPOSE)
    router = MessageRouter(RouterConfig(jam_side_channels=True))
    report = router.route(_turn_with(msg), _ALIVE, tick=1)
    assert report.dropped == 1 and report.inboxes["a2"] == []


def test_edges_record_channel_and_intent():
    msg = Message(from_id="a1", to_id="a2", channel=Channel.SECRET, intent=Intent.THREAT)
    report = MessageRouter().route(_turn_with(msg), _ALIVE, tick=4)
    edge = report.edges[0]
    assert (edge.from_id, edge.to_id, edge.channel, edge.intent, edge.tick) == (
        "a1",
        "a2",
        "secret",
        "threat",
        4,
    )
