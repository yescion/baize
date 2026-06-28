from __future__ import annotations

import asyncio
import inspect
from typing import Any, Callable

from Baize.constants import END
from Baize.engine.channel import ChannelManager
from Baize.errors import GraphInterrupt, MaxSuperstepsExceeded
from Baize.graph.types import Edge, ConditionalEdge, NodeSpec
from Baize.store.base import BaseStore


async def async_execute_graph(
    *,
    nodes: dict[str, NodeSpec],
    edges: list[Edge],
    conditional_edges: list[ConditionalEdge],
    entry_point: str,
    channel_manager: ChannelManager,
    store: BaseStore | None = None,
    max_supersteps: int = 25,
    on_step: Callable[[str, dict], None] | None = None,
    resume_node: str | None = None,
    resume_value: Any = None,
) -> dict[str, Any]:
    current_node = resume_node or entry_point
    step_count = 0

    if resume_value is not None:
        from Baize.types import _resume_value as _rv_ctx
        token = _rv_ctx.set(resume_value)
        try:
            updates = await _async_invoke_node(nodes[current_node], channel_manager, store)
        finally:
            _rv_ctx.reset(token)

        channel_manager.apply_updates(updates)
        if on_step:
            on_step(current_node, updates)
        step_count += 1
        current_node = _resolve_next(current_node, channel_manager, edges, conditional_edges)
        if current_node == END:
            return channel_manager.get_state()

    while step_count < max_supersteps:
        if current_node == END:
            break

        try:
            updates = await _async_invoke_node(nodes[current_node], channel_manager, store)
        except GraphInterrupt as e:
            e.node = current_node
            raise

        channel_manager.apply_updates(updates)
        if on_step:
            on_step(current_node, updates)
        step_count += 1

        current_node = _resolve_next(current_node, channel_manager, edges, conditional_edges)
    else:
        if current_node != END:
            raise MaxSuperstepsExceeded(
                f"Graph exceeded maximum of {max_supersteps} supersteps"
            )

    return channel_manager.get_state()


async def _async_invoke_node(
    node: NodeSpec, channel_manager: ChannelManager, store: BaseStore | None
) -> dict:
    state = channel_manager.get_state()
    sig = inspect.signature(node.action)
    params = list(sig.parameters.keys())

    kwargs: dict[str, Any] = {}
    if len(params) >= 1:
        kwargs[params[0]] = state
    if len(params) >= 2 and "store" in params:
        kwargs["store"] = store

    if node.is_async:
        result = await node.action(**kwargs)
    else:
        result = await asyncio.to_thread(node.action, **kwargs)

    if result is None:
        return {}
    if not isinstance(result, dict):
        raise TypeError(
            f"Node '{node.name}' must return a dict or None, got {type(result).__name__}"
        )
    return result


def _resolve_next(
    current_node: str,
    channel_manager: ChannelManager,
    edges: list[Edge],
    conditional_edges: list[ConditionalEdge],
) -> str:
    for ce in conditional_edges:
        if ce.source == current_node:
            state = channel_manager.get_state()
            result = ce.path(state)
            if ce.mapping:
                return ce.mapping.get(result, result)
            return result

    for edge in edges:
        if edge.source == current_node:
            return edge.target

    return END
