import pytest

from Baize.prebuilt import ToolNode, Tool, tool


class TestToolDecorator:
    def test_basic_tool(self):
        @tool
        def search(query: str) -> str:
            """Search the web"""
            return f"Results for: {query}"

        assert isinstance(search, Tool)
        assert search.name == "search"
        assert search.description == "Search the web"
        assert search.invoke(query="hello") == "Results for: hello"

    def test_tool_schema(self):
        @tool
        def add(a: int, b: int) -> int:
            """Add two numbers"""
            return a + b

        assert "a" in add.schema
        assert "b" in add.schema


class TestToolNode:
    def test_basic_execution(self):
        @tool
        def multiply(x: int, y: int) -> int:
            """Multiply"""
            return x * y

        node = ToolNode([multiply])
        state = {
            "messages": [
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {"id": "call-1", "name": "multiply", "args": {"x": 3, "y": 4}}
                    ],
                }
            ]
        }

        result = node(state)
        assert len(result["messages"]) == 1
        assert result["messages"][0]["content"] == "12"
        assert result["messages"][0]["role"] == "tool"

    def test_tool_not_found(self):
        @tool
        def search(q: str) -> str:
            """Search"""
            return q

        node = ToolNode([search])
        state = {
            "messages": [
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {"id": "call-1", "name": "unknown_tool", "args": {}}
                    ],
                }
            ]
        }

        result = node(state)
        assert "not found" in result["messages"][0]["content"]

    def test_no_tool_calls(self):
        node = ToolNode([])
        state = {"messages": [{"role": "user", "content": "hello"}]}
        result = node(state)
        assert result == {}

    def test_empty_messages(self):
        node = ToolNode([])
        result = node({"messages": []})
        assert result == {}
