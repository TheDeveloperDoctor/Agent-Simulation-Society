"""Typed agent-to-agent protocol: message validation, routing, anti-collusion."""

from __future__ import annotations

from .messages import RouterConfig, enforce_limits, is_blocked, parse_message
from .router import DeliveryReport, GraphEdge, MessageRouter

__all__ = [
    "RouterConfig",
    "parse_message",
    "enforce_limits",
    "is_blocked",
    "DeliveryReport",
    "GraphEdge",
    "MessageRouter",
]
