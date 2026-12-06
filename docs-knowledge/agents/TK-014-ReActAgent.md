# TK-014 · ReActAgent（Layer C）

**所属分类：** agents **上级：** `catalog.md`
**标签：** `#react` `#推理` `#多节点` `#多步` `#人工确认`
**成熟度：** ✅ 稳定
**源文件引用：** `src/agents/react_agent.py` · `src/agents/base.py` · `src/nodes/reasoner.py` · `src/nodes/tool_executor.py` · `src/nodes/validator.py` · `src/nodes/human.py` · `src/state/agent_state.py`

---

## 概述

ReActAgent 实现了 Reasoning + Acting 模式，通过 5 节点工作流支持多步推理、工具链调用、验证和人工确认。适用于需要分解任务、逐步执行的复杂场景。

---

## 图结构

```
START → reasoner → [条件判断 should_continue]
                      ├── tools → validator → [条件判断 after_validator] → reasoner (循环)
                      ├── human → END
                      └── END
```

```
START → reasoner ──→ [tool_calls?] ──→ tools ──→ validator ──→ [need_human?] ──→ human → END
                       │                                                       │
                       │                                                       └─→ reasoner
                       │
                       └─→ [human_confirm?] ──→ human → END
                       │
                       └─→ [完成] ──→ END
```

## 5 个节点

| 节点 | 类 | 说明 |
|------|-----|------|
| reasoner | `ReasonerNode` | LLM 推理，决定是否调用工具 |
| tools | `ToolExecutorNode` | 自定义工具执行，记录成功/失败 |
| validator | `ValidatorNode` | 检查工具结果，标记是否需要人工确认 |
| human | `HumanNode` | 等待用户输入 y/n 确认是否继续 |

## 路由逻辑

```python
def should_continue(state) -> Literal["tools", "human", "__end__"]:
    if step_count >= max_steps:           # 步数限制
        return "__end__"
    if last_message.tool_calls:           # 还想调用工具
        return "tools"
    if need_human_confirm:                # 需要人工确认
        return "human"
    return "__end__"                      # 完成

def after_validator(state) -> Literal["human", "reasoner"]:
    if need_human_confirm:
        return "human"
    return "reasoner"                     # 继续推理
```

## 关键实现

```python
class ReActAgent(BaseAgent):
    def build_graph(self) -> StateGraph:
        graph = StateGraph(ReActState)    # 使用 ReActState

        graph.add_node("reasoner", reasoner)
        graph.add_node("tools", tool_executor)
        graph.add_node("validator", validator)
        graph.add_node("human", human)

        graph.add_edge(START, "reasoner")
        graph.add_conditional_edges("reasoner", should_continue)
        graph.add_edge("tools", "validator")
        graph.add_conditional_edges("validator", after_validator)
        graph.add_edge("human", END)

        return graph

    def compile(self, **kwargs):
        # 默认启用 MemorySaver 检查点（支持对话恢复）
        checkpointer = MemorySaver()
        self._compiled = graph.compile(checkpointer=checkpointer)
```

---

## 适用场景

- 需要多步推理的复杂问题
- 需要工具链调用（工具 A 的结果作为工具 B 的输入）
- 需要控制最大步数防止无限循环
- 需要人工确认关键操作（通过 enable_human_confirm 配置）
