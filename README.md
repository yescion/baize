# Baize 使用文档

## 安装

```bash
# 基础安装
pip install -e .

# 安装 CLI 工具依赖
pip install -e ".[cli]"

# 安装 LangChain 集成
pip install -e ".[langchain]"

# 安装所有可选依赖
pip install -e ".[all]"
```

---

## 快速开始

### 基本概念

Baize 将 Agent 的运行抽象为状态图（StateGraph），由三个核心组件构成：

- **State（状态）**：节点间共享的数据结构
- **Nodes（节点）**：执行业务逻辑的 Python 函数
- **Edges（边）**：决定节点间流转方向的规则

### 最小示例

```python
from typing import TypedDict
from Baize import StateGraph, END

# 1. 定义状态
class MyState(TypedDict):
    value: int

# 2. 定义节点函数
def add_one(state: MyState) -> dict:
    return {"value": state["value"] + 1}

# 3. 构建图
graph = StateGraph(MyState)
graph.add_node("add", add_one)
graph.set_entry_point("add")
graph.add_edge("add", END)

# 4. 编译并执行
app = graph.compile()
result = app.invoke({"value": 0})
print(result)  # {"value": 1}
```

---

## 状态定义

### 使用 TypedDict

```python
from typing import TypedDict, Annotated, List
from operator import add

class AgentState(TypedDict):
    messages: Annotated[List[dict], add]  # 使用 add reducer，追加而非覆盖
    query: str                            # 无 reducer，后写入覆盖
    step: int
```

### 使用 Pydantic BaseModel

```python
from pydantic import BaseModel

class AgentState(BaseModel):
    messages: list[dict] = []
    query: str = ""
    step: int = 0
```

### Reducer 函数

Reducer 决定了多个节点对同一字段更新时的合并方式：

```python
from typing import Annotated
from operator import add

# 列表追加
messages: Annotated[list, add]

# 自定义 reducer：字典合并
def merge_dict(left: dict, right: dict) -> dict:
    return {**left, **right}

results: Annotated[dict, merge_dict]
```

无 Reducer 时，默认行为是 last-write-wins（后写覆盖）。

---

## 节点

节点是普通的 Python 函数，接收当前状态，返回部分状态更新：

```python
def my_node(state: AgentState) -> dict:
    # 读取状态
    query = state["query"]
    # 执行逻辑
    result = process(query)
    # 返回部分更新
    return {"messages": [{"role": "assistant", "content": result}], "step": state["step"] + 1}
```

### 异步节点

```python
async def async_node(state: AgentState) -> dict:
    result = await call_api(state["query"])
    return {"messages": [{"role": "assistant", "content": result}]}
```

### 使用 Store（长期记忆）

节点可以通过第二个参数访问 Store：

```python
def node_with_memory(state: AgentState, store) -> dict:
    # 读取记忆
    prefs = store.get(("user", "123"), "preferences")
    # 写入记忆
    store.put(("user", "123"), "preferences", {"theme": "dark"})
    return {}
```

---

## 边

### 固定边

```python
graph.add_edge("node_a", "node_b")       # a 完成后固定进入 b
graph.add_edge("node_b", END)             # b 完成后结束
```

### 条件边

```python
def router(state: AgentState) -> str:
    if state["step"] >= 3:
        return END
    if state["need_search"]:
        return "search"
    return "respond"

graph.add_conditional_edges(
    "agent",           # 源节点
    router,            # 路由函数，返回目标节点名称
    {                  # 可选映射
        "search": "search_node",
        "respond": "respond_node",
        END: END,
    }
)
```

---

## 编译与执行

### 编译

```python
# 基础编译
app = graph.compile()

# 带检查点（支持状态持久化和恢复）
from Baize import InMemorySaver
app = graph.compile(checkpointer=InMemorySaver())

# 带长期记忆
from Baize import InMemoryStore
app = graph.compile(store=InMemoryStore())

# 限制最大超步数（防止死循环）
app = graph.compile(max_supersteps=50)
```

### 执行方式

```python
# 同步执行，返回最终状态
result = app.invoke({"query": "hello"})

# 流式执行，逐步输出每个节点的更新
for node_name, updates in app.stream({"query": "hello"}):
    print(f"[{node_name}] {updates}")

# 异步执行
result = await app.ainvoke({"query": "hello"})

# 异步流式
async for node_name, updates in app.astream({"query": "hello"}):
    print(f"[{node_name}] {updates}")
```

---

## 检查点与会话持久化

检查点让图可以在多次调用间保留状态（如多轮对话）：

```python
from Baize import StateGraph, END, InMemorySaver

checkpointer = InMemorySaver()
app = graph.compile(checkpointer=checkpointer)

# 通过 thread_id 标识一个会话
config = {"configurable": {"thread_id": "user-session-001"}}

# 第一轮
result = app.invoke({"messages": [{"role": "user", "content": "你好"}]}, config=config)

# 第二轮，自动恢复之前的状态
result = app.invoke({"messages": [{"role": "user", "content": "继续"}]}, config=config)
```

### 查看历史状态

```python
# 获取当前状态
state = app.get_state(config)

# 获取历史状态列表（时间旅行）
history = app.get_state_history(config, limit=5)
```

### 生产环境检查点器

```python
# PostgreSQL
from Baize.checkpoint.postgres import PostgresSaver
checkpointer = PostgresSaver.from_conn_string("postgresql://user:pass@localhost/db")

# DynamoDB
from Baize.checkpoint.dynamodb import DynamoDBSaver
checkpointer = DynamoDBSaver.from_table("baize_checkpoints", region="us-east-1")
```

---

## 人机协同（Human-in-the-Loop）

使用 `interrupt` 函数在关键节点暂停执行，等待用户输入：

```python
from Baize import StateGraph, END, InMemorySaver, Command
from Baize.types import interrupt
from Baize.errors import GraphInterrupt

def approval_node(state):
    # 暂停执行，向客户端传递提示信息
    answer = interrupt({"question": "是否批准？", "options": ["yes", "no"]})
    # 用户恢复后，answer 是用户传入的值
    return {"approved": answer == "yes"}

graph = StateGraph(MyState)
graph.add_node("approve", approval_node)
graph.set_entry_point("approve")
graph.add_edge("approve", END)

checkpointer = InMemorySaver()
app = graph.compile(checkpointer=checkpointer)
config = {"configurable": {"thread_id": "session-1"}}

# 第一次调用 — 图在 interrupt 处暂停
try:
    result = app.invoke({"approved": False}, config=config)
except GraphInterrupt as e:
    print(f"等待用户输入: {e.value}")

# 用户决策后恢复执行
result = app.invoke(Command(resume="yes"), config=config)
print(result["approved"])  # True
```

---

## 循环控制

通过条件边实现循环，并用状态计数器防止无限循环：

```python
def worker(state):
    return {"value": state["value"] + 1}

def should_continue(state) -> str:
    if state["value"] >= 10:
        return END
    return "worker"

graph = StateGraph(MyState)
graph.add_node("worker", worker)
graph.set_entry_point("worker")
graph.add_conditional_edges("worker", should_continue, {"worker": "worker", END: END})

app = graph.compile()
result = app.invoke({"value": 0})
# result["value"] == 10
```

---

## 子图

将一个编译好的图嵌入另一个图中作为节点：

```python
from Baize import StateGraph, END
from Baize.subgraph import SubgraphWrapper

# 定义子图
child = StateGraph(ChildState)
child.add_node("process", process_fn)
child.set_entry_point("process")
child.add_edge("process", END)
child_compiled = child.compile()

# 包装为子图节点（可选 input/output 映射）
wrapper = SubgraphWrapper(
    child_compiled,
    input_mapper=lambda state: {"input": state["data"]},
    output_mapper=lambda result: {"result": result["output"]},
)

# 在父图中使用
parent = StateGraph(ParentState)
parent.add_node("sub_task", wrapper)
parent.set_entry_point("sub_task")
parent.add_edge("sub_task", END)
```

---

## 预置节点

### ToolNode

自动处理工具调用的预置节点：

```python
from Baize.prebuilt import ToolNode, tool

@tool
def search(query: str) -> str:
    """搜索网络"""
    return f"搜索结果: {query}"

@tool
def calculate(expression: str) -> str:
    """计算数学表达式"""
    return str(eval(expression))

tool_node = ToolNode([search, calculate])
```

ToolNode 从 state 的 `messages` 中读取最后一条消息的 `tool_calls`，执行对应工具，将结果追加到 messages。

### create_react_agent

快速创建 ReAct 模式的 Agent：

```python
from Baize.prebuilt import create_react_agent, tool

@tool
def search(query: str) -> str:
    """搜索"""
    return f"结果: {query}"

def my_model(messages):
    # 你的 LLM 调用逻辑
    return {"role": "assistant", "content": "response"}

agent = create_react_agent(model=my_model, tools=[search])
result = agent.invoke({"messages": [{"role": "user", "content": "搜索天气"}]})
```

---

## 长期记忆（Store）

Store 提供跨会话的持久化键值存储：

```python
from Baize import StateGraph, InMemoryStore, END

store = InMemoryStore()
app = graph.compile(store=store)

# 在节点函数中使用 store
def my_node(state, store):
    # 按命名空间 + 键 读取
    item = store.get(("user", "u123"), "profile")

    # 写入
    store.put(("user", "u123"), "profile", {"name": "Alice", "lang": "zh"})

    # 搜索（带过滤）
    results = store.search(("user", "u123"), filter={"lang": "zh"}, limit=10)

    return {}
```

---

## CLI 工具

### 配置文件 baize.json

```json
{
  "dependencies": ["."],
  "graphs": {
    "my_agent": "./src/agent.py:graph"
  },
  "env": {
    "OPENAI_API_KEY": "${OPENAI_API_KEY}"
  },
  "port": 8000
}
```

### 命令

```bash
# 启动开发服务器（热重载）
baize dev

# 指定端口和主机
baize dev --host 0.0.0.0 --port 9000

# 构建 Docker 镜像
baize build --tag my-agent:v1

# 启动类生产环境
baize up

# 强制重建容器
baize up --recreate

# 部署到生产环境
baize deploy --target production
```

### 开发服务器 API

启动 `baize dev` 后，可通过 HTTP 调用图：

```bash
# 查看可用图
GET http://localhost:8000/

# 调用图
POST http://localhost:8000/graphs/my_agent/invoke
Content-Type: application/json
{"query": "hello"}

# 流式调用
POST http://localhost:8000/graphs/my_agent/stream
Content-Type: application/json
{"query": "hello"}
```

---

## LangChain 集成

Baize 可选地与 LangChain 生态集成：

```python
# 安装: pip install baize-graph[langchain]

from langchain_core.tools import tool as lc_tool
from Baize.integrations.langchain import adapt_langchain_tool, LangChainToolNode

@lc_tool
def search(query: str) -> str:
    """搜索工具"""
    return f"结果: {query}"

# 方式一：适配单个工具
baize_tool = adapt_langchain_tool(search)

# 方式二：使用 LangChainToolNode
tool_node = LangChainToolNode([search])
```

### 消息格式转换

```python
from Baize.integrations.langchain import to_baize_messages, to_langchain_messages
from langchain_core.messages import HumanMessage

# LangChain -> Baize
lc_msgs = [HumanMessage(content="你好")]
baize_msgs = to_baize_messages(lc_msgs)
# [{"role": "user", "content": "你好"}]

# Baize -> LangChain
baize_msgs = [{"role": "user", "content": "你好"}]
lc_msgs = to_langchain_messages(baize_msgs)
# [HumanMessage(content="你好")]
```

---

## 运行示例

项目附带三个示例，展示核心功能：

```bash
# 简单聊天机器人 — 演示基本节点、边、条件分支、循环
python examples/simple_chatbot.py

# 多智能体协作 — 演示规划-路由-执行-汇总模式
python examples/multi_agent.py

# 人在循环 — 演示 interrupt/resume 审批流程
python examples/human_in_the_loop.py
```

---

## 完整架构模式示例：规划-执行-验证

```python
from typing import TypedDict, Annotated, List
from operator import add
from Baize import StateGraph, END

class PlanState(TypedDict):
    query: str
    plan: list
    results: Annotated[List[str], add]
    current_step: int
    verified: bool

def planner(state):
    return {
        "plan": ["step1", "step2", "step3"],
        "current_step": 0,
    }

def executor(state):
    step = state["plan"][state["current_step"]]
    return {
        "results": [f"{step} done"],
        "current_step": state["current_step"] + 1,
    }

def verifier(state):
    all_done = state["current_step"] >= len(state["plan"])
    return {"verified": all_done}

def route(state) -> str:
    if state["current_step"] < len(state["plan"]):
        return "executor"
    return "verifier"

def after_verify(state) -> str:
    if state["verified"]:
        return END
    return "planner"

graph = StateGraph(PlanState)
graph.add_node("planner", planner)
graph.add_node("executor", executor)
graph.add_node("verifier", verifier)
graph.set_entry_point("planner")
graph.add_conditional_edges("planner", route, {"executor": "executor", "verifier": "verifier"})
graph.add_conditional_edges("executor", route, {"executor": "executor", "verifier": "verifier"})
graph.add_conditional_edges("verifier", after_verify, {END: END, "planner": "planner"})

app = graph.compile()
result = app.invoke({"query": "do task", "plan": [], "results": [], "current_step": 0, "verified": False})
print(result["results"])
# ['step1 done', 'step2 done', 'step3 done']
```

---

## API 速查

| 类/函数 | 说明 |
|---------|------|
| `StateGraph(schema)` | 创建状态图构建器 |
| `.add_node(name, fn)` | 添加节点 |
| `.add_edge(src, dst)` | 添加固定边 |
| `.add_conditional_edges(src, fn, mapping)` | 添加条件边 |
| `.set_entry_point(name)` | 设置入口节点 |
| `.compile(checkpointer, store, max_supersteps)` | 编译图 |
| `CompiledGraph.invoke(input, config)` | 同步执行 |
| `CompiledGraph.ainvoke(input, config)` | 异步执行 |
| `CompiledGraph.stream(input, config)` | 流式执行 |
| `CompiledGraph.astream(input, config)` | 异步流式 |
| `CompiledGraph.get_state(config)` | 获取当前状态 |
| `interrupt(value)` | 暂停图执行 |
| `Command(resume=value)` | 恢复图执行 |
| `InMemorySaver()` | 内存检查点器 |
| `InMemoryStore()` | 内存存储 |
| `ToolNode(tools)` | 工具执行节点 |
| `@tool` | 工具装饰器 |
| `SubgraphWrapper(compiled, input_mapper, output_mapper)` | 子图包装 |
| `END` | 结束标记 |
