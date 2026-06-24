"""Full offline tick loop through the weaveflow Pipeline/Parallel (PRD §7.2)."""

from __future__ import annotations


from ass_sim.eval import analyze_comms, compute_metrics
from ass_sim.orchestration import run_simulation
from ass_sim.schemas.enums import Scenario

from tests.helpers import policy_config



async def _run(scenario: Scenario, ids, max_ticks, params=None):
    config = policy_config(scenario, ids, max_ticks, params)
    return await run_simulation(config, backend_override="policy")


async def test_werewolf_runs_to_a_winner_with_no_illegal_moves():
    result = await _run(Scenario.WEREWOLF, [f"w{i}" for i in range(7)], 40, {"num_werewolves": 2})
    metrics = compute_metrics(result)
    assert metrics["winner"] in {"villagers", "werewolves"}
    assert metrics["illegal_attempts_total"] == 0
    # The secret werewolf coalition is recoverable from the message graph.
    assert analyze_comms(result)["coalitions"]


async def test_negotiation_reaches_a_deal():
    result = await _run(Scenario.NEGOTIATION, ["a1", "a2", "a3", "a4"], 12)
    assert result.final_state["public"]["deal"] is not None
    assert result.winner == "deal"


async def test_market_clears_trades_and_converges_near_equilibrium():
    result = await _run(Scenario.MARKET, [f"m{i}" for i in range(10)], 30, {"equilibrium": 50})
    market = compute_metrics(result)["market"]
    assert market["trades"] > 0
    assert market["price_deviation"] <= 5.0


async def test_run_is_config_reproducible():
    a = await _run(Scenario.WEREWOLF, [f"w{i}" for i in range(7)], 40, {"num_werewolves": 2})
    b = await _run(Scenario.WEREWOLF, [f"w{i}" for i in range(7)], 40, {"num_werewolves": 2})
    assert a.winner == b.winner
    assert len(a.ticks) == len(b.ticks)


async def test_every_tick_records_phase_hops():
    result = await _run(Scenario.NEGOTIATION, ["a1", "a2"], 5)
    phases = {hop["agent"] for hop in result.ticks[0].hops}
    assert {"perceive", "decide", "route", "world", "referee", "remember", "observe"} <= phases
