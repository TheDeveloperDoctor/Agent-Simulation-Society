"""Token & cost accounting and pre-flight estimation (PRD §14).

Token cost scales as ``N agents x ticks x (recall + reflect + deliberate)``. Before a
sweep we estimate ``N x ticks x avg_tokens x price`` per backend and surface it so a run
can be aborted if it would blow a budget. Prices are coarse (``constants``), for budgeting
only — not billing-accurate.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..config import ExperimentConfig
from ..constants import (
    DEFAULT_PRICE_PER_MTOK_INPUT,
    DEFAULT_PRICE_PER_MTOK_OUTPUT,
    PRICE_PER_MTOK_INPUT,
    PRICE_PER_MTOK_OUTPUT,
)
from ..llm.adapters import POLICY_BACKEND

_MTOK = 1_000_000
# Per-agent, per-tick token heuristics (recall + gated reflect + deliberate prompt/output).
_INPUT_TOKENS_PER_TICK = 900
_OUTPUT_TOKENS_PER_TICK = 250


@dataclass(frozen=True)
class CostEstimate:
    """A pre-flight cost projection for one run."""

    input_tokens: int
    output_tokens: int
    usd: float
    by_backend: dict[str, float]

    def as_dict(self) -> dict[str, object]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "usd": round(self.usd, 4),
            "by_backend": {k: round(v, 4) for k, v in self.by_backend.items()},
        }


def estimate_cost(config: ExperimentConfig, *, backend_override: str | None = None) -> CostEstimate:
    """Project token usage and USD cost for *config* (pre-flight, never bills)."""
    ticks = config.max_ticks
    in_tokens = out_tokens = 0
    by_backend: dict[str, float] = {}
    for spec in config.agents:
        backend = backend_override or spec.llm
        agent_in = _INPUT_TOKENS_PER_TICK * ticks
        agent_out = _OUTPUT_TOKENS_PER_TICK * ticks
        in_tokens += agent_in
        out_tokens += agent_out
        usd = _price(backend, agent_in, agent_out)
        by_backend[backend] = round(by_backend.get(backend, 0.0) + usd, 6)
    return CostEstimate(in_tokens, out_tokens, sum(by_backend.values()), by_backend)


def _price(backend: str, input_tokens: int, output_tokens: int) -> float:
    if backend == POLICY_BACKEND:
        return 0.0
    in_rate = PRICE_PER_MTOK_INPUT.get(backend, DEFAULT_PRICE_PER_MTOK_INPUT)
    out_rate = PRICE_PER_MTOK_OUTPUT.get(backend, DEFAULT_PRICE_PER_MTOK_OUTPUT)
    return input_tokens / _MTOK * in_rate + output_tokens / _MTOK * out_rate


def within_budget(estimate: CostEstimate, budget_usd: float | None) -> bool:
    """Return True if the projected cost is within *budget_usd* (None = unbounded)."""
    return budget_usd is None or estimate.usd <= budget_usd
