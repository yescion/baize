"""
Baize 多智能体协作示例

演示主从模式：规划节点分解任务，多个专家节点并行执行，汇总节点整合结果。
"""
from typing import TypedDict, Annotated, List
from operator import add

from Baize import StateGraph, END


class MultiAgentState(TypedDict):
    query: str
    plan: list
    results: Annotated[List[dict], add]
    current_step: int
    summary: str


def planner(state: MultiAgentState) -> dict:
    query = state["query"]
    plan = [
        {"agent": "researcher", "task": f"研究 {query} 的背景"},
        {"agent": "analyst", "task": f"分析 {query} 的数据"},
    ]
    return {"plan": plan, "current_step": 0}


def researcher(state: MultiAgentState) -> dict:
    task = state["plan"][0]["task"]
    return {
        "results": [{"agent": "researcher", "output": f"研究结果：{task} 完成"}],
        "current_step": state["current_step"] + 1,
    }


def analyst(state: MultiAgentState) -> dict:
    task = state["plan"][1]["task"]
    return {
        "results": [{"agent": "analyst", "output": f"分析结果：{task} 完成"}],
        "current_step": state["current_step"] + 1,
    }


def summarizer(state: MultiAgentState) -> dict:
    outputs = [r["output"] for r in state["results"]]
    summary = "汇总报告：\n" + "\n".join(f"  - {o}" for o in outputs)
    return {"summary": summary}


def route_to_agent(state: MultiAgentState) -> str:
    step = state["current_step"]
    plan = state["plan"]
    if step >= len(plan):
        return "summarizer"
    return plan[step]["agent"]


# 构建图
workflow = StateGraph(MultiAgentState)
workflow.add_node("planner", planner)
workflow.add_node("researcher", researcher)
workflow.add_node("analyst", analyst)
workflow.add_node("summarizer", summarizer)

workflow.set_entry_point("planner")
workflow.add_conditional_edges("planner", route_to_agent, {
    "researcher": "researcher",
    "analyst": "analyst",
    "summarizer": "summarizer",
})
workflow.add_conditional_edges("researcher", route_to_agent, {
    "researcher": "researcher",
    "analyst": "analyst",
    "summarizer": "summarizer",
})
workflow.add_conditional_edges("analyst", route_to_agent, {
    "researcher": "researcher",
    "analyst": "analyst",
    "summarizer": "summarizer",
})
workflow.add_edge("summarizer", END)

graph = workflow.compile()

if __name__ == "__main__":
    result = graph.invoke({
        "query": "贵州茅台2024年报",
        "plan": [],
        "results": [],
        "current_step": 0,
        "summary": "",
    })

    print(result["summary"])
