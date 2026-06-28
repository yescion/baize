from __future__ import annotations

import uuid
from typing import Any

from Baize.checkpoint.base import BaseCheckpointSaver
from Baize.checkpoint.types import Checkpoint, CheckpointMetadata
from Baize.engine.channel import ChannelManager
from Baize.engine.executor import execute_graph
from Baize.engine.async_executor import async_execute_graph
from Baize.errors import GraphInterrupt
from Baize.graph.types import Edge, ConditionalEdge, NodeSpec
from Baize.state.base import extract_schema_info, initialize_state
from Baize.store.base import BaseStore


def run_graph(
    *,
    nodes: dict[str, NodeSpec],
    edges: list[Edge],
    conditional_edges: list[ConditionalEdge],
    entry_point: str,
    state_schema: type,
    input_data: dict[str, Any],
    config: dict | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    store: BaseStore | None = None,
    max_supersteps: int = 25,
    stream: bool = False,
) -> dict[str, Any] | list[tuple[str, dict]]:
    config = config or {}
    schema_info = extract_schema_info(state_schema)

    resume_node: str | None = None
    resume_value: Any = None

    from Baize.types import Command
    if isinstance(input_data, Command):
        command = input_data
        resume_value = command.resume
        if checkpointer:
            checkpoint = checkpointer.get(config)
            if checkpoint and checkpoint.interrupted_node:
                resume_node = command.goto or checkpoint.interrupted_node
                state = checkpoint.state
            else:
                raise ValueError("Cannot resume: no interrupted checkpoint found")
        else:
            raise ValueError("Cannot resume without a checkpointer")
    else:
        if checkpointer:
            checkpoint = checkpointer.get(config)
            if checkpoint:
                state = checkpoint.state
                for key, value in input_data.items():
                    if key in schema_info and schema_info[key].reducer:
                        from Baize.state.reducer import apply_reducer
                        state[key] = apply_reducer(state[key], value, schema_info[key].reducer)
                    else:
                        state[key] = value
            else:
                state = initialize_state(state_schema, input_data)
        else:
            state = initialize_state(state_schema, input_data)

    channel_manager = ChannelManager.from_state(state, schema_info)
    events: list[tuple[str, dict]] = []

    def on_step(node_name: str, updates: dict) -> None:
        events.append((node_name, updates))
        if checkpointer:
            _save_checkpoint(checkpointer, config, channel_manager, node_name, len(events))

    try:
        final_state = execute_graph(
            nodes=nodes,
            edges=edges,
            conditional_edges=conditional_edges,
            entry_point=entry_point,
            channel_manager=channel_manager,
            store=store,
            max_supersteps=max_supersteps,
            on_step=on_step,
            resume_node=resume_node,
            resume_value=resume_value,
        )
    except GraphInterrupt as e:
        if checkpointer:
            interrupted_node = e.node or _get_current_node(events)
            _save_interrupt_checkpoint(
                checkpointer, config, channel_manager,
                interrupted_node, len(events), e.value
            )
        raise

    if stream:
        return events
    return final_state


async def arun_graph(
    *,
    nodes: dict[str, NodeSpec],
    edges: list[Edge],
    conditional_edges: list[ConditionalEdge],
    entry_point: str,
    state_schema: type,
    input_data: dict[str, Any],
    config: dict | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    store: BaseStore | None = None,
    max_supersteps: int = 25,
    stream: bool = False,
) -> dict[str, Any] | list[tuple[str, dict]]:
    config = config or {}
    schema_info = extract_schema_info(state_schema)

    resume_node: str | None = None
    resume_value: Any = None

    from Baize.types import Command
    if isinstance(input_data, Command):
        command = input_data
        resume_value = command.resume
        if checkpointer:
            checkpoint = checkpointer.get(config)
            if checkpoint and checkpoint.interrupted_node:
                resume_node = command.goto or checkpoint.interrupted_node
                state = checkpoint.state
            else:
                raise ValueError("Cannot resume: no interrupted checkpoint found")
        else:
            raise ValueError("Cannot resume without a checkpointer")
    else:
        if checkpointer:
            checkpoint = checkpointer.get(config)
            if checkpoint:
                state = checkpoint.state
                for key, value in input_data.items():
                    if key in schema_info and schema_info[key].reducer:
                        from Baize.state.reducer import apply_reducer
                        state[key] = apply_reducer(state[key], value, schema_info[key].reducer)
                    else:
                        state[key] = value
            else:
                state = initialize_state(state_schema, input_data)
        else:
            state = initialize_state(state_schema, input_data)

    channel_manager = ChannelManager.from_state(state, schema_info)
    events: list[tuple[str, dict]] = []

    def on_step(node_name: str, updates: dict) -> None:
        events.append((node_name, updates))
        if checkpointer:
            _save_checkpoint(checkpointer, config, channel_manager, node_name, len(events))

    try:
        final_state = await async_execute_graph(
            nodes=nodes,
            edges=edges,
            conditional_edges=conditional_edges,
            entry_point=entry_point,
            channel_manager=channel_manager,
            store=store,
            max_supersteps=max_supersteps,
            on_step=on_step,
            resume_node=resume_node,
            resume_value=resume_value,
        )
    except GraphInterrupt as e:
        if checkpointer:
            interrupted_node = e.node or _get_current_node(events)
            _save_interrupt_checkpoint(
                checkpointer, config, channel_manager,
                interrupted_node, len(events), e.value
            )
        raise

    if stream:
        return events
    return final_state


def _save_checkpoint(
    checkpointer: BaseCheckpointSaver,
    config: dict,
    channel_manager: ChannelManager,
    node_name: str,
    step: int,
) -> None:
    prev_checkpoint = checkpointer.get(config)
    parent_id = prev_checkpoint.id if prev_checkpoint else None

    checkpoint = Checkpoint(
        id=str(uuid.uuid4()),
        thread_id=config.get("configurable", {}).get("thread_id", "default"),
        parent_id=parent_id,
        state=channel_manager.get_state(),
        node=node_name,
        metadata=CheckpointMetadata(source="loop", step=step),
    )
    checkpointer.put(config, checkpoint)


def _save_interrupt_checkpoint(
    checkpointer: BaseCheckpointSaver,
    config: dict,
    channel_manager: ChannelManager,
    node_name: str,
    step: int,
    interrupt_value: Any,
) -> None:
    prev_checkpoint = checkpointer.get(config)
    parent_id = prev_checkpoint.id if prev_checkpoint else None

    checkpoint = Checkpoint(
        id=str(uuid.uuid4()),
        thread_id=config.get("configurable", {}).get("thread_id", "default"),
        parent_id=parent_id,
        state=channel_manager.get_state(),
        node=node_name,
        metadata=CheckpointMetadata(source="interrupt", step=step),
        interrupted_node=node_name,
        interrupt_value=interrupt_value,
    )
    checkpointer.put(config, checkpoint)


def _get_current_node(events: list[tuple[str, dict]]) -> str:
    if events:
        return events[-1][0]
    return "unknown"
