"""Citizen agent — the autonomous population under study (PRD §6a, §7.1).

A weaveflow ``@agent`` whose handler runs recall → reflect → deliberate → format each
tick. Memory is private per agent (resolved from the shared store by id). The handler
never raises: any internal failure degrades to a safe no-op turn so one agent's failure
never stalls the tick (PRD §13). Guardrails validate I/O shape and log failures.
"""

from __future__ import annotations

from typing import Any

from weaveflow import AgentContext, BaseAgent, DataType, Guardrails, LLMAdapter, agent

from ..constants import RECALL_K, REFLECTION_INTERVAL
from ..llm.policy import PolicyAdapter
from ..memory.registry import AgentMemory, MemoryStore
from ..schemas.enums import MemoryKind
from ..schemas.models import AgentTurn, MemoryRecord, Perception
from .parsing import parse_turn
from .prompts import deliberate_prompt, reflection_prompt, system_prompt

_BELIEF_SALIENCE = 0.9


def make_citizen(
    *,
    agent_id: str,
    scenario: str,
    brain: LLMAdapter,
    memory_store: MemoryStore,
    reflect: bool = True,
) -> BaseAgent:
    """Build a citizen agent bound to its private memory and backend."""
    memory = memory_store.register(agent_id)

    @agent(
        name=f"citizen_{agent_id}",
        input=DataType.STRUCTURED_JSON,  # the perceptions bundle
        output=DataType.STRUCTURED_JSON,  # an AgentTurn
        tags=["citizen", scenario],
        llm=brain,
        guardrails=_citizen_guardrails(agent_id),
    )
    async def citizen(ctx: AgentContext) -> dict[str, Any]:
        try:
            perception = _select_perception(ctx.input.value, agent_id)
            return await _act(ctx, perception, brain, memory, reflect)
        except Exception as exc:  # never let one agent's failure stall the whole tick
            ctx.logger.error("citizen failed; emitting no-op", agent=agent_id, error=str(exc))
            return _noop_turn(agent_id)

    return citizen


async def _act(
    ctx: AgentContext,
    perception: Perception,
    brain: LLMAdapter,
    memory: AgentMemory,
    reflect: bool,
) -> dict[str, Any]:
    memories = _recall(memory, perception)
    if reflect:
        await _reflect(ctx, memory, perception, memories)
    turn = await _deliberate(ctx, brain, perception, memories)
    if memory.stm is not None:
        memory.stm.add(turn.private_note)
    return turn.model_dump()


def _select_perception(bundle: Any, agent_id: str) -> Perception:
    if not isinstance(bundle, dict) or agent_id not in bundle:
        raise ValueError(f"no perception for {agent_id}")
    return Perception.model_validate(bundle[agent_id])


def _recall(memory: AgentMemory, perception: Perception) -> list[MemoryRecord]:
    if memory.ltm is None:
        return []
    cue = f"{perception.world_summary} | inbox={[m.intent for m in perception.inbox]}"
    return memory.ltm.recall(cue, current_tick=perception.tick, k=RECALL_K)


async def _reflect(
    ctx: AgentContext,
    memory: AgentMemory,
    perception: Perception,
    memories: list[MemoryRecord],
) -> None:
    gated = perception.tick % REFLECTION_INTERVAL == 0
    if memory.ltm is None or not gated or not memories:
        return
    belief = await ctx.complete(reflection_prompt(perception, memories))
    memory.ltm.add(
        f"BELIEF (tick {perception.tick}): {belief}",
        tick=perception.tick,
        kind=MemoryKind.BELIEF,
        salience=_BELIEF_SALIENCE,
    )


async def _deliberate(
    ctx: AgentContext, brain: LLMAdapter, perception: Perception, memories: list[MemoryRecord]
) -> AgentTurn:
    if isinstance(brain, PolicyAdapter):
        data = brain.decide(perception)
        return AgentTurn.model_validate(data)
    return await _deliberate_llm(ctx, perception, memories)


async def _deliberate_llm(
    ctx: AgentContext, perception: Perception, memories: list[MemoryRecord]
) -> AgentTurn:
    system = system_prompt(perception)
    prompt = deliberate_prompt(perception, memories)
    text = await ctx.complete(prompt, system=system)
    try:
        return parse_turn(
            text, agent_id=perception.agent_id, legal_actions=perception.legal_actions
        )
    except Exception:
        retry = await ctx.complete(prompt + "\n\nReturn STRICT JSON only.", system=system)
        return parse_turn(
            retry, agent_id=perception.agent_id, legal_actions=perception.legal_actions
        )


def _noop_turn(agent_id: str) -> dict[str, Any]:
    return AgentTurn(
        agent_id=agent_id, actions=[], messages=[], private_note="(no-op)"
    ).model_dump()


def _citizen_guardrails(agent_id: str) -> Guardrails:
    guardrails = Guardrails()
    guardrails.post(_validate_turn_shape)
    guardrails.on_error(lambda error: None)  # handler already degrades to no-op; logged there
    return guardrails


def _validate_turn_shape(payload: Any) -> Any:
    """Post guardrail: confirm the output is a well-formed AgentTurn (PRD §11)."""
    AgentTurn.model_validate(payload.value)
    return payload
