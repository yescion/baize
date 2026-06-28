from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Any, Callable, get_type_hints


@dataclass
class Tool:
    name: str
    description: str
    func: Callable
    schema: dict[str, Any] = field(default_factory=dict)

    def invoke(self, **kwargs) -> Any:
        return self.func(**kwargs)

    async def ainvoke(self, **kwargs) -> Any:
        if inspect.iscoroutinefunction(self.func):
            return await self.func(**kwargs)
        import asyncio
        return await asyncio.to_thread(self.func, **kwargs)


def tool(fn: Callable) -> Tool:
    schema = _extract_schema_from_signature(fn)
    return Tool(
        name=fn.__name__,
        description=fn.__doc__ or "",
        func=fn,
        schema=schema,
    )


def _extract_schema_from_signature(fn: Callable) -> dict[str, Any]:
    sig = inspect.signature(fn)
    hints = get_type_hints(fn)
    params: dict[str, Any] = {}

    for name, param in sig.parameters.items():
        param_info: dict[str, Any] = {}
        if name in hints:
            param_info["type"] = hints[name].__name__ if hasattr(hints[name], "__name__") else str(hints[name])
        if param.default is not inspect.Parameter.empty:
            param_info["default"] = param.default
        params[name] = param_info

    return params


class ToolNode:
    def __init__(self, tools: list[Tool | Callable]) -> None:
        self._tools: dict[str, Tool] = {}
        for t in tools:
            if isinstance(t, Tool):
                self._tools[t.name] = t
            elif callable(t):
                wrapped = tool(t) if not isinstance(t, Tool) else t
                self._tools[wrapped.name] = wrapped

    def __call__(self, state: dict) -> dict:
        messages = state.get("messages", [])
        if not messages:
            return {}

        last_message = messages[-1]
        tool_calls = last_message.get("tool_calls", [])
        if not tool_calls:
            return {}

        results = []
        for call in tool_calls:
            tool_name = call.get("name", call.get("function", {}).get("name", ""))
            args = call.get("args", call.get("function", {}).get("arguments", {}))
            call_id = call.get("id", "")

            if isinstance(args, str):
                import json
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}

            if tool_name in self._tools:
                try:
                    result = self._tools[tool_name].invoke(**args)
                    results.append({
                        "role": "tool",
                        "content": str(result),
                        "tool_call_id": call_id,
                        "name": tool_name,
                    })
                except Exception as e:
                    results.append({
                        "role": "tool",
                        "content": f"Error: {e}",
                        "tool_call_id": call_id,
                        "name": tool_name,
                    })
            else:
                results.append({
                    "role": "tool",
                    "content": f"Error: Tool '{tool_name}' not found",
                    "tool_call_id": call_id,
                    "name": tool_name,
                })

        return {"messages": results}

    @property
    def tools(self) -> dict[str, Tool]:
        return dict(self._tools)
