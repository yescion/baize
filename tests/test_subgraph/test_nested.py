import pytest
from typing import TypedDict

from Baize import StateGraph, END
from Baize.subgraph import SubgraphWrapper
from Baize.errors import GraphNestingError


class ParentState(TypedDict):
    input_val: int
    result: int


class ChildState(TypedDict):
    input_val: int
    result: int


class TestSubgraph:
    def test_subgraph_as_node(self):
        child = StateGraph(ChildState)
        child.add_node("double", lambda state: {"result": state["input_val"] * 2})
        child.set_entry_point("double")
        child.add_edge("double", END)
        child_compiled = child.compile()

        wrapper = SubgraphWrapper(child_compiled)

        parent = StateGraph(ParentState)
        parent.add_node("prepare", lambda state: {"input_val": state["input_val"] + 1})
        parent.add_node("sub", wrapper)
        parent.set_entry_point("prepare")
        parent.add_edge("prepare", "sub")
        parent.add_edge("sub", END)

        compiled = parent.compile()
        result = compiled.invoke({"input_val": 4, "result": 0})
        assert result["result"] == 10  # (4+1)*2

    def test_subgraph_with_mappers(self):
        child = StateGraph(ChildState)
        child.add_node("triple", lambda state: {"result": state["input_val"] * 3})
        child.set_entry_point("triple")
        child.add_edge("triple", END)
        child_compiled = child.compile()

        wrapper = SubgraphWrapper(
            child_compiled,
            input_mapper=lambda state: {"input_val": state["input_val"], "result": 0},
            output_mapper=lambda result: {"result": result["result"]},
        )

        parent = StateGraph(ParentState)
        parent.add_node("sub", wrapper)
        parent.set_entry_point("sub")
        parent.add_edge("sub", END)

        compiled = parent.compile()
        result = compiled.invoke({"input_val": 3, "result": 0})
        assert result["result"] == 9

    def test_nesting_depth_limit(self):
        def build_chain(depth: int):
            inner = StateGraph(ChildState)
            inner.add_node("noop", lambda state: {"result": state["input_val"]})
            inner.set_entry_point("noop")
            inner.add_edge("noop", END)
            compiled = inner.compile()

            for _ in range(depth):
                outer = StateGraph(ChildState)
                wrapper = SubgraphWrapper(compiled, max_depth=3)
                outer.add_node("sub", wrapper)
                outer.set_entry_point("sub")
                outer.add_edge("sub", END)
                compiled = outer.compile()

            return compiled

        deep_graph = build_chain(4)
        with pytest.raises(GraphNestingError):
            deep_graph.invoke({"input_val": 1, "result": 0})
