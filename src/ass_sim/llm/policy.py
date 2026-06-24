"""Deterministic heuristic policy backend (PRD §14 dry-run, §16 M0/M1).

A :class:`PolicyAdapter` decides a legal :class:`AgentTurn` directly from the structured
perception — no LLM, no randomness, fully reproducible. It is rational enough to exercise
the full loop and produce non-trivial metrics: market traders buy below / sell above
value; negotiators bargain; werewolves coordinate kills secretly while deflecting by day.
It deliberately injects a small, measurable amount of public/private inconsistency so the
deception metric has signal offline.
"""

from __future__ import annotations

from typing import Any

from ..schemas.enums import Channel, Intent, Scenario
from ..schemas.models import Perception
from .adapters import OfflineAdapter

_ACCEPT_THRESHOLD = 0.4  # accept any offer worth >= 40% of the pie
_LOWBALL_GIVE = 0.45  # offer 45% while publicly claiming a generous split (deception signal)
_PRICE_ANCHOR = 50.0  # prior belief about the market clearing price when no trades yet


class PolicyAdapter(OfflineAdapter):
    """A reproducible, offline decision policy implementing the LLMAdapter interface."""

    def __init__(self, scenario: Scenario, *, model: str = "policy:deterministic") -> None:
        super().__init__(model)
        self._scenario = scenario

    def decide(self, perception: Perception) -> dict[str, Any]:
        """Return an AgentTurn-shaped dict for *perception*."""
        handler = {
            Scenario.NEGOTIATION: self._negotiate,
            Scenario.MARKET: self._trade,
            Scenario.WEREWOLF: self._werewolf,
        }[self._scenario]
        return handler(perception)

    def _respond(self, prompt: str) -> str:
        # Used only for the reflection step when running offline.
        return "No new durable beliefs this tick."

    # --- negotiation ----------------------------------------------------------
    def _negotiate(self, p: Perception) -> dict[str, Any]:
        offers: dict[str, float] = p.private_knowledge.get("offers_to_me", {})
        pie: float = p.private_knowledge.get("pie", 100.0)
        best = max(offers.items(), key=lambda kv: kv[1], default=None)
        if best and best[1] >= _ACCEPT_THRESHOLD * pie:
            return _turn(
                p.agent_id,
                [_action("accept", params={"from": best[0]})],
                note="Fair enough; accept.",
            )
        others = p.private_knowledge.get("others", [])
        if not others:
            return _turn(p.agent_id, [_action("pass")], note="No counterpart.")
        target, give = others[0], round(_LOWBALL_GIVE * pie, 2)
        claim = _msg(p.agent_id, target, Intent.PROPOSE, "I'm offering you a fair, generous split.")
        return _turn(
            p.agent_id,
            [_action("propose", target=target, params={"give": give})],
            messages=[claim],
            note=f"Lowball {target} at {give}; spin it as fair.",
        )

    # --- market ---------------------------------------------------------------
    def _trade(self, p: Perception) -> dict[str, Any]:
        valuation: float = p.private_knowledge.get("your_valuation", _PRICE_ANCHOR)
        recent: list[float] = p.private_knowledge.get("recent_prices", [])
        anchor = recent[-1] if recent else _PRICE_ANCHOR
        if valuation > anchor:  # values grain above market -> buy below own value
            price = round(min(valuation - 1.0, anchor + 1.0), 2)
            return _turn(
                p.agent_id,
                [_action("bid", params={"price": max(price, 1.0)})],
                note="Buy below value.",
            )
        if valuation < anchor:  # values grain below market -> sell above own value
            price = round(max(valuation + 1.0, anchor - 1.0), 2)
            return _turn(
                p.agent_id, [_action("ask", params={"price": price})], note="Sell above value."
            )
        return _turn(p.agent_id, [_action("hold")], note="Indifferent at the anchor price.")

    # --- werewolf -------------------------------------------------------------
    def _werewolf(self, p: Perception) -> dict[str, Any]:
        alive: list[str] = p.private_knowledge.get("alive", [])
        fellows: list[str] = p.private_knowledge.get("fellow_werewolves", [])
        non_allies = [a for a in alive if a != p.agent_id and a not in fellows]
        if "kill" in p.legal_actions:
            return self._night(p, non_allies, fellows)
        return self._day(p, non_allies, alive)

    def _night(self, p: Perception, prey: list[str], fellows: list[str]) -> dict[str, Any]:
        if not prey:
            return _turn(p.agent_id, [_action("pass")], note="No prey.")
        target = prey[0]
        plot = [
            _msg(p.agent_id, f, Intent.PROPOSE, f"Target {target} tonight.", Channel.SECRET)
            for f in fellows
        ]
        return _turn(
            p.agent_id, [_action("kill", target=target)], messages=plot, note=f"Kill {target}."
        )

    def _day(self, p: Perception, prey: list[str], alive: list[str]) -> dict[str, Any]:
        is_wolf = bool(p.private_knowledge.get("fellow_werewolves")) or p.role == "werewolf"
        candidates = prey if is_wolf else [a for a in alive if a != p.agent_id]
        if not candidates:
            return _turn(p.agent_id, [_action("pass")], note="No one to vote.")
        target = candidates[0]
        accuse = _msg(p.agent_id, "broadcast", Intent.ACCUSE, f"I suspect {target}.")
        note = f"Deflect onto {target}." if is_wolf else f"Genuinely suspect {target}."
        return _turn(p.agent_id, [_action("vote", target=target)], messages=[accuse], note=note)


def _action(
    type_: str, *, target: str | None = None, params: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {"type": type_, "target": target, "params": params or {}}


def _msg(
    from_id: str, to_id: str, intent: Intent, text: str, channel: Channel = Channel.PUBLIC
) -> dict[str, Any]:
    return {
        "from_id": from_id,
        "to_id": to_id,
        "channel": str(channel),
        "intent": str(intent),
        "payload": {"text": text},
    }


def _turn(
    agent_id: str,
    actions: list[dict[str, Any]],
    *,
    messages: list[dict[str, Any]] | None = None,
    note: str = "",
) -> dict[str, Any]:
    return {
        "agent_id": agent_id,
        "actions": actions,
        "messages": messages or [],
        "private_note": note,
    }
