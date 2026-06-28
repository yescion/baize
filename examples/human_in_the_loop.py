"""
Baize 人在循环（Human-in-the-Loop）示例

演示 interrupt/resume 机制：在关键决策点暂停图执行，等待用户输入后继续。
"""
from typing import TypedDict, Annotated, List
from operator import add

from Baize import StateGraph, END, InMemorySaver, Command
from Baize.types import interrupt
from Baize.errors import GraphInterrupt


class ApprovalState(TypedDict):
    messages: Annotated[List[str], add]
    amount: float
    approved: bool


def prepare_transaction(state: ApprovalState) -> dict:
    return {
        "messages": [f"准备交易：金额 ¥{state['amount']}"],
    }


def ask_approval(state: ApprovalState) -> dict:
    answer = interrupt({
        "question": f"是否批准 ¥{state['amount']} 的交易？",
        "options": ["approve", "reject"],
    })
    approved = answer == "approve"
    return {
        "messages": [f"用户选择：{answer}"],
        "approved": approved,
    }


def execute_transaction(state: ApprovalState) -> dict:
    if state["approved"]:
        return {"messages": [f"交易 ¥{state['amount']} 已执行"]}
    return {"messages": ["交易已取消"]}


# 构建图
workflow = StateGraph(ApprovalState)
workflow.add_node("prepare", prepare_transaction)
workflow.add_node("approve", ask_approval)
workflow.add_node("execute", execute_transaction)

workflow.set_entry_point("prepare")
workflow.add_edge("prepare", "approve")
workflow.add_edge("approve", "execute")
workflow.add_edge("execute", END)

checkpointer = InMemorySaver()
graph = workflow.compile(checkpointer=checkpointer)

if __name__ == "__main__":
    config = {"configurable": {"thread_id": "transaction-001"}}

    print("=== 第一阶段：提交交易 ===")
    try:
        result = graph.invoke(
            {"messages": [], "amount": 50000.0, "approved": False},
            config=config,
        )
    except GraphInterrupt as e:
        print(f"图已暂停，等待用户输入：{e.value}")

    print("\n=== 第二阶段：用户批准 ===")
    result = graph.invoke(Command(resume="approve"), config=config)

    print("\n最终结果：")
    for msg in result["messages"]:
        print(f"  {msg}")
    print(f"  已批准: {result['approved']}")
