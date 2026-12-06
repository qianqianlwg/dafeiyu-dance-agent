# Agent 系统 — 分类清单（Layer B）

> **所属分类：** agents **上级入口：** `../knowledge-catalog.md`
> 本文件列出该分类下所有条目的摘要，找到目标后再读对应 TK-*.md 完整内容。

---

## 条目清单

| ID | 标题 | 文件 | 成熟度 | 标签 | 一句话摘要 |
|----|------|------|--------|------|-----------|
| TK-011 | Agent 总览 | `TK-011-Agent总览.md` | ✅ 稳定 | `#总览` `#工厂` `#类型` | Agent 类型清单、AgentFactory 工作机制、类型注册扩展 |
| TK-012 | BaseAgent 抽象基类 | `TK-012-BaseAgent抽象基类.md` | ✅ 稳定 | `#抽象` `#接口` `#流式` | 统一接口：build_graph、compile、chat、stream_chat、_extract_text |
| TK-013 | SimpleAgent | `TK-013-SimpleAgent.md` | ✅ 稳定 | `#simple` `#最简` | 最简 Agent：agent 节点 + ToolNode + tools_condition |
| TK-014 | ReActAgent | `TK-014-ReActAgent.md` | ✅ 稳定 | `#react` `#推理` `#多节点` | ReAct 模式：reasoner → tools 循环、多步推理 |
| TK-015 | ChatAgent / PlannerAgent | `TK-015-ChatAgent-PlannerAgent.md` | ✅ 稳定 | `#chat` `#planner` `#对话` `#规划` | ChatAgent 对话式交互、PlannerAgent 规划-执行模式 |
| TK-016 | KBBuilderAgent | `TK-016-KBBuilderAgent.md` | 🟡 新增 | `#planner` `#知识库` `#Schema扫描` `#MD` | 扫描数据库全部表、生成 Markdown 知识库（docs-knowledge/db/）|
| TK-017 | DataAnalysisAgent | `TK-017-DataAnalysisAgent.md` | 🟡 新增 | `#react` `#数据分析` `#安全查询` `#知识库消费` | 消费 KB 知识库，对自然语言问题执行安全结构化查询 |

---

## 快速定位指引

- **新增 Agent 类型** → TK-011（了解注册机制）+ TK-012（了解接口规范）
- **理解流式输出机制** → TK-012（stream_chat 方法）
- **调试 Agent 工具调用** → TK-013（SimpleAgent，最简单场景复现）
- **排查多步推理问题** → TK-014（ReActAgent）
- **构建 / 重建数据库知识库** → TK-016（KBBuilderAgent）
- **组织数据分析 / 自然语言查询** → TK-017（DataAnalysisAgent）

---

## Agent 类型速查

| 类型 | 配置 type 值 | 复杂度 | 适用场景 |
|------|------------|--------|---------|
| SimpleAgent | `simple` | ★☆☆ | 单轮问答 + 简单工具调用 |
| ReActAgent | `react` | ★★★ | 多步推理 + 工具链调用 |
| ChatAgent | `chat` | ★★☆ | 多轮对话 + 上下文保持 |
| PlannerAgent | `planner` | ★★★★ | 复杂任务分解 + 分步执行 |
| KBBuilderAgent | `planner` (kb_builder.yaml) | ★★★★ | 数据库 Schema 扫描 + MD 知识库生成 |
| DataAnalysisAgent | `react` (data_analysis.yaml) | ★★★ | 自然语言 → 安全数据库查询与分析 |

---

## Agent 工厂与类型注册

```python
# src/agents/factory.py
_AGENT_TYPES: dict[str, type[BaseAgent]] = {
    "simple": SimpleAgent,
    "react": ReActAgent,
    "chat": ChatAgent,
    "planner": PlannerAgent,
}

# 扩展：注册自定义 Agent 类型
AgentFactory.register_type("my_agent", MyAgentClass)
```
