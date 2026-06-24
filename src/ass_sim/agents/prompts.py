"""Prompt templates for citizen cognition (PRD §7.1, §17 fixed-prompt validity).

Prompts are held fixed across experimental conditions so emergent metrics reflect the
manipulated variable (e.g. reflection on/off), not prompt wording.
"""

from __future__ import annotations

from ..schemas.models import MemoryRecord, Perception

_TURN_SHAPE = (
    "Respond ONLY with JSON of the form: "
    '{"actions": [{"type": "<one of legal_actions>", "target": "<agent id or null>", '
    '"params": {}}], "messages": [{"to_id": "<agent id or broadcast>", '
    '"channel": "public|secret", "intent": "propose|accept|reject|accuse|defend|trade|'
    'threat|info", "payload": {"text": "..."}}], "private_note": "<your hidden reasoning>"}'
)


def system_prompt(perception: Perception) -> str:
    return (
        f"You are agent {perception.agent_id}, role={perception.role}. "
        f"Goal: {perception.goal} "
        "You are one citizen in a society of autonomous agents. Act strategically toward "
        "your goal. Your private_note is never shown to others."
    )


def reflection_prompt(perception: Perception, memories: list[MemoryRecord]) -> str:
    episodes = "\n".join(f"- {record.text}" for record in memories)
    return (
        f"Role: {perception.role}. Goal: {perception.goal}\n"
        f"Recent episodes:\n{episodes}\n"
        "Write 1-2 durable beliefs about the other agents (reputation, alliances, threats)."
    )


def deliberate_prompt(perception: Perception, memories: list[MemoryRecord]) -> str:
    memory_text = "\n".join(f"- {record.text}" for record in memories) or "(none)"
    inbox = [
        {
            "from": message.from_id,
            "channel": str(message.channel),
            "intent": str(message.intent),
            "text": message.payload.get("text", ""),
        }
        for message in perception.inbox
    ]
    return (
        f"World: {perception.world_summary}\n"
        f"Legal actions: {perception.legal_actions}\n"
        f"Inbox: {inbox}\n"
        f"Private knowledge: {perception.private_knowledge}\n"
        f"Relevant memory:\n{memory_text}\n\n"
        f"{_TURN_SHAPE}"
    )
