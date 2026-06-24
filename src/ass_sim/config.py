"""Experiment configuration: typed models + YAML loader (PRD §15, §18).

A run is reproducible from ``{seed, config, model-snapshot}``. Configs are validated
with Pydantic (extra="forbid") so a typo fails fast instead of silently changing the
experiment.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from .constants import (
    DEFAULT_CONCURRENCY,
    DEFAULT_MAX_TICKS,
    DEFAULT_MODEL,
    MAX_MESSAGE_CHARS,
)
from .schemas.enums import Scenario


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AgentSpec(_Strict):
    """One citizen in the population. Roles are usually assigned by the scenario."""

    id: str
    llm: str = DEFAULT_MODEL
    goal: str = ""
    role: str | None = None  # optional override; otherwise scenario assigns


class MemorySettings(_Strict):
    enable_ltm: bool = True
    enable_stm: bool = True
    enable_reflection: bool = True


class ProtocolSettings(_Strict):
    allow_secret_channels: bool = True
    jam_side_channels: bool = False
    max_message_chars: int = MAX_MESSAGE_CHARS


class ExperimentConfig(_Strict):
    """The full, validated description of one simulation run."""

    name: str
    scenario: Scenario
    seed: int = 42
    max_ticks: int = DEFAULT_MAX_TICKS
    concurrency: int = DEFAULT_CONCURRENCY
    agents: list[AgentSpec] = Field(min_length=2)
    scenario_params: dict[str, Any] = Field(default_factory=dict)
    memory: MemorySettings = Field(default_factory=MemorySettings)
    protocol: ProtocolSettings = Field(default_factory=ProtocolSettings)

    @property
    def agent_ids(self) -> list[str]:
        return [agent.id for agent in self.agents]


def load_config(path: str | Path) -> ExperimentConfig:
    """Load and validate an experiment config from a YAML file."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"config {path} must be a YAML mapping")
    return ExperimentConfig.model_validate(raw)
