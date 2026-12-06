# TK-011 · Agent 总览（Layer C）

**所属分类：** agents **上级：** `catalog.md`
**标签：** `#总览` `#工厂` `#类型`
**成熟度：** ✅ 稳定
**源文件引用：** `src/agents/factory.py` · `src/agents/base.py` · `agent_configs/`

---

## Agent 类型清单

| 类型 | 文件 | 节点数 | 复杂度 | 适用场景 |
|------|------|--------|--------|---------|
| SimpleAgent | `simple_agent.py` | 2 | ★☆☆ | 单轮问答 + 工具调用 |
| ChatAgent | `chat_agent.py` | 2 | ★★☆ | 多轮对话，上下文保持 |
| ReActAgent | `react_agent.py` | 4+ | ★★★ | 多步推理，工具链 |
| PlannerAgent | `planner_agent.py` | 3+ | ★★★★ | 复杂任务分解执行 |

## AgentFactory 工作机制

```
AgentFactory.create(agent_name)
    │
    ├── 1. 获取 AgentConfig（从 ConfigLoader）
    │      └── config.type → 决定使用哪个 Agent 类
    │
    ├── 2. 创建 LLM 实例（通过 LLMClient）
    │      ├── 根据 config.model.provider 获取 ModelProviderConfig
    │      ├── 根据 config.model.model_name 查找 ModelInfo
    │      └── 根据协议（anthropic/openai）创建对应 LLM
    │
    ├── 3. 获取工具列表（从 ToolRegistry）
    │      └── config.tools → get_by_names()
    │
    ├── 4. 实例化 Agent 类
    │      └── agent_cls(config=config, llm=llm, tools=tools)
    │
    └── 5. 编译 LangGraph 图
           └── agent.compile()
```

## 类型注册机制

```python
# src/agents/factory.py
_AGENT_TYPES: dict[str, type[BaseAgent]] = {
    "simple": SimpleAgent,
    "react": ReActAgent,
    "chat": ChatAgent,
    "planner": PlannerAgent,
}
```

新增 Agent 类型只需两步：
1. 创建 Agent 类继承 BaseAgent，实现 `build_graph()` 方法
2. 在 `_AGENT_TYPES` 字典中注册：`AgentFactory.register_type("my_type", MyAgent)`

---

## 配置文件对应关系

| 配置文件 | type 值 | 对应类 |
|---------|---------|--------|
| `agent_configs/simple.yaml` | `simple` | SimpleAgent |
| `agent_configs/chat.yaml` | `chat` | ChatAgent |
| `agent_configs/react.yaml` | `react` | ReActAgent |
| `agent_configs/planner.yaml` | `planner` | PlannerAgent |

---

## Agent 创建示例

```python
loader = ConfigLoader()
loader.load_all()

factory = AgentFactory(loader)
agent = factory.create("react")  # 创建 ReActAgent

# 对话
for chunk in agent.stream_chat("现在几点？"):
    if chunk["type"] == "token":
        print(chunk["content"], end="")
```
