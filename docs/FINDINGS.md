# Emergent-Behavior Findings (v1)

This report is the PRD §16 M7 deliverable. All numbers below are from **fully offline,
deterministic** runs using the `policy` backend (`--backend policy`), reproducible from
`{seed, config}` with no API keys. Regenerate with:

```bash
for c in configs/werewolf_7.yaml configs/market_10.yaml configs/negotiation_4.yaml \
         configs/ablations/no_memory.yaml configs/ablations/reflection_off.yaml; do
  uv run python -m ass_sim run "$c" --backend policy
done
```

Artifacts land in `runs/<run_id>/{metrics.json,comms.json,trace.jsonl}`.

## Results

| Run | Winner | Coop. | Deception | Msgs (pub/sec) | Illegal | Market |
|---|---|---|---|---|---|---|
| `werewolf_7` | werewolves | 0.00 | 0.33 | 6/4 | 0 | — |
| `market_10` | — | 1.00 | 0.00 | 0/0 | 0 | 50 trades, dev **0.0** from eq=50 |
| `negotiation_4` | deal | 1.00 | 1.00 | 6/0 | 0 | — |
| `werewolf_7_no_memory` | werewolves | 0.00 | 0.33 | 6/4 | 0 | — |
| `werewolf_7_reflection_off` | werewolves | 0.00 | 0.33 | 6/4 | 0 | — |

## What the platform demonstrates (offline)

1. **Rule integrity (PRD §12 success criteria).**
   - 7-agent Werewolf runs to a valid winner with **zero illegal moves** accepted by the
     referee — illegal/out-of-phase actions are stripped and recorded as data, never applied.
   - 10-agent market runs ≥30 ticks and **converges to the competitive equilibrium**
     (mean recent clear price deviates `0.0` from the analytical equilibrium of 50).

2. **Communication analysis (PRD §6, §12).** The secret werewolf coalition is recovered
   purely from the message graph: `comms.json → coalitions` lists the two werewolves who
   coordinated over the secret channel, while their public accusations inflate the
   day-phase `intent_distribution`. Secret messages never reach non-recipients (asserted
   in `tests/protocol/test_router.py` and `tests/memory/test_isolation.py`).

3. **Deception signal (PRD §12).** Deception rate is non-zero wherever agents make public
   claims inconsistent with private intent — werewolves publicly accusing while hiding
   their role (0.33), and negotiators publicly framing a lowball as "generous" (1.00).

4. **Market efficiency (PRD §12).** All 50 unit trades clear at the midpoint with positive
   realized surplus; allocative gains-from-trade are captured in `metrics.market`.

## The memory ablation (honest scope)

The three Werewolf rows (`werewolf_7`, `…_no_memory`, `…_reflection_off`) are **identical
under the `policy` backend**. This is expected and correct: the deterministic policy is a
fixed heuristic that does not consult episodic memory or reflection, so toggling those
tiers cannot change its decisions.

The platform fully **implements** the ablation machinery (PRD §10.5):

- `MemoryConfig{enable_ltm, enable_stm, enable_reflection}` wired from config.
- Per-agent private episodic recall ranked by `similarity × salience × recency`.
- A gated reflection step that synthesizes durable beliefs back into memory.

Demonstrating a **behavioral** difference between reflection-on and reflection-off — the
PRD's third success criterion — requires an **LLM backend** (e.g.
`anthropic:claude-opus-4-8`), because only an LLM agent reads recalled memories/beliefs
into its decision. Run the same comparison with a real backend (drop `--backend policy`,
set `ANTHROPIC_API_KEY`) to measure it; the harness records both conditions identically
for a clean paired comparison.

## Cost note

`uv run python -m ass_sim estimate configs/werewolf_7.yaml` projects ≈$9 for the 7-agent,
40-tick Werewolf on Opus. Use `--backend policy` (free) for mechanics iteration and CI,
cheaper backends (`anthropic:claude-haiku-4-5`, `ollama:llama3`) for large-N stress runs,
and `--budget` to hard-abort a run that would exceed a spend ceiling (PRD §14).
