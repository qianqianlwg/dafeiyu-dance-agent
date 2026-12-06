# 架构设计 — 分类清单（Layer B）

> **所属分类：** architecture **上级入口：** `../knowledge-catalog.md`
> 本文件列出该分类下所有条目的摘要，找到目标后再读对应 TK-*.md 完整内容。

---

## 条目清单

| ID | 标题 | 文件 | 成熟度 | 标签 | 一句话摘要 |
|----|------|------|--------|------|-----------|
| TK-001 | 项目总览 | `TK-001-项目总览.md` | ✅ 稳定 | `#入门` `#结构` `#流程` | 项目完整概览：目录结构、核心组件说明、Agent 创建与对话全流程、技术栈 |
| TK-002 | 架构设计 | `TK-002-架构设计.md` | ✅ 稳定 | `#架构` `#分层` `#职责` | 分层架构详解：入口层→配置层→工厂层→Agent层→LLM层→工具层 |
| TK-003 | 组件交互 | `TK-003-组件交互.md` | ✅ 稳定 | `#时序图` `#交互` `#链路` | 启动流程、Agent 创建链路、对话执行时序图 |

---

## 快速定位指引

- **首次了解项目** → TK-001（5 分钟建立全局认知）
- **理解代码为什么这样组织** → TK-002（分层架构）
- **跟踪一次 Agent 创建或对话的完整路径** → TK-003（时序图）

---

## 核心架构速查

```
用户输入
    ↓
src/main.py（交互式入口）
    ↓
ConfigLoader.load_all()  ← models.yaml + agent_configs/*.yaml
    ↓
AgentFactory.create(agent_name)
    ├── LLMClient.create_from_agent_model()  ← 根据 provider 创建 LLM
    ├── ToolRegistry.get_by_names()           ← 按配置获取工具
    └── agent_cls(config, llm, tools).compile()
    ↓
agent.stream_chat(user_input)  ← 流式对话
    ↓
LangGraph StateGraph.stream()  ← 节点执行循环
```

## 关键源码文件

| 文件 | 职责 |
|------|------|
| `src/main.py` | 应用入口、Agent 选择、交互式对话循环 |
| `src/config/loader.py` | 统一配置加载器：models.yaml + agent_configs/*.yaml |
| `src/llm/client.py` | 统一 LLM 客户端：Anthropic / OpenAI 协议适配 |
| `src/agents/factory.py` | Agent 工厂：按类型创建 Agent 实例 |
| `src/agents/base.py` | Agent 抽象基类：统一接口定义 |
| `src/tools/registry.py` | 全局工具注册表 |
