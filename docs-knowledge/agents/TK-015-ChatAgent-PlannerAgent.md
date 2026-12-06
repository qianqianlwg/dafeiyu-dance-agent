# TK-015 · ChatAgent / PlannerAgent（Layer C）

**所属分类：** agents **上级：** `catalog.md`
**标签：** `#chat` `#planner` `#对话` `#规划`
**成熟度：** ✅ 稳定
**源文件引用：** `src/agents/chat_agent.py` · `src/agents/planner_agent.py` · `src/nodes/planner_nodes.py`

---

## ChatAgent

### 概述

ChatAgent 专注于多轮对话场景，通过 LangGraph 的状态管理维持对话历史，适合需要上下文连贯性的交互场景。

### 图结构

```
START → chat_node → END
               ↓
             END
```

ChatAgent 使用 `MessagesState` 自动管理对话历史，通过 `add_messages` reducer 实现消息追加。

### 特点

- 使用 `MessagesState` 自动管理对话历史
- 系统提示词包含工具描述
- 支持工具调用（通过 `llm.bind_tools`）
- 适合多轮问答场景

### 关键实现

```python
class ChatAgent(BaseAgent):
    def build_graph(self) -> StateGraph:
        graph = StateGraph(MessagesState)
        graph.add_node("chat", self._chat_node)
        graph.add_edge(START, "chat")
        graph.add_conditional_edges("chat", tools_condition, {
            "tools": "tools",
            END: END,
        })
        graph.add_node("tools", ToolNode(self.tools))
        graph.add_edge("tools", "chat")
        return graph
```

---

## PlannerAgent

### 概述

PlannerAgent 实现规划-执行模式，先将复杂任务分解为步骤，然后逐步执行。适合需要结构化思维的复杂场景。

### 图结构

```
START → planner → executor → END
                      ↓
                    END
```

### 规划-执行模式

1. **Plan（规划）**：LLM 将任务分解为有序步骤
2. **Execute（执行）**：按步骤依次执行，可调用工具
3. **Review（审查）**：检查结果是否满足要求

### 特点

- 显式的规划步骤
- 可追溯执行过程
- 适合复杂任务分解
- 可扩展审查节点

### 关键实现

```python
class PlannerAgent(BaseAgent):
    def build_graph(self) -> StateGraph:
        graph = StateGraph(AgentState)
        graph.add_node("planner", planner_node)
        graph.add_node("executor", executor_node)
        graph.add_node("reviewer", reviewer_node)
        graph.add_edge(START, "planner")
        graph.add_edge("planner", "executor")
        graph.add_conditional_edges("executor", self._route_after_execute)
        graph.add_edge("reviewer", END)
        return graph
```

---

## 对比

| 特性 | ChatAgent | PlannerAgent |
|------|-----------|--------------|
| 主要场景 | 多轮对话 | 复杂任务分解 |
| 状态类型 | MessagesState | AgentState |
| 核心模式 | 对话循环 | 规划→执行→审查 |
| 节点数 | 2-3 | 3+ |
| 复杂度 | ★★☆ | ★★★★ |
| 适用 | 问答助手 | 任务编排 |
