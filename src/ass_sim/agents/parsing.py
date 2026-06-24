"""Robust parsing of LLM free-text into a validated AgentTurn (PRD §13).

LLMs wrap JSON in prose or code fences; we extract the JSON object, validate it against
the AgentTurn schema, normalise message payloads, and defensively strip out-of-vocabulary
actions (the referee is still authoritative). Malformed output raises so the caller can
retry once or fall back to a no-op turn.
"""

from __future__ import annotations

import json
from typing import Any

from ..protocol.messages import normalize_payload
from ..schemas.models import AgentTurn


def parse_turn(text: str, *, agent_id: str, legal_actions: list[str]) -> AgentTurn:
    """Parse and validate an AgentTurn from raw model text."""
    data = _extract_json_object(text)
    data["agent_id"] = agent_id  # authoritative; never trust the model's self-id
    data.setdefault("actions", [])
    data.setdefault("messages", [])
    _normalize_messages(data, agent_id)
    turn = AgentTurn.model_validate(data)
    legal = set(legal_actions)
    kept = [action for action in turn.actions if action.type in legal]
    return turn.model_copy(update={"actions": kept})


def _extract_json_object(text: str) -> dict[str, Any]:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found in model output")
    parsed = json.loads(text[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("model output JSON is not an object")
    return parsed


def _normalize_messages(data: dict[str, Any], agent_id: str) -> None:
    messages = data.get("messages") or []
    for message in messages:
        if isinstance(message, dict):
            message.setdefault("from_id", agent_id)
            message["payload"] = normalize_payload(message.get("payload"))
    data["messages"] = messages
