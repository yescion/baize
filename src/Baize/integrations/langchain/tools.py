from __future__ import annotations

from typing import Any

from Baize.prebuilt.tool_node import Tool


def adapt_langchain_tool(lc_tool) -> Tool:
    try:
        from langchain_core.tools import BaseTool
    except ImportError:
        raise ImportError(
            "langchain-core is required for LangChain integration. "
            "Install with: pip install baize-graph[langchain]"
        )

    if not isinstance(lc_tool, BaseTool):
        raise TypeError(f"Expected a LangChain BaseTool, got {type(lc_tool).__name__}")

    def wrapper(**kwargs: Any) -> Any:
        return lc_tool.invoke(kwargs)

    schema = {}
    if hasattr(lc_tool, "args_schema") and lc_tool.args_schema:
        try:
            schema = lc_tool.args_schema.model_json_schema()
        except Exception:
            pass

    return Tool(
        name=lc_tool.name,
        description=lc_tool.description or "",
        func=wrapper,
        schema=schema,
    )


def adapt_langchain_tools(lc_tools: list) -> list[Tool]:
    return [adapt_langchain_tool(t) for t in lc_tools]
