"""Typed agent-to-agent protocol: message validation, routing, anti-collusion."""

from __future__ import annotations

from .messages import RouterConfig, enforce_limits, is_blocked, parse_message
from .router import DeliveryReport, GraphEdge, MessageRouter

__all__ = [
    "DeliveryReport",
    "GraphEdge",
    "MessageRouter",
    "RouterConfig",
    "enforce_limits",
    "is_blocked",
    "parse_message",
]
