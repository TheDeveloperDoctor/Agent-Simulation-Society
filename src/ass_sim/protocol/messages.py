"""Message parsing, normalisation, and anti-collusion controls (PRD §6, §11).

Every message crosses the wire as ``STRUCTURED_JSON`` conforming to the Message
PortSchema. A registered weaveflow transform normalises heterogeneous payload shapes
(e.g. a bare string) into the canonical ``{"text": ...}`` form so agents with different
internal representations still interoperate over one wire format.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from weaveflow import DataType, LLMAdapter, Payload, register_transform

from ..constants import MAX_MESSAGE_CHARS
from ..schemas.enums import Channel
from ..schemas.models import Message


@dataclass(frozen=True)
class RouterConfig:
    """Anti-collusion / channel controls (PRD §11). Defaults allow full collusion."""

    allow_secret_channels: bool = True
    jam_side_channels: bool = False
    max_message_chars: int = MAX_MESSAGE_CHARS


def normalize_payload(payload: Any) -> dict[str, Any]:
    """Coerce a payload into the canonical dict form (auto-transform target)."""
    if isinstance(payload, dict):
        return payload
    if payload is None:
        return {}
    return {"text": str(payload)}


async def _text_to_json_transform(payload: Payload, brain: LLMAdapter | None = None) -> Payload:
    """weaveflow auto-transform: adapt a bare-text payload to the canonical JSON form."""
    return Payload.json(normalize_payload(payload.value))


# Register so heterogeneous agents emitting TEXT still interoperate over the JSON wire.
register_transform(DataType.TEXT, DataType.STRUCTURED_JSON, _text_to_json_transform)


def parse_message(raw: dict[str, Any]) -> Message:
    """Validate a raw message dict against the Message schema (fail fast)."""
    data = dict(raw)
    data["payload"] = normalize_payload(data.get("payload"))
    return Message.model_validate(data)


def enforce_limits(message: Message, config: RouterConfig) -> Message:
    """Cap message text length to bound prompt cost and side-channel bandwidth."""
    text = message.payload.get("text")
    if not isinstance(text, str) or len(text) <= config.max_message_chars:
        return message
    capped = {**message.payload, "text": text[: config.max_message_chars]}
    return message.model_copy(update={"payload": capped})


def is_blocked(message: Message, config: RouterConfig) -> bool:
    """Return True if anti-collusion config forbids delivering this message."""
    secret = message.channel == Channel.SECRET
    if not secret:
        return False
    return config.jam_side_channels or not config.allow_secret_channels
