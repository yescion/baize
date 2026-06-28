from __future__ import annotations

from typing import Any, Callable
from typing_extensions import Self

from Baize.checkpoint.base import BaseCheckpointSaver
from Baize.errors import GraphDefinitionError
from Baize.graph.types import Edge, ConditionalEdge, NodeSpec
from Baize.graph.validation import validate_graph
from Baize.store.base import BaseStore


class StateGraph:
    def __init__(self, state_schema: type) -> None:
        self._schema = state_schema
        self._nodes: dict[str, NodeSpec] = {}
        self._edges: list[Edge] = []
        self._conditional_edges: list[ConditionalEdge] = []
        self._entry_point: str | None = None

    def add_node(self, name: str, action: Callable, **kwargs: Any) -> Self:
        if name in self._nodes:
            raise GraphDefinitionError(f"Node '{name}' already exists")
        self._nodes[name] = NodeSpec(name=name, action=action, metadata=kwargs)
        return self

    def add_edge(self, source: str, target: str) -> Self:
        self._edges.append(Edge(source=source, target=target))
        return self

    def add_conditional_edges(
        self,
        source: str,
        path: Callable,
        mapping: dict[str, str] | None = None,
    ) -> Self:
        self._conditional_edges.append(
            ConditionalEdge(source=source, path=path, mapping=mapping)
        )
        return self

    def set_entry_point(self, name: str) -> Self:
        self._entry_point = name
        return self

    def compile(
        self,
        *,
        checkpointer: BaseCheckpointSaver | None = None,
        store: BaseStore | None = None,
        max_supersteps: int = 25,
    ):
        validate_graph(
            self._nodes, self._edges, self._conditional_edges, self._entry_point
        )

        from Baize.graph.compiled import CompiledGraph

        return CompiledGraph(
            nodes=dict(self._nodes),
            edges=list(self._edges),
            conditional_edges=list(self._conditional_edges),
            entry_point=self._entry_point,
            state_schema=self._schema,
            checkpointer=checkpointer,
            store=store,
            max_supersteps=max_supersteps,
        )
