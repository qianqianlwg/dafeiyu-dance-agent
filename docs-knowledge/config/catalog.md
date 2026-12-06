# 配置管理 — 分类清单（Layer B）

> **所属分类：** config **上级入口：** `../knowledge-catalog.md`
> 本文件列出该分类下所有条目的摘要，找到目标后再读对应 TK-*.md 完整内容。

---

## 条目清单

| ID | 标题 | 文件 | 成熟度 | 标签 | 一句话摘要 |
|----|------|------|--------|------|-----------|
| TK-031 | 配置系统总览 | `TK-031-配置系统总览.md` | ✅ 稳定 | `#总览` `#ConfigLoader` `#数据流` | ConfigLoader 工作机制、配置加载顺序、数据结构关系 |
| TK-032 | 模型配置 | `TK-032-模型配置.md` | ✅ 稳定 | `#models.yaml` `#thinking` `#effort` | ModelProviderConfig、ModelInfo、thinking_enabled/effort 思考模式机制 |
| TK-033 | Agent 配置 | `TK-033-Agent配置.md` | ✅ 稳定 | `#agent_configs` `#YAML` `#AgentConfig` | AgentConfig 数据结构、YAML 章节说明、{tool_descriptions} 占位符 |
| TK-034 | 环境变量与 .env | `TK-034-环境变量与env.md` | ✅ 稳定 | `#.env` `#环境变量` `#LangSmith` | 必需/可选环境变量、默认值、LangSmith 配置、安全建议 |
| TK-035 | LangSmith 调试 | `TK-035-LangSmith调试.md` | 🟡 基础支持 | `#LangSmith` `#调试` `#追踪` | 环境变量配置、接入方式、Web 面板使用、典型调试场景 |

---

## 快速定位指引

- **初次配置项目** → TK-034（.env 设置）
- **启用调试追踪** → TK-035（LangSmith 配置）
- **新增模型/提供商** → TK-032（模型配置格式）
- **新增 Agent 配置** → TK-033（YAML 结构说明）
- **排查配置加载失败** → TK-031（加载流程）

---

## 配置文件位置

| 文件 | 用途 |
|------|------|
| `.env` | 环境变量：API Key、Base URL、LangSmith Key 等敏感信息 |
| `.env.example` | 环境变量模板（不含真实密钥） |
| `models.yaml` | 模型提供商定义：协议、可用模型列表、思考模式 |
| `agent_configs/simple.yaml` | SimpleAgent 配置 |
| `agent_configs/react.yaml` | ReActAgent 配置 |
| `agent_configs/chat.yaml` | ChatAgent 配置 |
| `agent_configs/planner.yaml` | PlannerAgent 配置 |
