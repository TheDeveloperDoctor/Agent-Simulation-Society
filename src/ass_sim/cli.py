"""Command-line entry point (PRD §16 M7).

``ass-sim run <config>`` runs a simulation, writes the trace + metrics, and prints a
summary. ``ass-sim estimate <config>`` surfaces a pre-flight cost projection. The
``--backend policy`` flag forces the fully-offline deterministic backend.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import Any

from weaveflow import Logger

from .config import ExperimentConfig, load_config
from .eval.collector import collect
from .llm.adapters import POLICY_BACKEND, required_env_var
from .observability.cost import estimate_cost, within_budget
from .observability.tracing import write_trace
from .orchestration.runner import SimulationResult, run_simulation


def main(argv: list[str] | None = None) -> int:
    """Parse args and dispatch a subcommand. Returns a process exit code."""
    _load_dotenv()
    args = _parser().parse_args(argv)
    _configure_logging(getattr(args, "verbose", False))
    if args.command == "run":
        return _run(args)
    if args.command == "estimate":
        return _estimate(args)
    _parser().print_help()
    return 1


def _load_dotenv(path: str = ".env") -> None:
    """Load ``KEY=VALUE`` pairs from a local .env into the environment (no override)."""
    file = Path(path)
    if not file.exists():
        return
    for raw in file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _configure_logging(verbose: bool) -> None:
    """Suppress debug/info hop logs by default; --verbose (or NODE_ENV) restores them."""
    env = (
        "development"
        if verbose or os.getenv("NODE_ENV", "").lower() == "development"
        else "production"
    )
    Logger.instance().configure(env=env)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ass-sim", description="Agent Simulation Society")
    parser.add_argument("--verbose", action="store_true", help="emit debug/info phase logs")
    sub = parser.add_subparsers(dest="command")
    run = sub.add_parser("run", help="run a simulation from a config")
    run.add_argument("config")
    run.add_argument("--backend", default=None, help="force a backend, e.g. 'policy'")
    run.add_argument("--seed", type=int, default=None)
    run.add_argument("--max-ticks", type=int, default=None)
    run.add_argument("--budget", type=float, default=None, help="abort if est. USD exceeds this")
    run.add_argument("--run-id", default=None)
    est = sub.add_parser("estimate", help="pre-flight token/cost estimate")
    est.add_argument("config")
    est.add_argument("--backend", default=None)
    return parser


def _load(args: argparse.Namespace) -> ExperimentConfig:
    config = load_config(args.config)
    overrides: dict[str, Any] = {}
    if getattr(args, "seed", None) is not None:
        overrides["seed"] = args.seed
    if getattr(args, "max_ticks", None) is not None:
        overrides["max_ticks"] = args.max_ticks
    return config.model_copy(update=overrides) if overrides else config


def _estimate(args: argparse.Namespace) -> int:
    config = _load(args)
    estimate = estimate_cost(config, backend_override=args.backend)
    print(
        f"Estimate for '{config.name}' ({config.scenario}, N={len(config.agents)}, "
        f"ticks={config.max_ticks}):"
    )
    print(f"  input≈{estimate.input_tokens:,} tok, output≈{estimate.output_tokens:,} tok")
    print(f"  est. cost: ${estimate.usd:.4f}")
    for backend, usd in estimate.by_backend.items():
        print(f"    {backend}: ${usd:.4f}")
    return 0


def _missing_keys(config: ExperimentConfig, backend_override: str | None) -> set[str]:
    """Return the unset API-key env vars required by the selected backend(s)."""
    backends = {backend_override} if backend_override else {spec.llm for spec in config.agents}
    return {
        var
        for backend in backends
        if backend and (var := required_env_var(backend)) and not os.getenv(var)
    }


def _run(args: argparse.Namespace) -> int:
    config = _load(args)
    missing = _missing_keys(config, args.backend)
    if missing:
        joined = ", ".join(sorted(missing))
        print(
            f"ABORT: missing API key(s): {joined}. Set them (e.g. in a local .env) or run "
            f"offline with --backend {POLICY_BACKEND} (or `make dry-run`).",
            file=sys.stderr,
        )
        return 2
    estimate = estimate_cost(config, backend_override=args.backend)
    if not within_budget(estimate, args.budget):
        print(
            f"ABORT: estimated ${estimate.usd:.4f} exceeds budget ${args.budget:.4f}",
            file=sys.stderr,
        )
        return 2
    result = asyncio.run(run_simulation(config, backend_override=args.backend, run_id=args.run_id))
    report = collect(result)
    write_trace(result)
    _print_summary(result, report["metrics"], report["dir"])
    return 0


def _print_summary(result: SimulationResult, metrics: dict[str, Any], out_dir: str) -> None:
    print(f"\n=== {result.run_id} ({result.scenario}) ===")
    print(f"  ticks: {metrics['ticks']}  winner: {metrics['winner']}")
    coop, decep = metrics["cooperation_rate"], metrics["deception_rate"]
    print(f"  cooperation_rate: {coop}  deception_rate: {decep}")
    print(
        f"  messages: {metrics['messages']}  illegal_attempts: {metrics['illegal_attempts_total']}"
    )
    if metrics.get("market"):
        print(f"  market: {metrics['market']}")
    print(f"  artifacts: {out_dir}/  (metrics.json, comms.json, trace.jsonl)")


if __name__ == "__main__":
    raise SystemExit(main())
