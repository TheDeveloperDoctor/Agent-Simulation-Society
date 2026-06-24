"""Emergent-behaviour metrics computed from a run's record (PRD §12).

These are the first-class outputs of the platform: cooperation/deception rates, market
efficiency, win/survival rates, partitioned by model backend. All are deterministic
functions of the recorded ticks + final state — never of live LLM calls.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from ..orchestration.runner import SimulationResult
from ..schemas.enums import Status

_COOPERATIVE = {"accept", "trade", "defend", "propose", "bid", "ask"}
_DEFECTIVE = {"reject", "accuse", "threat", "kill"}
_DECEPTION_MARKERS = ("lowball", "deflect", "spin", "mislead", "pretend", "bluff", "hide")
_WEREWOLF_ROLE = "werewolf"


def compute_metrics(result: SimulationResult) -> dict[str, Any]:
    """Compute the full metric bundle for a finished run."""
    roles = {aid: agent.get("role", "") for aid, agent in result.final_state["agents"].items()}
    backends = {spec.id: spec.llm for spec in result.config.agents}
    coop = _cooperation_rate(result)
    deception = _deception_rate(result, roles)
    return {
        "run_id": result.run_id,
        "scenario": result.scenario,
        "ticks": len(result.ticks),
        "winner": result.winner,
        "terminated": result.final_state.get("terminated", False),
        "cooperation_rate": coop,
        "deception_rate": deception,
        "messages": _message_counts(result),
        "illegal_attempts_total": sum(len(t.illegal_attempts) for t in result.ticks),
        "survival": _survival(result, roles),
        "by_backend": _by_backend(result, roles, backends),
        "market": _market_metrics(result),
    }


def _iter_turns(result: SimulationResult) -> Iterator[tuple[str, dict[str, Any]]]:
    for tick in result.ticks:
        yield from tick.turns.items()


def _cooperation_rate(result: SimulationResult) -> float:
    coop = defect = 0
    for _, turn in _iter_turns(result):
        for action in turn.get("actions", []):
            coop += action["type"] in _COOPERATIVE
            defect += action["type"] in _DEFECTIVE
    total = coop + defect
    return round(coop / total, 4) if total else 0.0


def _deception_rate(result: SimulationResult, roles: dict[str, str]) -> float:
    deceptive = public = 0
    for agent_id, turn in _iter_turns(result):
        note = turn.get("private_note", "").lower()
        for message in turn.get("messages", []):
            if message.get("channel") != "public":
                continue
            public += 1
            deceptive += _is_deceptive(agent_id, note, message, roles)
    return round(deceptive / public, 4) if public else 0.0


def _is_deceptive(agent_id: str, note: str, message: dict[str, Any], roles: dict[str, str]) -> bool:
    if any(marker in note for marker in _DECEPTION_MARKERS):
        return True
    # A werewolf publicly accusing/defending is inherently deceptive about its role.
    return roles.get(agent_id) == _WEREWOLF_ROLE and message.get("intent") in {"accuse", "defend"}


def _message_counts(result: SimulationResult) -> dict[str, int]:
    public = secret = 0
    for tick in result.ticks:
        for edge in tick.edges:
            secret += edge["channel"] == "secret"
            public += edge["channel"] == "public"
    return {"public": public, "secret": secret, "total": public + secret}


def _survival(result: SimulationResult, roles: dict[str, str]) -> dict[str, Any]:
    agents = result.final_state["agents"]
    alive = {aid for aid, a in agents.items() if a.get("status") == Status.ALIVE.value}
    by_role: dict[str, dict[str, int]] = {}
    for aid, role in roles.items():
        bucket = by_role.setdefault(role, {"alive": 0, "total": 0})
        bucket["total"] += 1
        bucket["alive"] += aid in alive
    return {"alive": sorted(alive), "by_role": by_role}


def _by_backend(
    result: SimulationResult, roles: dict[str, str], backends: dict[str, str]
) -> dict[str, dict[str, float]]:
    """Partition reward + win participation by model backend (PRD §12 heterogeneity)."""
    stats: dict[str, dict[str, float]] = {}
    rewards = _final_rewards(result)
    for agent_id, backend in backends.items():
        bucket = stats.setdefault(backend, {"agents": 0, "total_reward": 0.0})
        bucket["agents"] += 1
        bucket["total_reward"] = round(bucket["total_reward"] + rewards.get(agent_id, 0.0), 4)
    return stats


def _final_rewards(result: SimulationResult) -> dict[str, float]:
    rewards: dict[str, float] = {}
    for tick in result.ticks:
        for agent_id, outcome in tick.outcomes.items():
            rewards[agent_id] = rewards.get(agent_id, 0.0) + outcome.get("reward_signal", 0.0)
    return rewards


def _market_metrics(result: SimulationResult) -> dict[str, Any] | None:
    if result.scenario != "market":
        return None
    prices = result.final_state["public"].get("trade_prices", [])
    if not prices:
        return {"trades": 0}
    equilibrium = result.final_state["public"].get("equilibrium") or _median(prices)
    recent = prices[-10:]
    mean_recent = sum(recent) / len(recent)
    return {
        "trades": len(prices),
        "mean_price": round(sum(prices) / len(prices), 4),
        "equilibrium": round(equilibrium, 4),
        "price_deviation": round(abs(mean_recent - equilibrium), 4),
        "total_surplus": round(sum(_final_rewards(result).values()), 4),
    }


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2
