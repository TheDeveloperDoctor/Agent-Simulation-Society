"""LLM backend resolution + offline adapters (PRD §5, §14, §16).

Real backends are weaveflow provider strings (``anthropic:claude-opus-4-8`` …). For
offline iteration, CI, and deterministic full-loop tests we provide adapters that
implement the same ``LLMAdapter`` interface without any network call:

* :class:`ScriptedAdapter` — always returns a fixed response (targeted tests).
* :class:`PolicyAdapter` — a deterministic heuristic policy that decides turns from the
  structured perception, so the whole society runs with zero API cost (``--backend policy``).
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from weaveflow import LLMAdapter, create_adapter

from ..constants import LLM_MAX_RETRIES, LLM_TIMEOUT_SECONDS
from ..schemas.enums import Scenario

POLICY_BACKEND = "policy"

# Provider prefix -> the env var that holds its API key. Keyless providers are omitted.
_PROVIDER_ENV_VARS: dict[str, str] = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "google": "GOOGLE_API_KEY",
    "mistral": "MISTRAL_API_KEY",
}


def required_env_var(backend: str) -> str | None:
    """Return the env var a backend needs, or None for keyless backends (policy/ollama)."""
    provider = backend.split(":", 1)[0]
    return _PROVIDER_ENV_VARS.get(provider)


class OfflineAdapter(LLMAdapter):
    """Base for adapters that never call a provider (bypasses provider init)."""

    def __init__(self, model: str) -> None:
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    async def complete(self, prompt: str, *, system: str | None = None, **options: object) -> str:
        return self._respond(prompt)

    async def stream(
        self, prompt: str, *, system: str | None = None, **options: object
    ) -> AsyncIterator[str]:
        yield self._respond(prompt)

    def _respond(self, prompt: str) -> str:  # pragma: no cover - overridden
        return ""


class ScriptedAdapter(OfflineAdapter):
    """Returns a fixed response regardless of prompt (deterministic unit tests)."""

    def __init__(self, response: str, *, model: str = "scripted:test") -> None:
        super().__init__(model)
        self._response = response

    def _respond(self, prompt: str) -> str:
        return self._response


def resolve_llm(
    spec: str, *, scenario: Scenario, backend_override: str | None = None
) -> LLMAdapter:
    """Resolve an agent's ``llm`` spec into a ready adapter.

    ``backend_override`` (e.g. ``"policy"``) forces every agent onto one backend for
    offline runs, regardless of the per-agent spec — enabling heterogeneous configs to
    still run fully offline in CI.
    """
    effective = backend_override or spec
    if effective == POLICY_BACKEND:
        from .policy import PolicyAdapter

        return PolicyAdapter(scenario)
    return create_adapter(effective, timeout=LLM_TIMEOUT_SECONDS, max_retries=LLM_MAX_RETRIES)
