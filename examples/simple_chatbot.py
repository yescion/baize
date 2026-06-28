"""
Baize 简单聊天机器人示例

演示基本的状态图用法：节点、边、条件分支。
"""
from typing import TypedDict, Annotated, List
from operator import add

from Baize import StateGraph, END


class ChatState(TypedDict):
    messages: Annotated[List[dict], add]
    turn_count: int


def greet(state: ChatState) -> dict:
    return {
        "messages": [{"role": "assistant", "content": "你好！有什么可以帮你的？"}],
        "turn_count": state["turn_count"] + 1,
    }


def respond(state: ChatState) -> dict:
    last_msg = state["messages"][-1]["content"] if state["messages"] else ""
    return {
        "messages": [{"role": "assistant", "content": f"你说的是：{last_msg}"}],
        "turn_count": state["turn_count"] + 1,
    }


def router(state: ChatState) -> str:
    if state["turn_count"] >= 3:
        return END
    return "respond"


# 构建图
workflow = StateGraph(ChatState)
workflow.add_node("greet", greet)
workflow.add_node("respond", respond)
workflow.set_entry_point("greet")
workflow.add_edge("greet", "respond")
workflow.add_conditional_edges("respond", router, {"respond": "respond", END: END})

graph = workflow.compile()

if __name__ == "__main__":
    result = graph.invoke({
        "messages": [{"role": "user", "content": "你好"}],
        "turn_count": 0,
    })

    print("最终状态：")
    for msg in result["messages"]:
        print(f"  [{msg['role']}] {msg['content']}")
    print(f"  总轮次: {result['turn_count']}")
