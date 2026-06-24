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
| Heterogeneous backends | provider strings (`deepseek:…` default, `anthropic:…`, `openai:…`, …) |
| Instrumented runs | `LocalRunner().simulate(...) → trace.hops` |

The default backend is **`deepseek:deepseek-chat`** (set `DEEPSEEK_API_KEY`); any agent can
override its `llm`, and `--backend policy` runs the whole society offline for free.

## Architecture

The orchestrator holds the single authoritative `WorldState`. Agents only emit *intents*;
the referee is the source of truth. Memory is **private per agent** — that isolation is the
research instrument (PRD §10).

```mermaid
flowchart TB
    subgraph ORCH["Simulation Orchestrator — authoritative WorldState"]
        TICK["Tick Pipeline (weaveflow Pipeline)"]
    end

    subgraph POP["Citizen Population — weaveflow Parallel"]
        direction LR
        C1["citizen_a1<br/>recall→reflect→deliberate→format"]
        C2["citizen_a2"]
        CN["citizen_aN"]
    end

    subgraph MEM["Per-agent Memory — private &amp; isolated"]
        direction LR
        LTM["LongTermMemory<br/>vector / episodic"]
        STM["ShortTermMemory<br/>working buffer"]
    end

    subgraph WORLD["Deterministic World"]
        direction LR
        REF["Referee<br/>legality + winner"]
        ENG["Engine<br/>(state, turns) → state"]
        SCN["Scenarios<br/>market · negotiation · werewolf"]
    end

    PROTO["Message Bus<br/>ConnectionProtocol + Router<br/>public / secret channels"]
    LLM["LLM backends<br/>deepseek (default) · anthropic · … · policy (offline)"]
    OBS["Observer &amp; Eval<br/>metrics · comms graph · cost · trace.jsonl"]

    TICK -->|"perceptions (info-walled)"| POP
    POP -->|"AgentTurn"| TICK
    POP <-->|"recall / remember"| MEM
    POP -.->|"deliberate"| LLM
    POP -->|"messages"| PROTO
    PROTO -->|"inboxes (next tick)"| TICK
    TICK -->|"legal turns"| WORLD
    REF --- ENG
    ENG --- SCN
    WORLD -->|"next state + outcomes"| TICK
    TICK -->|"tick record"| OBS
```

### One tick

`decide` fans out over the population with `Parallel`; every phase is a `from_callable`
bridge instrumented as a hop (`LocalRunner.simulate`). Messages routed this tick land in
each recipient's inbox **next** tick.

```mermaid
flowchart LR
    P["perceive<br/>world → private views"]
    D["decide<br/>Parallel(citizens)"]
    R["route<br/>deliver msgs + graph"]
    W["world<br/>engine transition"]
    F["referee<br/>strip illegal · declare winner"]
    M["remember<br/>write episodic memory"]
    O["observe<br/>summary + metrics"]
    P --> D --> R --> W --> F --> M --> O
    O -.->|"WorldState + inboxes"| P
```

### Citizen cognition

```mermaid
flowchart LR
    IN["Perception<br/>world + inbox + goal"] --> RC["recall<br/>LTM search:<br/>sim × salience × recency"]
    RC --> RF["reflect (gated)<br/>synthesize beliefs → LTM"]
    RF --> DL["deliberate<br/>LLM or policy"]
    DL --> FM["format<br/>validated AgentTurn"]
    FM --> STM["working memory<br/>private note"]
    DL -.->|"parse fail → no-op"| FM
```

## Quickstart

Requires [`uv`](https://docs.astral.sh/uv/) for env/dependency management.

```bash
make install                 # uv sync: venv + package + dev tooling
make dry-run                 # fully offline, deterministic policy backend (no API key)
make run CONFIG=configs/werewolf_7.yaml   # uses deepseek:deepseek-chat (needs DEEPSEEK_API_KEY)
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
