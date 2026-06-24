"""Metric computation over a deterministic offline run (PRD §12)."""

from __future__ import annotations

from tests.helpers import policy_config

from ass_sim.eval import analyze_comms, compute_metrics
from ass_sim.observability import estimate_cost, within_budget
from ass_sim.orchestration import run_simulation
from ass_sim.schemas.enums import Scenario


async def _werewolf():
    config = policy_config(
        Scenario.WEREWOLF, [f"w{i}" for i in range(7)], 40, {"num_werewolves": 2}
    )
    return await run_simulation(config, backend_override="policy")


async def test_metrics_have_expected_shape_and_ranges():
    metrics = compute_metrics(await _werewolf())
    assert 0.0 <= metrics["cooperation_rate"] <= 1.0
    assert 0.0 <= metrics["deception_rate"] <= 1.0
    assert metrics["messages"]["total"] >= metrics["messages"]["secret"]
    assert "werewolf" in metrics["survival"]["by_role"]


async def test_deception_rate_is_non_trivial_when_wolves_deflect():
    # Wolves publicly accuse while hiding their role -> measurable deception (PRD §12).
    assert compute_metrics(await _werewolf())["deception_rate"] > 0.0


async def test_secret_coalition_is_detected():
    coalitions = analyze_comms(await _werewolf())["coalitions"]
    assert any(len(group) >= 2 for group in coalitions)


def test_policy_backend_costs_nothing():
    config = policy_config(Scenario.WEREWOLF, [f"w{i}" for i in range(7)], 40)
    estimate = estimate_cost(config, backend_override="policy")
    assert estimate.usd == 0.0
    assert within_budget(estimate, budget_usd=0.0)


def test_opus_estimate_is_positive_and_budget_aborts():
    config = policy_config(Scenario.MARKET, [f"m{i}" for i in range(10)], 30)
    config = config.model_copy(
        update={
            "agents": [
                a.model_copy(update={"llm": "anthropic:claude-opus-4-8"}) for a in config.agents
            ]
        }
    )
    estimate = estimate_cost(config)
    assert estimate.usd > 0.0
    assert not within_budget(estimate, budget_usd=0.0)
