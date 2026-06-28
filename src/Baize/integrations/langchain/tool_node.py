from __future__ import annotations

from typing import Any

from Baize.integrations.langchain.tools import adapt_langchain_tool
from Baize.prebuilt.tool_node import Tool, ToolNode


class LangChainToolNode:
    def __init__(self, tools: list) -> None:
        try:
            from langchain_core.tools import BaseTool
        except ImportError:
            raise ImportError(
                "langchain-core is required. Install with: pip install baize-graph[langchain]"
            )

        adapted: list[Tool] = []
        for t in tools:
            if isinstance(t, BaseTool):
                adapted.append(adapt_langchain_tool(t))
            elif isinstance(t, Tool):
                adapted.append(t)
            else:
                raise TypeError(f"Unsupported tool type: {type(t).__name__}")

        self._tool_node = ToolNode(adapted)

    def __call__(self, state: dict) -> dict:
        return self._tool_node(state)

    @property
    def tools(self) -> dict[str, Tool]:
        return self._tool_node.tools
