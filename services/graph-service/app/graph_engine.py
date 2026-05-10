"""
NetworkX in-memory graph engine.
Rebuilt from PostgreSQL on startup.
Redis caches expensive traversal results (blast radius, shortest path).
"""
from __future__ import annotations

import json
import uuid
from typing import Any

import networkx as nx
import structlog

logger = structlog.get_logger()

# Directed graph: edges flow from dependent → dependency (A runs_on B means A→B)
_graph: nx.DiGraph = nx.DiGraph()
_redis = None


def set_redis(client) -> None:
    global _redis
    _redis = client


def load_from_db_data(nodes: list, edges: list) -> None:
    _graph.clear()
    for n in nodes:
        _graph.add_node(
            str(n.id),
            node_type=n.node_type,
            name=n.name,
            status=n.status,
            adapter_id=str(n.adapter_id),
            properties=n.properties or {},
        )
    for e in edges:
        _graph.add_edge(
            str(e.source_id),
            str(e.target_id),
            edge_type=e.edge_type,
            weight=e.weight,
            properties=e.properties or {},
        )
    logger.info("graph_engine.loaded", nodes=_graph.number_of_nodes(), edges=_graph.number_of_edges())


def upsert_node(node_id: str, **attrs) -> None:
    _graph.add_node(node_id, **attrs)


def remove_node(node_id: str) -> None:
    if node_id in _graph:
        _graph.remove_node(node_id)


def upsert_edge(source: str, target: str, edge_type: str, weight: float = 1.0, **props) -> None:
    _graph.add_edge(source, target, edge_type=edge_type, weight=weight, **props)


def get_node(node_id: str) -> dict | None:
    if node_id not in _graph:
        return None
    return {"id": node_id, **_graph.nodes[node_id]}


def all_nodes() -> list[dict]:
    return [{"id": n, **_graph.nodes[n]} for n in _graph.nodes]


def all_edges() -> list[dict]:
    return [
        {"source": u, "target": v, **_graph.edges[u, v]}
        for u, v in _graph.edges
    ]


async def blast_radius(node_id: str, max_depth: int = 6) -> dict:
    """
    What breaks if node_id fails?
    Returns all nodes that DEPEND ON this node (reverse BFS from dependents).
    """
    cache_key = f"blast:{node_id}:{max_depth}"
    if _redis:
        cached = await _redis.get(cache_key)
        if cached:
            return json.loads(cached)

    if node_id not in _graph:
        return {"root_node_id": node_id, "affected_nodes": [], "affected_edges": [],
                "impact_score": 0.0, "critical_path": [], "recommendations": []}

    # Predecessors in directed graph = things that depend on node_id
    affected_ids: set[str] = set()
    queue = [node_id]
    depth = 0
    while queue and depth < max_depth:
        next_q = []
        for n in queue:
            preds = list(_graph.predecessors(n))
            new = [p for p in preds if p not in affected_ids and p != node_id]
            affected_ids.update(new)
            next_q.extend(new)
        queue = next_q
        depth += 1

    affected_nodes = [{"id": n, **_graph.nodes[n]} for n in affected_ids if n in _graph.nodes]
    affected_edges = [
        {"source": u, "target": v, **_graph.edges[u, v]}
        for u, v in _graph.edges
        if u in affected_ids or v in affected_ids
    ]

    # Impact score: fraction of total nodes affected, weighted by status
    total = max(_graph.number_of_nodes(), 1)
    impact_score = min(1.0, len(affected_ids) / total + _critical_penalty(affected_nodes))

    try:
        critical_path = nx.shortest_path(_graph, source=node_id)
        critical_path = list(list(critical_path.values())[-1]) if critical_path else []
    except Exception:
        critical_path = []

    recommendations = _generate_recommendations(node_id, affected_nodes)

    result = {
        "root_node_id": node_id,
        "affected_nodes": affected_nodes[:200],
        "affected_edges": affected_edges[:500],
        "impact_score": round(impact_score, 3),
        "critical_path": critical_path[:20],
        "recommendations": recommendations,
    }

    if _redis:
        await _redis.setex(cache_key, 60, json.dumps(result))

    return result


async def dependencies(node_id: str) -> list[dict]:
    """What does this node depend on? (successors in directed graph)"""
    if node_id not in _graph:
        return []
    return [{"id": n, **_graph.nodes[n]} for n in nx.descendants(_graph, node_id) if n in _graph.nodes]


async def dependents(node_id: str) -> list[dict]:
    """What depends on this node? (predecessors in directed graph)"""
    if node_id not in _graph:
        return []
    rev = _graph.reverse(copy=False)
    return [{"id": n, **rev.nodes[n]} for n in nx.descendants(rev, node_id) if n in rev.nodes]


def _critical_penalty(affected: list[dict]) -> float:
    return sum(0.1 for n in affected if n.get("node_type") in ("host", "storage_array", "network_device")) / max(len(affected), 1)


def _generate_recommendations(root_id: str, affected: list[dict]) -> list[str]:
    recs = []
    node_types = {n.get("node_type") for n in affected}
    if "backup_job" not in node_types:
        recs.append("No backup jobs protect affected entities — consider enabling backup.")
    if len(affected) > 10:
        recs.append(f"High blast radius ({len(affected)} affected entities) — verify redundancy.")
    return recs
