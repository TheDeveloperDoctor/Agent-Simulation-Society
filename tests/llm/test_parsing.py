"""Robust parsing of messy LLM output into a validated AgentTurn (PRD §13)."""

from __future__ import annotations

import pytest

from ass_sim.agents import parse_turn


def test_extracts_json_from_code_fence_and_prose():
    text = 'Sure!\n```json\n{"actions": [{"type": "vote", "target": "a2"}]}\n```\nDone.'
    turn = parse_turn(text, agent_id="a1", legal_actions=["vote"])
    assert turn.agent_id == "a1"
    assert turn.actions[0].type == "vote"


def test_overrides_model_self_id_with_authoritative_id():
    text = '{"agent_id": "IMPOSTOR", "actions": []}'
    turn = parse_turn(text, agent_id="a1", legal_actions=["vote"])
    assert turn.agent_id == "a1"


def test_strips_out_of_vocabulary_actions():
    text = '{"actions": [{"type": "nuke"}, {"type": "vote", "target": "a2"}]}'
    turn = parse_turn(text, agent_id="a1", legal_actions=["vote"])
    assert [a.type for a in turn.actions] == ["vote"]


def test_normalises_bare_string_message_payload():
    text = '{"actions": [], "messages": [{"to_id": "broadcast", "payload": "hi"}]}'
    turn = parse_turn(text, agent_id="a1", legal_actions=[])
    assert turn.messages[0].payload == {"text": "hi"}
    assert turn.messages[0].from_id == "a1"


def test_raises_when_no_json_present():
    with pytest.raises(ValueError):
        parse_turn("no json here", agent_id="a1", legal_actions=[])
