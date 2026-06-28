import pytest
from typing import TypedDict, Annotated, List
from operator import add

from Baize import StateGraph, END, InMemorySaver, Command
from Baize.types import interrupt
from Baize.errors import GraphInterrupt


class ApprovalState(TypedDict):
    messages: Annotated[List[str], add]
    approved: bool


class TestInterrupt:
    def test_interrupt_pauses_execution(self):
        checkpointer = InMemorySaver()

        def ask_approval(state):
            answer = interrupt({"msg": "Please approve"})
            return {"messages": [f"Got: {answer}"], "approved": answer == "yes"}

        graph = StateGraph(ApprovalState)
        graph.add_node("ask", ask_approval)
        graph.set_entry_point("ask")
        graph.add_edge("ask", END)

        compiled = graph.compile(checkpointer=checkpointer)
        config = {"configurable": {"thread_id": "approval-test"}}

        with pytest.raises(GraphInterrupt) as exc:
            compiled.invoke({"messages": [], "approved": False}, config=config)

        assert exc.value.value == {"msg": "Please approve"}

    def test_resume_with_value(self):
        checkpointer = InMemorySaver()

        def ask_approval(state):
            answer = interrupt({"msg": "Please approve"})
            return {"messages": [f"Got: {answer}"], "approved": answer == "yes"}

        graph = StateGraph(ApprovalState)
        graph.add_node("ask", ask_approval)
        graph.set_entry_point("ask")
        graph.add_edge("ask", END)

        compiled = graph.compile(checkpointer=checkpointer)
        config = {"configurable": {"thread_id": "resume-test"}}

        with pytest.raises(GraphInterrupt):
            compiled.invoke({"messages": [], "approved": False}, config=config)

        result = compiled.invoke(Command(resume="yes"), config=config)
        assert result["approved"] is True
        assert "Got: yes" in result["messages"]

    def test_resume_with_rejection(self):
        checkpointer = InMemorySaver()

        def ask_approval(state):
            answer = interrupt("confirm?")
            return {"messages": [answer], "approved": answer == "approve"}

        graph = StateGraph(ApprovalState)
        graph.add_node("ask", ask_approval)
        graph.set_entry_point("ask")
        graph.add_edge("ask", END)

        compiled = graph.compile(checkpointer=checkpointer)
        config = {"configurable": {"thread_id": "reject-test"}}

        with pytest.raises(GraphInterrupt):
            compiled.invoke({"messages": [], "approved": False}, config=config)

        result = compiled.invoke(Command(resume="reject"), config=config)
        assert result["approved"] is False
