"""Metrics sink — write a run's metrics and comms analysis to ``runs/<run_id>/`` (PRD §12).

Exposes both a plain function and a weaveflow ``from_callable`` bridge so the collector
can sit in a graph (the read-only Observer) or be called directly by the CLI.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from weaveflow import BaseAgent, DataType, from_callable

from ..orchestration.runner import SimulationResult
from .comms_graph import analyze_comms
from .metrics import compute_metrics

_RUNS_DIR = "runs"


def collect(result: SimulationResult, *, runs_dir: str | Path = _RUNS_DIR) -> dict[str, Any]:
    """Compute metrics + comms analysis and write them under ``runs/<run_id>/``."""
    metrics = compute_metrics(result)
    comms = analyze_comms(result)
    out_dir = Path(runs_dir) / result.run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(out_dir / "metrics.json", metrics)
    _write_json(out_dir / "comms.json", comms)
    return {"metrics": metrics, "comms": comms, "dir": str(out_dir)}


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")


def collector_bridge(result: SimulationResult, *, runs_dir: str | Path = _RUNS_DIR) -> BaseAgent:
    """Wrap the collector as a read-only weaveflow agent (cannot mutate world state)."""
    return from_callable(
        lambda _value: collect(result, runs_dir=runs_dir),
        name="observer_collector",
        input=DataType.STRUCTURED_JSON,
        output=DataType.STRUCTURED_JSON,
        tags=("observer", "read_only"),
    )
