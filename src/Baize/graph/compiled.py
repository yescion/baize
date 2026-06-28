from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from typing import Any

from Baize.checkpoint.base import BaseCheckpointSaver
from Baize.engine.loop import run_graph, arun_graph
from Baize.errors import GraphInterrupt
from Baize.graph.types import Edge, ConditionalEdge, NodeSpec
from Baize.store.base import BaseStore


class CompiledGraph:
    def __init__(
        self,
        *,
        nodes: dict[str, NodeSpec],
        edges: list[Edge],
        conditional_edges: list[ConditionalEdge],
        entry_point: str,
        state_schema: type,
        checkpointer: BaseCheckpointSaver | None = None,
        store: BaseStore | None = None,
        max_supersteps: int = 25,
    ) -> None:
        self._nodes = nodes
        self._edges = edges
        self._conditional_edges = conditional_edges
        self._entry_point = entry_point
        self._state_schema = state_schema
        self._checkpointer = checkpointer
        self._store = store
        self._max_supersteps = max_supersteps

    def invoke(self, input: dict | Any, config: dict | None = None) -> dict:
        result = run_graph(
            nodes=self._nodes,
            edges=self._edges,
            conditional_edges=self._conditional_edges,
            entry_point=self._entry_point,
            state_schema=self._state_schema,
            input_data=input,
            config=config,
            checkpointer=self._checkpointer,
            store=self._store,
            max_supersteps=self._max_supersteps,
            stream=False,
        )
        return result

    async def ainvoke(self, input: dict | Any, config: dict | None = None) -> dict:
        result = await arun_graph(
            nodes=self._nodes,
            edges=self._edges,
            conditional_edges=self._conditional_edges,
            entry_point=self._entry_point,
            state_schema=self._state_schema,
            input_data=input,
            config=config,
            checkpointer=self._checkpointer,
            store=self._store,
            max_supersteps=self._max_supersteps,
            stream=False,
        )
        return result

    def stream(self, input: dict | Any, config: dict | None = None) -> Iterator[tuple[str, dict]]:
        try:
            events = run_graph(
                nodes=self._nodes,
                edges=self._edges,
                conditional_edges=self._conditional_edges,
                entry_point=self._entry_point,
                state_schema=self._state_schema,
                input_data=input,
                config=config,
                checkpointer=self._checkpointer,
                store=self._store,
                max_supersteps=self._max_supersteps,
                stream=True,
            )
        except GraphInterrupt as e:
            yield ("__interrupt__", {"value": e.value})
            return
        yield from events

    async def astream(
        self, input: dict | Any, config: dict | None = None
    ) -> AsyncIterator[tuple[str, dict]]:
        try:
            events = await arun_graph(
                nodes=self._nodes,
                edges=self._edges,
                conditional_edges=self._conditional_edges,
                entry_point=self._entry_point,
                state_schema=self._state_schema,
                input_data=input,
                config=config,
                checkpointer=self._checkpointer,
                store=self._store,
                max_supersteps=self._max_supersteps,
                stream=True,
            )
        except GraphInterrupt as e:
            yield ("__interrupt__", {"value": e.value})
            return
        for event in events:
            yield event

    def get_state(self, config: dict) -> dict | None:
        if not self._checkpointer:
            return None
        checkpoint = self._checkpointer.get(config)
        if checkpoint:
            return checkpoint.state
        return None

    def get_state_history(
        self, config: dict, *, limit: int | None = None
    ) -> list[dict]:
        if not self._checkpointer:
            return []
        checkpoints = list(self._checkpointer.list(config, limit=limit))
        return [cp.state for cp in checkpoints]
