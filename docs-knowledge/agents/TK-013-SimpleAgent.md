# TK-013 · SimpleAgent（Layer C）

**所属分类：** agents **上级：** `catalog.md`
**标签：** `#simple` `#最简` `#LangGraph`
**成熟度：** ✅ 稳定
**源文件引用：** `src/agents/simple_agent.py` · `src/agents/base.py` · `src/nodes/reasoner.py` · `src/state/agent_state.py`

---

## 概述

SimpleAgent 是最简单的 Agent 实现，展示了 LangGraph 的最小可用模式。适用于单轮问答 + 简单工具调用的场景。

---

## 图结构

```
START → agent (ReasonerNode) → [tools_condition]
                                      ├── tools (ToolNode) → agent
                                      └── END
```

## 关键实现

```python
class SimpleAgent(BaseAgent):
    def build_graph(self) -> StateGraph:
        prompt = self._resolve_prompt()
        llm_with_tools = self.llm.bind_tools(self.tools) if self.tools else self.llm

        reasoner = ReasonerNode(llm_with_tools, prompt)

        graph = StateGraph(SimpleState)    # 使用 SimpleState（继承 MessagesState）
        graph.add_node("agent", reasoner)
        graph.add_node("tools", ToolNode(self.tools))

        graph.add_edge(START, "agent")
        graph.add_conditional_edges("agent", tools_condition)
        graph.add_edge("tools", "agent")

        return graph
```

## 执行流程

```
用户输入 "现在几点？"
    ↓
agent 节点: ReasonerNode 调用 LLM，LLM 决定调用 time 工具
    ↓
tools 节点: ToolNode 执行 get_current_time()，返回结果
    ↓
agent 节点: LLM 根据结果生成回复
    ↓
END: 无 tool_calls，tools_condition 路由到 END
```

---

## 适用场景

- 单轮问答，不需要多步推理
- 工具调用简单，一次调用即可
- 作为新 Agent 类型的参考模板
