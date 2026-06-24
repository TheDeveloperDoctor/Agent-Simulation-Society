"""Project-wide named constants (no magic numbers/strings — PRD §10, §14)."""

from __future__ import annotations

from typing import Final

# --- LLM defaults --------------------------------------------------------------
DEFAULT_MODEL: Final[str] = "anthropic:claude-opus-4-8"
DEFAULT_TEMPERATURE: Final[float] = 0.7
LLM_TIMEOUT_SECONDS: Final[float] = 60.0
LLM_MAX_RETRIES: Final[int] = 2

# --- Memory --------------------------------------------------------------------
EMBED_DIM: Final[int] = 256
RECALL_K: Final[int] = 5
STM_CAPACITY: Final[int] = 20
REFLECTION_INTERVAL: Final[int] = 3
RECENCY_HALF_LIFE_TICKS: Final[float] = 10.0
DEFAULT_SALIENCE: Final[float] = 0.5
BELIEF_SALIENCE: Final[float] = 0.9
LTM_CAPACITY: Final[int] = 500  # eviction bound for long runs

# --- Protocol ------------------------------------------------------------------
BROADCAST: Final[str] = "broadcast"
MAX_MESSAGE_CHARS: Final[int] = 2000

# --- Orchestration -------------------------------------------------------------
DEFAULT_MAX_TICKS: Final[int] = 30
DEFAULT_CONCURRENCY: Final[int] = 8
RETRY_BACKOFF_BASE_SECONDS: Final[float] = 0.5

# --- Cost (indicative USD per 1M tokens; PRD §14 pre-flight estimate) ----------
# Coarse public-price table for budgeting only; not billing-accurate.
PRICE_PER_MTOK_INPUT: Final[dict[str, float]] = {
    "anthropic:claude-opus-4-8": 15.0,
    "anthropic:claude-haiku-4-5": 1.0,
    "openai:gpt-4o": 2.5,
    "google:gemini-1.5-pro": 1.25,
    "deepseek:deepseek-chat": 0.27,
    "ollama:llama3": 0.0,
}
PRICE_PER_MTOK_OUTPUT: Final[dict[str, float]] = {
    "anthropic:claude-opus-4-8": 75.0,
    "anthropic:claude-haiku-4-5": 5.0,
    "openai:gpt-4o": 10.0,
    "google:gemini-1.5-pro": 5.0,
    "deepseek:deepseek-chat": 1.10,
    "ollama:llama3": 0.0,
}
DEFAULT_PRICE_PER_MTOK_INPUT: Final[float] = 15.0
DEFAULT_PRICE_PER_MTOK_OUTPUT: Final[float] = 75.0
CHARS_PER_TOKEN: Final[float] = 4.0  # rough heuristic for offline estimation
