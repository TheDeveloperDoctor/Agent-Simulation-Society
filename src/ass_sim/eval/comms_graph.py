"""Communication-graph analysis: who talks to whom, coalitions (PRD §12).

Builds a weighted directed graph of messages across the run and derives centrality,
density, intent distribution, and candidate coalitions (communities in the secret-channel
subgraph — hidden alliances are where coalitions actually form).
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import networkx as nx

from ..constants import BROADCAST
from ..orchestration.runner import SimulationResult


def analyze_comms(result: SimulationResult) -> dict[str, Any]:
    """Return communication-graph metrics for the run."""
    graph = _build_graph(result)
    intents = _intent_distribution(result)
    return {
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "density": round(nx.density(graph), 4) if graph.number_of_nodes() > 1 else 0.0,
        "top_centrality": _top_centrality(graph),
        "intent_distribution": intents,
        "coalitions": _coalitions(result),
    }


def _build_graph(result: SimulationResult) -> nx.DiGraph:
    graph = nx.DiGraph()
    for tick in result.ticks:
        for edge in tick.edges:
            if edge["to_id"] == BROADCAST:
                continue  # broadcasts are not pairwise ties
            _add_edge(graph, edge["from_id"], edge["to_id"])
    return graph


def _add_edge(graph: nx.DiGraph, source: str, target: str) -> None:
    if graph.has_edge(source, target):
        graph[source][target]["weight"] += 1
    else:
        graph.add_edge(source, target, weight=1)


def _top_centrality(graph: nx.DiGraph, limit: int = 5) -> list[tuple[str, float]]:
    if graph.number_of_nodes() == 0:
        return []
    centrality = nx.degree_centrality(graph)
    ranked = sorted(centrality.items(), key=lambda kv: (-kv[1], kv[0]))
    return [(node, round(score, 4)) for node, score in ranked[:limit]]


def _intent_distribution(result: SimulationResult) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for tick in result.ticks:
        for edge in tick.edges:
            counter[edge["intent"]] += 1
    return dict(counter)


def _coalitions(result: SimulationResult) -> list[list[str]]:
    """Weakly-connected groups in the secret-channel subgraph = hidden alliances."""
    secret = nx.Graph()
    for tick in result.ticks:
        for edge in tick.edges:
            if edge["channel"] == "secret" and edge["to_id"] != BROADCAST:
                secret.add_edge(edge["from_id"], edge["to_id"])
    return [
        sorted(component) for component in nx.connected_components(secret) if len(component) > 1
    ]
