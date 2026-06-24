"""Shared, importable test helpers (kept separate from conftest fixtures)."""

from __future__ import annotations

from ass_sim.config import AgentSpec, ExperimentConfig
from ass_sim.schemas.enums import Scenario


def specs(ids: list[str], llm: str = "policy") -> list[AgentSpec]:
    return [AgentSpec(id=i, llm=llm) for i in ids]


def policy_config(
    scenario: Scenario, ids: list[str], max_ticks: int, params: dict | None = None
) -> ExperimentConfig:
    return ExperimentConfig(
        name=f"test-{scenario.value}",
        scenario=scenario,
        agents=specs(ids),
        max_ticks=max_ticks,
        scenario_params=params or {},
    )
