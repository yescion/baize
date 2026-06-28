# Baize 框架设计开发文档


## 一、概述

### 1.1 框架定位

Baize 是 LangChain 生态中的低层级智能体编排框架，专门解决复杂 AI 应用中多智能体协作、长期运行状态管理、循环流程控制等核心问题。其核心思路是将 Agent 的运行抽象为**状态图（StateGraph）** ：图上有节点、有边，以及一块在所有节点之间流转的“公共黑板”——状态（State）。

### 1.2 设计哲学

Baize 的底层图算法使用**消息传递**来定义通用程序，受 Google Pregel 图计算模型启发，程序以离散的 **“超步（Superstep）”** 进行。在每一个超步中，所有活跃节点并行执行，完成后将消息传递给下一组节点。

框架的技术演进经历了三个阶段：概念验证阶段（基于 Pregel 模型）、生态融合阶段（与 LangChain 深度集成）、企业级成熟阶段（1.0.7 版本强化持久执行与人在循环特性）。


## 二、核心概念

Baize 的核心由三个基本组件构成：

| 组件 | 定义 | 本质 |
|------|------|------|
| **State（状态）** | 共享数据结构，表示应用的当前快照 | 任意 Python 类型（TypedDict / Pydantic BaseModel） |
| **Nodes（节点）** | 编码 Agent 逻辑的 Python 函数 | 接收 State 作为输入，返回更新后的 State |
| **Edges（边）** | 决定接下来执行哪个 Node 的函数 | 条件分支或固定转换 |

> **简而言之：节点完成工作，边指示下一步该做什么。**


## 三、状态（State）

### 3.1 状态定义

定义图时，首先要定义 State。State 包含图的**模式（Schema）** 以及指定如何应用状态更新的 **Reducer 函数**。

```python
from typing import TypedDict, List, Annotated
from operator import add

class AgentState(TypedDict):
    # 基础字段
    messages: Annotated[List[dict], add]  # 使用 add reducer 追加消息
    user_query: str
    current_step: int
    plan: list
    results: dict
    need_replan: bool
```

### 3.2 Reducer 函数

Reducer 函数用于聚合多个节点对同一状态键的更新。其签名为：

```
(left: Value, right: UpdateValue) -> Value
```

常用内置 Reducer：
- `operator.add`：适用于列表追加
- `operator.setitem`：适用于字典合并
- 自定义 Reducer：实现复杂聚合逻辑

### 3.3 状态模式

支持使用 **TypedDict** 或 **Pydantic BaseModel** 定义状态模式。推荐使用 TypedDict 作为主要文档化方式。

```python
from pydantic import BaseModel

class AgentState(BaseModel):
    messages: list[dict] = []
    user_query: str = ""
    current_step: int = 0
```


## 四、节点（Nodes）

### 4.1 节点定义

节点是编码 Agent 逻辑的 Python 函数，接收当前 State 作为输入，执行计算后返回更新后的 State。

```python
def my_node(state: AgentState) -> dict:
    # 读取当前状态
    query = state["user_query"]
    
    # 执行业务逻辑
    result = do_something(query)
    
    # 返回状态更新（部分更新）
    return {"results": result, "current_step": state["current_step"] + 1}
```

### 4.2 节点类型

Baize 支持多种节点类型：

| 节点类型 | 用途 | 执行模式 |
|----------|------|----------|
| LLM 调用节点 | 调用大模型进行推理 | 同步/异步 |
| 规则引擎节点 | 执行确定性业务规则 | 同步 |
| 工具节点（ToolNode） | 执行工具调用 | 同步/异步 |
| 子图节点 | 嵌套执行子图 | 同步/异步 |
| 外部 API 集成节点 | 调用外部服务 | 异步 |

### 4.3 预置节点：ToolNode

Baize 提供 `ToolNode` 预置节点，自动完成“解析参数 → 查找函数 → 执行 → 包装结果”的完整流程。

```python
from Baize.prebuilt import ToolNode
from langchain.tools import tool

@tool
def search(query: str) -> str:
    """搜索工具"""
    return f"搜索结果: {query}"

tools = [search]
tool_node = ToolNode(tools)
```

### 4.4 节点执行模式

- **同步执行**：默认模式，节点依次执行
- **异步执行**：使用 `async def` 定义节点函数
- **并行执行**：同一超步内的多个节点可并行运行


## 五、边（Edges）

### 5.1 普通边（固定转换）

定义节点间的固定转换关系，无条件的流向。

```python
# 从 node_a 固定流向 node_b
graph.add_edge("node_a", "node_b")
```

### 5.2 条件边（条件分支）

根据当前 State 动态决定下一个执行的节点。

```python
def router(state: AgentState) -> str:
    if state["current_step"] >= len(state["plan"]):
        return "finish"
    task = state["plan"][state["current_step"]]
    return task["agent"]  # 返回目标节点名称

# 添加条件边
graph.add_conditional_edges(
    "planner",           # 源节点
    router,              # 路由函数
    {
        "finish": "end",
        "财报专家": "fundamental_agent",
        "行情专家": "technical_agent",
    }
)
```

### 5.3 入口边与出口边

```python
# 设置图入口
graph.set_entry_point("planner")

# 设置图出口（隐式，返回 "__end__" 即结束）
graph.add_edge("finish_node", "__end__")
```


## 六、StateGraph（状态图）

### 6.1 图初始化

```python
from Baize.graph import StateGraph

# 创建状态图
workflow = StateGraph(AgentState)
```

### 6.2 添加节点

```python
workflow.add_node("planner", planner_function)
workflow.add_node("fundamental_agent", fundamental_analysis)
workflow.add_node("technical_agent", technical_analysis)
```

### 6.3 添加边

```python
# 普通边
workflow.add_edge("planner", "router")

# 条件边
workflow.add_conditional_edges("router", routing_function)
```

### 6.4 编译图

编译时对图结构进行基本检查（如无孤立节点），并可指定运行时参数。

```python
# 基础编译
graph = workflow.compile()

# 带检查点编译
from Baize.checkpoint.memory import InMemorySaver
checkpointer = InMemorySaver()
graph = workflow.compile(checkpointer=checkpointer)
```

### 6.5 图执行

```python
# 同步执行
result = graph.invoke({"user_query": "分析贵州茅台"})

# 流式执行
for event in graph.stream({"user_query": "分析贵州茅台"}):
    print(event)

# 异步执行
result = await graph.ainvoke({"user_query": "分析贵州茅台"})
```


## 七、子图（Subgraph）

### 7.1 概念

子图是将完整状态图作为**独立节点**嵌入到父图中，形成“图中有图”的嵌套结构。

### 7.2 子图定义

```python
# 定义子图（与普通图定义方式一致）
sub_graph = StateGraph(SubState)
sub_graph.add_node("node_a", func_a)
sub_graph.add_node("node_b", func_b)
sub_graph.set_entry_point("node_a")
sub_graph.add_edge("node_a", "node_b")
sub_graph.add_edge("node_b", "__end__")
sub_graph_compiled = sub_graph.compile()

# 在父图中添加子图作为节点
parent_graph = StateGraph(ParentState)
parent_graph.add_node("sub_task", sub_graph_compiled)  # 子图作为节点
```

### 7.3 父子通信

子图与父图通过标准化接口通信：

| 通信方式 | 实现机制 | 适用场景 |
|----------|----------|----------|
| 状态传递 | 通过输入/输出映射 | 需要传递中间计算结果 |
| 事件触发 | 发布/订阅模式 | 异步通知机制 |
| 上下文注入 | 依赖注入框架 | 全局配置共享 |

```python
# 配置子图调用节点
parent_graph.add_node(
    "call_sub",
    sub_graph_compiled,
    input_mapper=lambda state: {"input": state["data"]},
    output_mapper=lambda sub_result: {"result": sub_result["output"]}
)
```

### 7.4 嵌套约束

- 避免循环依赖（子图 A 调用 B，B 又调用 A）
- 嵌套深度建议不超过 5 层
- 每个子图必须有明确的退出条件


## 八、检查点（Checkpoint）与持久化

### 8.1 概念

Baize 内置持久化层，通过**检查点器（Checkpointer）** 在每个超步结束时保存图状态的快照。

### 8.2 检查点器类型

| 检查点器 | 存储后端 | 适用场景 |
|----------|----------|----------|
| `InMemorySaver` | 内存 | 开发测试 |
| `PostgresSaver` | PostgreSQL | 生产环境 |
| `DynamoDBSaver` | AWS DynamoDB | AWS 环境 |

### 8.3 使用检查点

```python
from Baize.checkpoint.postgres import PostgresSaver

# 创建 PostgreSQL 检查点器
checkpointer = PostgresSaver.from_conn_string(
    "postgresql://user:pass@localhost/db"
)

# 编译图时传入检查点器
graph = workflow.compile(checkpointer=checkpointer)

# 执行时传入 thread_id
config = {"configurable": {"thread_id": "user_session_123"}}
result = graph.invoke(input_data, config=config)
```

### 8.4 状态恢复

使用相同的 `thread_id` 后续调用时，自动从存储中恢复上次状态。

```python
# 第二轮对话，自动恢复之前的记忆
result = graph.invoke({"messages": [HumanMessage("接着刚才的说")]}, config=config)
```

### 8.5 时间旅行

检查点支持**时间旅行**功能，可将状态回滚到任意历史检查点。


## 九、记忆系统（Memory）

### 9.1 短期记忆（线程级）

由**检查点机制**实现，在同一 `thread_id` 的多次调用间持久化状态。

### 9.2 长期记忆（跨对话）

通过 **Store** 机制实现，用于跨对话或会话保留信息。

```python
from Baize.store.memory import InMemoryStore

# 创建存储
store = InMemoryStore()

# 编译图时传入 store
graph = workflow.compile(store=store)

# 在节点中读写长期记忆
def node_with_memory(state: AgentState, store: Store):
    # 读取长期记忆（按命名空间和键）
    user_pref = store.get(("user", user_id), "preferences")
    
    # 写入长期记忆
    store.put(("user", user_id), "preferences", {"theme": "dark"})
```

长期记忆以 **JSON 文档**形式存储，按**命名空间**和**键**组织。


## 十、人机协同（Human-in-the-Loop）

### 10.1 interrupt 函数

`interrupt` 函数通过暂停图执行并将值传递给客户端，实现人机协同工作流。

```python
from Baize.types import interrupt

def approval_node(state: AgentState):
    # 暂停执行，等待用户输入
    user_approval = interrupt(
        value={"message": "是否批准此交易？", "details": state["proposal"]}
    )
    
    if user_approval == "approved":
        return {"status": "approved"}
    else:
        return {"status": "rejected"}
```

### 10.2 工作流恢复

```python
# 第一次调用，图会在 interrupt 处暂停
result = graph.invoke(input_data, config=config)

# 恢复执行，传入用户输入
result = graph.invoke(
    Command(resume="approved"),
    config=config
)
```

### 10.3 应用场景

- **审批流程**：关键操作需人工确认
- **信息编辑**：在执行前让用户修改内容
- **收集额外上下文**：当 AI 信息不足时请求用户补充


## 十一、循环控制

### 11.1 条件循环

通过条件边实现迭代处理机制：

```python
def should_continue(state: AgentState) -> str:
    if state["current_step"] >= state["max_iterations"]:
        return "end"
    if state.get("task_complete", False):
        return "end"
    return "continue"

graph.add_conditional_edges(
    "worker",
    should_continue,
    {
        "continue": "worker",  # 循环回到自身
        "end": "__end__"
    }
)
```

### 11.2 循环控制参数

- **最大迭代次数**：通过状态中的计数器防止无限循环
- **条件检查**：在每次循环开始前检查退出条件


## 十二、CLI 工具链

### 12.1 命令概览

Baize 提供完整的 CLI 工具链，覆盖开发到部署全流程：

| 命令 | 用途 | 依赖 |
|------|------|------|
| `Baize dev` | 本地开发服务器，支持热重载 | 无需 Docker |
| `Baize build` | 构建生产 Docker 镜像 | Docker |
| `Baize up` | 在 Docker 中启动类生产环境 | Docker |
| `Baize deploy` | 部署到生产环境 | LangSmith 平台 |

### 12.2 配置文件（Baize.json）

```json
{
  "dependencies": ["."],
  "graphs": {
    "my_agent": "./src/agent/graph.py:graph"
  },
  "env": {
    "OPENAI_API_KEY": "${OPENAI_API_KEY}"
  }
}
```

### 12.3 开发工作流

| 阶段 | 工具 | 目的 |
|------|------|------|
| 日常开发 | `Baize dev` | 快速迭代，热重载 |
| 定期验证 | `Baize up` | 测试重大更改 |
| 部署前检查 | `Baize up --recreate` | 全新构建 |
| 生产部署 | `Baize deploy` | 推送到生产环境 |


## 十三、API 参考

### 13.1 StateGraph

```python
class StateGraph(Generic[StateT, ContextT]):
    def __init__(self, state_schema: Type[StateT])
    def add_node(self, name: str, action: Callable) -> Self
    def add_edge(self, from_node: str, to_node: str) -> Self
    def add_conditional_edges(
        self, 
        from_node: str, 
        condition: Callable[[StateT], str],
        mapping: Optional[Dict[str, str]] = None
    ) -> Self
    def set_entry_point(self, node: str) -> Self
    def compile(self, checkpointer=None, store=None) -> CompiledGraph
```

### 13.2 CompiledGraph

```python
class CompiledGraph:
    def invoke(self, input: dict, config: Optional[dict] = None) -> dict
    async def ainvoke(self, input: dict, config: Optional[dict] = None) -> dict
    def stream(self, input: dict, config: Optional[dict] = None) -> Iterator
    async def astream(self, input: dict, config: Optional[dict] = None) -> AsyncIterator
```

### 13.3 interrupt

```python
def interrupt(value: Any) -> Any
    """暂停图执行，返回用户恢复时传入的值。"""
```

### 13.4 检查点器接口

```python
class BaseCheckpointSaver:
    def get(self, config: dict) -> Optional[Checkpoint]
    def put(self, config: dict, checkpoint: Checkpoint) -> None
    def list(self, config: dict, limit: Optional[int] = None) -> Iterator[Checkpoint]
```


## 十四、典型架构模式

### 14.1 规划-执行-验证模式

```
用户输入 → 规划节点 → 验证节点 → (不通过) → 规划节点
                    ↓ (通过)
                路由节点 → 执行节点A → 汇总节点 → 输出
                         → 执行节点B ↗
```

### 14.2 多智能体协作模式

Baize 内置三种协作模式：

| 模式 | 描述 | 适用场景 |
|------|------|----------|
| **主从模式** | 主 Agent 分解任务，从 Agent 执行子任务 | 任务结构清晰 |
| **对等模式** | Agent 通过消息市场自主协商分配 | 灵活协作 |
| **混合模式** | 结合上述两种模式优势 | 复杂场景 |