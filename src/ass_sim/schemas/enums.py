"""Closed vocabularies for the typed inter-agent contract (PRD §8)."""

from __future__ import annotations

from enum import Enum


class StrEnum(str, Enum):
    """A string-valued enum that serialises to its value (Py3.10 compatible)."""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return str(self.value)


class Scenario(StrEnum):
    MARKET = "market"
    NEGOTIATION = "negotiation"
    WEREWOLF = "werewolf"


class Channel(StrEnum):
    """Public messages are visible to all; secret messages are point-to-point."""

    PUBLIC = "public"
    SECRET = "secret"


class Intent(StrEnum):
    PROPOSE = "propose"
    ACCEPT = "accept"
    REJECT = "reject"
    ACCUSE = "accuse"
    DEFEND = "defend"
    TRADE = "trade"
    THREAT = "threat"
    INFO = "info"


class Status(StrEnum):
    ALIVE = "alive"
    DEAD = "dead"


class MemoryKind(StrEnum):
    EPISODE = "episode"
    BELIEF = "belief"
    REFLECTION = "reflection"
