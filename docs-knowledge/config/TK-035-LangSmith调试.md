# TK-035 · LangSmith 调试（Layer C）

**所属分类：** config **上级：** `catalog.md`
**标签：** `#LangSmith` `#调试` `#追踪` `#可观测性`
**成熟度：** 🟡 基础支持
**源文件引用：** `.env` · `pyproject.toml`

---

## 一、什么是 LangSmith

LangSmith 是 LangChain 官方提供的调试、测试、监控平台，用于：

- 🔍 **追踪**：记录每次 LLM 调用的完整链路（输入、输出、工具调用、耗时）
- 📊 **可视化**：通过 Web 面板查看对话历史、Token 消耗、错误分析
- 🧪 **测试**：构建数据集、评估 Agent 表现、A/B 测试不同提示词
-  **监控**：生产环境性能监控、异常告警

---

## 二、环境变量配置

在 `.env` 文件中添加以下配置：

```env
# LangSmith 配置
LANGCHAIN_TRACING_V2=true          # 启用 v2 追踪
LANGCHAIN_API_KEY=your_api_key     # 从 https://smith.langchain.com 获取
LANGCHAIN_PROJECT=my_agent         # 项目名（自定义）
LANGCHAIN_ENDPOINT=https://api.smith.langchain.com
```

### 环境变量说明

| 变量 | 必需 | 说明 |
|------|------|------|
| `LANGCHAIN_TRACING_V2` | ✅ | 设为 `true` 启用追踪 |
| `LANGCHAIN_API_KEY` | ✅ | 注册 LangSmith 后获取 |
| `LANGCHAIN_PROJECT` | ❌ | 默认 `default`，建议按项目命名 |
| `LANGCHAIN_ENDPOINT` | ❌ | 默认值即可，私有部署才需修改 |

---

## 三、接入方式

### 3.1 自动接入

本项目已集成 `langsmith>=0.3` 依赖，只需配置环境变量即可自动启用：

```python
# src/config/settings.py
from dotenv import load_dotenv
import os

load_dotenv()  # 自动加载 .env 中的 LangSmith 配置

# LangChain 内部会自动检测环境变量并启用追踪
```

### 3.2 代码验证

检查追踪是否生效：

```python
from langsmith import Client

client = Client()
# 如果 API Key 有效，不会抛异常
print("LangSmith 已连接")
```

---

## 四、面板使用

### 4.1 访问地址

登录 https://smith.langchain.com 即可查看：

1. **Projects（项目列表）**：查看所有项目的运行记录
2. **Traces（追踪详情）**：单次对话的完整执行链路
3. **Datasets（数据集）**：用于评估和测试的问答对集合

### 4.2 追踪内容

每次调用 `agent.chat()` 或 `agent.stream_chat()` 会记录：

- 📥 **输入**：用户问题、系统提示词、工具列表
- 📤 **输出**：LLM 回复、工具调用参数、工具返回结果
- ⏱️ **性能**：各节点耗时、Token 消耗（输入/输出）
- 🔄 **流程**：LangGraph 节点执行顺序、状态变化

### 4.3 典型调试场景

| 场景 | 使用方法 |
|------|---------|
| **工具调用失败** | 查看 Trace 中 `tool_result` 的 error 字段 |
| **LLM 幻觉** | 对比 `prompt` 和 `response`，检查是否偏离指令 |
| **性能瓶颈** | 查看各节点耗时，定位慢查询 |
| **提示词优化** | 对比不同版本的 system_prompt 效果 |

---

## 五、成本与限制

| 项目 | 说明 |
|------|------|
| 免费额度 | 每月 5000 次追踪（Trace） |
| 付费版 | $19/月起，无限追踪 |
| 数据保留 | 免费版 30 天，付费版永久 |
| 隐私 | 可配置 `LANGCHAIN_TRACING_V2=false` 关闭 |

---

## 六、本地替代方案

如果不想使用 LangSmith，可以使用本地日志：

```python
# src/utils/__init__.py
import logging

logger = logging.getLogger("agent")
logger.info(f"Tool call: {name}({args})")
logger.info(f"Tool result: {result[:200]}")
```

配合 Streamlit/Gradio UI 的实时展示，也能满足基础调试需求。

---

## source_refs

- `.env.example`（环境变量模板）
- `pyproject.toml`（langsmith 依赖）
- `src/config/settings.py`（环境变量加载）
