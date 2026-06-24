"""Deterministic, offline text embedder for episodic recall.

weaveflow's ``LongTermMemory.search`` takes a vector, not text, and the framework
ships no embedder. We use a hashing bag-of-words embedder so memory recall is fully
local, zero-cost, and **reproducible** (Python's builtin ``hash`` is salted per
process, so we hash with ``hashlib`` for stable cross-run vectors — PRD §8 reproducibility).

This is a lexical-similarity embedder: good enough to resurface past episodes that
share vocabulary with the current situation. Swap in a provider embedding behind the
same ``Embedder`` interface when semantic recall is required.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

from ..constants import EMBED_DIM

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    """Maps text to a fixed-dimension vector."""

    def embed(self, text: str) -> list[float]:  # pragma: no cover - interface
        ...


def _stable_bucket(token: str, dim: int) -> tuple[int, float]:
    """Hash a token to a (bucket, sign) pair deterministically across processes."""
    digest = hashlib.md5(token.encode("utf-8")).digest()  # noqa: S324 - non-crypto use
    bucket = int.from_bytes(digest[:4], "big") % dim
    sign = 1.0 if digest[4] & 1 else -1.0
    return bucket, sign


class HashingEmbedder:
    """Signed hashing-trick bag-of-words embedder, L2-normalised."""

    def __init__(self, dim: int = EMBED_DIM) -> None:
        if dim <= 0:
            raise ValueError("embedding dimension must be positive")
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self._dim
        for token in _TOKEN_RE.findall(text.lower()):
            bucket, sign = _stable_bucket(token, self._dim)
            vector[bucket] += sign
        return _l2_normalize(vector)


def _l2_normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(component * component for component in vector))
    if norm == 0.0:
        return vector
    return [component / norm for component in vector]
