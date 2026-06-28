from __future__ import annotations

from typing import Any, Callable

from Baize.constants import END
from Baize.graph.state_graph import StateGraph
from Baize.prebuilt.tool_node import Tool, ToolNode


def create_react_agent(
    model: Callable,
    tools: list[Tool | Callable],
    *,
    state_schema: type | None = None,
    checkpointer=None,
    store=None,
) -> Any:
    from typing import TypedDict, Annotated
    from operator import add

    if state_schema is None:
        class AgentState(TypedDict):
            messages: Annotated[list, add]

        state_schema = AgentState

    tool_node = ToolNode(tools)

    def call_model(state: dict) -> dict:
        messages = state.get("messages", [])
        response = model(messages)
        if isinstance(response, dict):
            return response
        return {"messages": [response]}

    def should_continue(state: dict) -> str:
        messages = state.get("messages", [])
        if not messages:
            return END
        last_message = messages[-1]
        if isinstance(last_message, dict) and last_message.get("tool_calls"):
            return "tools"
        return END

    workflow = StateGraph(state_schema)
    workflow.add_node("agent", call_model)
    workflow.add_node("tools", tool_node)
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", END: END})
    workflow.add_edge("tools", "agent")

    return workflow.compile(checkpointer=checkpointer, store=store)
