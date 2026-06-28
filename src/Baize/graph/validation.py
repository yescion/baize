from __future__ import annotations

from Baize.constants import END
from Baize.errors import (
    EntryPointNotSetError,
    NodeNotFoundError,
    OrphanNodeError,
    GraphValidationError,
)
from Baize.graph.types import Edge, ConditionalEdge, NodeSpec


def validate_graph(
    nodes: dict[str, NodeSpec],
    edges: list[Edge],
    conditional_edges: list[ConditionalEdge],
    entry_point: str | None,
) -> None:
    if not entry_point:
        raise EntryPointNotSetError("Graph must have an entry point set via set_entry_point()")

    if entry_point not in nodes:
        raise NodeNotFoundError(f"Entry point '{entry_point}' is not a registered node")

    all_node_names = set(nodes.keys())

    for edge in edges:
        if edge.source not in all_node_names:
            raise NodeNotFoundError(f"Edge source '{edge.source}' is not a registered node")
        if edge.target != END and edge.target not in all_node_names:
            raise NodeNotFoundError(f"Edge target '{edge.target}' is not a registered node")

    for ce in conditional_edges:
        if ce.source not in all_node_names:
            raise NodeNotFoundError(
                f"Conditional edge source '{ce.source}' is not a registered node"
            )
        if ce.mapping:
            for target in ce.mapping.values():
                if target != END and target not in all_node_names:
                    raise NodeNotFoundError(
                        f"Conditional edge mapping target '{target}' is not a registered node"
                    )

    reachable = _find_reachable(entry_point, nodes, edges, conditional_edges)
    orphans = all_node_names - reachable
    if orphans:
        raise OrphanNodeError(f"Nodes not reachable from entry point: {orphans}")


def _find_reachable(
    entry_point: str,
    nodes: dict[str, NodeSpec],
    edges: list[Edge],
    conditional_edges: list[ConditionalEdge],
) -> set[str]:
    adjacency: dict[str, set[str]] = {name: set() for name in nodes}

    for edge in edges:
        if edge.source in adjacency and edge.target in nodes:
            adjacency[edge.source].add(edge.target)

    for ce in conditional_edges:
        if ce.mapping:
            for target in ce.mapping.values():
                if target in nodes and ce.source in adjacency:
                    adjacency[ce.source].add(target)
        else:
            for name in nodes:
                if ce.source in adjacency:
                    adjacency[ce.source].add(name)

    visited: set[str] = set()
    stack = [entry_point]
    while stack:
        node = stack.pop()
        if node in visited:
            continue
        visited.add(node)
        for neighbor in adjacency.get(node, set()):
            if neighbor not in visited:
                stack.append(neighbor)

    return visited
