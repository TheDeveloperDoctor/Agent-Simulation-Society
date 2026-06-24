"""weaveflow CLI entry point — a compiled, import-safe tick graph (PRD §16 M7).

Exposes a ready agent at module scope so `weaveflow validate/package weave_app.py`
works. Uses the offline `policy` backend so importing needs no API keys.
"""

from __future__ import annotations

from ass_sim.config import load_config
from ass_sim.orchestration.tick import build_tick

_graph = build_tick(load_config("configs/negotiation_4.yaml"), backend_override="policy")

# The one-tick pipeline (perceive -> decide -> route -> world -> referee -> remember -> observe).
tick = _graph.pipeline
