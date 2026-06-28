import pytest
from typing import TypedDict, Annotated, List
from operator import add

from Baize import StateGraph, END
from Baize.errors import (
    GraphDefinitionError,
    EntryPointNotSetError,
    NodeNotFoundError,
    OrphanNodeError,
)


class TestState(TypedDict):
    value: int


class TestStateGraph:
    def test_add_node(self):
        graph = StateGraph(TestState)
        result = graph.add_node("a", lambda state: {"value": 1})
        assert result is graph

    def test_duplicate_node_raises(self):
        graph = StateGraph(TestState)
        graph.add_node("a", lambda state: {"value": 1})
        with pytest.raises(GraphDefinitionError):
            graph.add_node("a", lambda state: {"value": 2})

    def test_add_edge(self):
        graph = StateGraph(TestState)
        graph.add_node("a", lambda state: {"value": 1})
        graph.add_node("b", lambda state: {"value": 2})
        result = graph.add_edge("a", "b")
        assert result is graph

    def test_set_entry_point(self):
        graph = StateGraph(TestState)
        graph.add_node("a", lambda state: {"value": 1})
        result = graph.set_entry_point("a")
        assert result is graph

    def test_compile_no_entry_point(self):
        graph = StateGraph(TestState)
        graph.add_node("a", lambda state: {"value": 1})
        with pytest.raises(EntryPointNotSetError):
            graph.compile()

    def test_compile_entry_not_registered(self):
        graph = StateGraph(TestState)
        graph.add_node("a", lambda state: {"value": 1})
        graph.set_entry_point("b")
        with pytest.raises(NodeNotFoundError):
            graph.compile()

    def test_compile_orphan_node(self):
        graph = StateGraph(TestState)
        graph.add_node("a", lambda state: {"value": 1})
        graph.add_node("b", lambda state: {"value": 2})
        graph.add_node("orphan", lambda state: {"value": 3})
        graph.set_entry_point("a")
        graph.add_edge("a", "b")
        graph.add_edge("b", END)
        with pytest.raises(OrphanNodeError):
            graph.compile()

    def test_compile_success(self):
        graph = StateGraph(TestState)
        graph.add_node("a", lambda state: {"value": 1})
        graph.set_entry_point("a")
        graph.add_edge("a", END)
        compiled = graph.compile()
        assert compiled is not None
