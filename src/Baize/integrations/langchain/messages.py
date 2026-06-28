from __future__ import annotations

from typing import Any


def to_baize_messages(lc_messages: list) -> list[dict[str, Any]]:
    try:
        from langchain_core.messages import (
            AIMessage,
            HumanMessage,
            SystemMessage,
            ToolMessage,
        )
    except ImportError:
        raise ImportError(
            "langchain-core is required. Install with: pip install baize-graph[langchain]"
        )

    result: list[dict[str, Any]] = []
    for msg in lc_messages:
        if isinstance(msg, HumanMessage):
            result.append({"role": "user", "content": msg.content})
        elif isinstance(msg, AIMessage):
            entry: dict[str, Any] = {"role": "assistant", "content": msg.content}
            if msg.tool_calls:
                entry["tool_calls"] = [
                    {
                        "id": tc.get("id", ""),
                        "name": tc["name"],
                        "args": tc["args"],
                    }
                    for tc in msg.tool_calls
                ]
            result.append(entry)
        elif isinstance(msg, SystemMessage):
            result.append({"role": "system", "content": msg.content})
        elif isinstance(msg, ToolMessage):
            result.append({
                "role": "tool",
                "content": msg.content,
                "tool_call_id": msg.tool_call_id,
                "name": msg.name or "",
            })
        else:
            result.append({"role": "unknown", "content": str(msg.content)})

    return result


def to_langchain_messages(baize_messages: list[dict[str, Any]]) -> list:
    try:
        from langchain_core.messages import (
            AIMessage,
            HumanMessage,
            SystemMessage,
            ToolMessage,
        )
    except ImportError:
        raise ImportError(
            "langchain-core is required. Install with: pip install baize-graph[langchain]"
        )

    result = []
    for msg in baize_messages:
        role = msg.get("role", "")
        content = msg.get("content", "")

        if role == "user":
            result.append(HumanMessage(content=content))
        elif role == "assistant":
            kwargs: dict[str, Any] = {"content": content}
            if "tool_calls" in msg:
                kwargs["tool_calls"] = msg["tool_calls"]
            result.append(AIMessage(**kwargs))
        elif role == "system":
            result.append(SystemMessage(content=content))
        elif role == "tool":
            result.append(ToolMessage(
                content=content,
                tool_call_id=msg.get("tool_call_id", ""),
                name=msg.get("name", ""),
            ))

    return result
