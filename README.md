# Agent Simulation Society (ASS-Sim)

A multi-agent sandbox where **N autonomous LLM "citizen" agents** — each with goals,
private episodic memory, and a shared rule-governed environment — interact tick by
tick so researchers can **measure emergent** strategy, cooperation, and deception.

Built **entirely on [weaveflow](https://pypi.org/project/weaveflow/)** (no LangChain).
See [`PRD.md`](./PRD.md) for the full product spec.

## Why weaveflow

| Capability | weaveflow primitive |
|---|---|
| Typed perceive → decide → act contract | `PortSchema` + `DataType.STRUCTURED_JSON` |
| Step the whole population each tick | `Parallel([citizen_1..N])` inside a `Pipeline` |
| Per-agent episodic + working memory | `LongTermMemory` (vector) + `ShortTermMemory` |
| Agent-to-agent protocol | `ConnectionProtocol` + `Router` + transforms |
| Game-rule enforcement | `Guardrails` (pre / post / on_error) |
| Heterogeneous backends | provider strings (`anthropic:…`, `openai:…`, …) |
| Instrumented runs | `LocalRunner().simulate(...) → trace.hops` |

## Architecture (one tick)

```
perceive → decide [Parallel(citizens)] → route → world → referee → remember → observe
```

The orchestrator holds the single authoritative `WorldState`. Agents only emit
*intents*; the referee is the source of truth. Memory is **private per agent** — that
isolation is the research instrument (PRD §10).

## Quickstart

Requires [`uv`](https://docs.astral.sh/uv/) for env/dependency management.

```bash
make install                 # uv sync: venv + package + dev tooling
make dry-run                 # fully offline, deterministic policy backend (no API key)
make run CONFIG=configs/werewolf_7.yaml   # uses anthropic:claude-opus-4-8 (needs ANTHROPIC_API_KEY)
make estimate CONFIG=configs/market_10.yaml   # pre-flight token/cost estimate
```

Anything `make` does, you can run directly with `uv run` (e.g. `uv run python -m ass_sim
run configs/market_10.yaml --backend policy`). Set API keys via env vars only (see
`.env.example`). `--backend policy` runs the full loop offline with a deterministic
heuristic policy — ideal for CI and mechanics iteration.

## Scenarios

| Config | Scenario | N |
|---|---|---|
| `configs/negotiation_4.yaml` | bilateral/multilateral negotiation | 4 |
| `configs/market_10.yaml` | resource market | 10 |
| `configs/werewolf_7.yaml` | social-deduction (Werewolf) | 7 |
| `configs/ablations/*` | no-memory / reflection-off ablations | — |

## Layout (`src/ass_sim/`)

```
schemas/      PortSchemas + Pydantic models (WorldState, Perception, AgentTurn, Message, Outcome)
memory/       per-agent episodic (vector) + working memory, local embedder, isolation registry
protocol/     typed Message bus: router, channels, anti-collusion controls, message graph
world/        deterministic engine + referee + scenarios/{market,negotiation,werewolf}
agents/       citizen (@agent recall→reflect→deliberate) + read-only observer
llm/          backend resolution + offline deterministic policy adapter
orchestration/tick pipeline (Parallel) + simulation runner
eval/         cooperation/deception/efficiency/win-rate metrics + comms-graph analysis
observability/cost accounting + JSONL tracing
```

## Packaging & findings

```bash
make validate   # weaveflow validate weave_app.py  (compiled tick graph)
make package    # weaveflow package  -> ass-sim.weaveflow.zip (reproducible bundle)
```

See [`docs/FINDINGS.md`](docs/FINDINGS.md) for the v1 emergent-behavior report (rule
integrity, market→equilibrium convergence, coalition detection, and the memory-ablation
scope).

## Development

```bash
make ci      # no-langchain check + ruff + mypy strict + pytest
make test    # tests only
```

Apache-2.0.
