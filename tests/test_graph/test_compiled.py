import pytest
from typing import TypedDict, Annotated, List
from operator import add

from Baize import StateGraph, END, InMemorySaver, Command
from Baize.errors import GraphInterrupt, MaxSuperstepsExceeded
from Baize.types import interrupt


class SimpleState(TypedDict):
    value: int


class MessageState(TypedDict):
    messages: Annotated[List[dict], add]
    step: int


class TestCompiledGraphInvoke:
    def test_single_node(self):
        graph = StateGraph(SimpleState)
        graph.add_node("a", lambda state: {"value": state["value"] + 10})
        graph.set_entry_point("a")
        graph.add_edge("a", END)

        compiled = graph.compile()
        result = compiled.invoke({"value": 5})
        assert result["value"] == 15

    def test_linear_chain(self):
        graph = StateGraph(SimpleState)
        graph.add_node("a", lambda state: {"value": state["value"] + 1})
        graph.add_node("b", lambda state: {"value": state["value"] * 2})
        graph.set_entry_point("a")
        graph.add_edge("a", "b")
        graph.add_edge("b", END)

        compiled = graph.compile()
        result = compiled.invoke({"value": 3})
        assert result["value"] == 8  # (3+1)*2

    def test_conditional_edges(self):
        def router(state):
            if state["value"] > 5:
                return "high"
            return "low"

        graph = StateGraph(SimpleState)
        graph.add_node("check", lambda state: state)
        graph.add_node("high_node", lambda state: {"value": 100})
        graph.add_node("low_node", lambda state: {"value": 0})
        graph.set_entry_point("check")
        graph.add_conditional_edges("check", router, {"high": "high_node", "low": "low_node"})
        graph.add_edge("high_node", END)
        graph.add_edge("low_node", END)

        compiled = graph.compile()

        result = compiled.invoke({"value": 10})
        assert result["value"] == 100

        result = compiled.invoke({"value": 2})
        assert result["value"] == 0

    def test_loop_with_counter(self):
        def worker(state):
            return {"value": state["value"] + 1}

        def should_continue(state):
            if state["value"] >= 5:
                return END
            return "worker"

        graph = StateGraph(SimpleState)
        graph.add_node("worker", worker)
        graph.set_entry_point("worker")
        graph.add_conditional_edges("worker", should_continue, {"worker": "worker", END: END})

        compiled = graph.compile()
        result = compiled.invoke({"value": 0})
        assert result["value"] == 5

    def test_reducer_accumulation(self):
        graph = StateGraph(MessageState)
        graph.add_node("a", lambda state: {"messages": [{"role": "a"}], "step": 1})
        graph.add_node("b", lambda state: {"messages": [{"role": "b"}], "step": 2})
        graph.set_entry_point("a")
        graph.add_edge("a", "b")
        graph.add_edge("b", END)

        compiled = graph.compile()
        result = compiled.invoke({"messages": [], "step": 0})
        assert len(result["messages"]) == 2
        assert result["messages"][0]["role"] == "a"
        assert result["messages"][1]["role"] == "b"
        assert result["step"] == 2

    def test_max_supersteps_exceeded(self):
        graph = StateGraph(SimpleState)
        graph.add_node("loop", lambda state: {"value": state["value"] + 1})
        graph.set_entry_point("loop")
        graph.add_edge("loop", "loop")

        compiled = graph.compile(max_supersteps=5)
        with pytest.raises(MaxSuperstepsExceeded):
            compiled.invoke({"value": 0})


class TestCompiledGraphStream:
    def test_stream_events(self):
        graph = StateGraph(SimpleState)
        graph.add_node("a", lambda state: {"value": 1})
        graph.add_node("b", lambda state: {"value": 2})
        graph.set_entry_point("a")
        graph.add_edge("a", "b")
        graph.add_edge("b", END)

        compiled = graph.compile()
        events = list(compiled.stream({"value": 0}))
        assert len(events) == 2
        assert events[0][0] == "a"
        assert events[1][0] == "b"


class TestCheckpointIntegration:
    def test_checkpoint_persist_and_restore(self):
        checkpointer = InMemorySaver()

        graph = StateGraph(MessageState)
        graph.add_node("agent", lambda state: {
            "messages": [{"role": "assistant", "content": f"step {state['step']}"}],
            "step": state["step"] + 1,
        })
        graph.set_entry_point("agent")
        graph.add_edge("agent", END)

        compiled = graph.compile(checkpointer=checkpointer)
        config = {"configurable": {"thread_id": "thread-1"}}

        result = compiled.invoke({"messages": [{"role": "user", "content": "hello"}], "step": 0}, config=config)
        assert result["step"] == 1

        result = compiled.invoke({"messages": [{"role": "user", "content": "world"}], "step": 0}, config=config)
        assert len(result["messages"]) >= 2

    def test_get_state(self):
        checkpointer = InMemorySaver()

        graph = StateGraph(SimpleState)
        graph.add_node("a", lambda state: {"value": 42})
        graph.set_entry_point("a")
        graph.add_edge("a", END)

        compiled = graph.compile(checkpointer=checkpointer)
        config = {"configurable": {"thread_id": "t1"}}

        compiled.invoke({"value": 0}, config=config)
        state = compiled.get_state(config)
        assert state is not None
        assert state["value"] == 42


class TestInterrupt:
    def test_interrupt_and_resume(self):
        checkpointer = InMemorySaver()

        def approval_node(state):
            answer = interrupt({"question": "approve?"})
            return {"value": 100 if answer == "yes" else 0}

        graph = StateGraph(SimpleState)
        graph.add_node("approve", approval_node)
        graph.set_entry_point("approve")
        graph.add_edge("approve", END)

        compiled = graph.compile(checkpointer=checkpointer)
        config = {"configurable": {"thread_id": "t-interrupt"}}

        with pytest.raises(GraphInterrupt) as exc_info:
            compiled.invoke({"value": 0}, config=config)
        assert exc_info.value.value == {"question": "approve?"}

        result = compiled.invoke(Command(resume="yes"), config=config)
        assert result["value"] == 100
