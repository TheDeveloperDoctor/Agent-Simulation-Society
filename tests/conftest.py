"""Shared fixtures for the test suite."""

from __future__ import annotations

import random

import pytest

from ass_sim.schemas.enums import Scenario
from ass_sim.world import Referee, get_scenario

from tests.helpers import specs


@pytest.fixture
def rng() -> random.Random:
    return random.Random(123)


@pytest.fixture
def market_world():
    scenario = get_scenario(Scenario.MARKET)
    state = scenario.initial_state(specs([f"m{i}" for i in range(4)]), seed=2, params={})
    return scenario, Referee(scenario), state
