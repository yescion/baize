import pytest
from typing import TypedDict, Annotated, List
from operator import add

from Baize.state.base import extract_schema_info, initialize_state


class SimpleState(TypedDict):
    query: str
    count: int


class StateWithReducer(TypedDict):
    messages: Annotated[List[dict], add]
    query: str


class TestExtractSchemaInfo:
    def test_simple_typed_dict(self):
        info = extract_schema_info(SimpleState)
        assert "query" in info
        assert "count" in info
        assert info["query"].reducer is None
        assert info["count"].reducer is None

    def test_with_reducer(self):
        info = extract_schema_info(StateWithReducer)
        assert info["messages"].reducer is add
        assert info["query"].reducer is None


class TestInitializeState:
    def test_simple_init(self):
        state = initialize_state(SimpleState, {"query": "hello", "count": 5})
        assert state == {"query": "hello", "count": 5}

    def test_reducer_field_default(self):
        state = initialize_state(StateWithReducer, {"query": "test"})
        assert state["query"] == "test"
        assert state["messages"] == []

    def test_partial_input(self):
        state = initialize_state(SimpleState, {"query": "hello"})
        assert state["query"] == "hello"
        assert "count" not in state
