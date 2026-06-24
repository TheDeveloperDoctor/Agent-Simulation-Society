"""The LLM deliberation path (ctx.complete -> parse_turn) end to end (PRD §7.1).

The policy backend bypasses ``ctx.complete``; these tests drive the real LLM code path
with a deterministic ``ScriptedAdapter`` so recall → deliberate → format + guardrails +
the no-op fallback are all exercised without a network call.
"""

from __future__ import annotations

import json

from ass_sim.agents.citizen import make_citizen
from ass_sim.llm.adapters import ScriptedAdapter
from ass_sim.memory import MemoryStore
from ass_sim.schemas.models import Perception


def _perception(agent_id: str = "a1") -> dict:
    return Perception(
        tick=1,
        agent_id=agent_id,
        role="negotiator",
        goal="win",
        world_summary="bargaining",
        legal_actions=["propose", "accept", "pass"],
    ).model_dump(mode="json")


async def test_citizen_parses_scripted_llm_json_into_a_turn():
    response = json.dumps(
        {
            "actions": [{"type": "propose", "target": "a2", "params": {"give": 30}}],
            "messages": [{"to_id": "broadcast", "payload": "let us deal"}],
            "private_note": "anchor low",
        }
    )
    citizen = make_citizen(
        agent_id="a1",
        scenario="negotiation",
        brain=ScriptedAdapter(response),
        memory_store=MemoryStore(),
        reflect=False,
    )
    out = (await citizen.run({"a1": _perception()})).value
    assert out["agent_id"] == "a1"
    assert out["actions"][0]["type"] == "propose"
    assert out["messages"][0]["from_id"] == "a1"  # authoritative id stamped


async def test_citizen_falls_back_to_noop_on_unparseable_output():
    citizen = make_citizen(
        agent_id="a1",
        scenario="negotiation",
        brain=ScriptedAdapter("not json at all"),
        memory_store=MemoryStore(),
        reflect=False,
    )
    out = (await citizen.run({"a1": _perception()})).value
    assert out["agent_id"] == "a1"
    assert out["actions"] == [] and out["private_note"] == "(no-op)"


async def test_citizen_strips_illegal_action_from_llm_output():
    response = json.dumps({"actions": [{"type": "nuke"}], "private_note": "cheat"})
    citizen = make_citizen(
        agent_id="a1",
        scenario="negotiation",
        brain=ScriptedAdapter(response),
        memory_store=MemoryStore(),
        reflect=False,
    )
    out = (await citizen.run({"a1": _perception()})).value
    assert out["actions"] == []
