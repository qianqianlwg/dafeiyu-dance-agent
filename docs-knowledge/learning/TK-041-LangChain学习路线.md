# TK-041 · LangChain 学习路线（Layer C）

**所属分类：** learning **上级：** `catalog.md`
**标签：** `#学习` `#六阶段` `#实战` `#路线图`
**成熟度：** ✅ 稳定
**源文件引用：** `LangChain学习路线图.md`

---

## 概述

本项目的学习路线基于 `LangChain学习路线图.md`，整理了 LangChain 生态的完整学习路径。学习路线图从核心知识图谱到六阶段渐进式学习，适合有 Python 基础的开发者。

---

## 核心知识图谱

```
LangChain 生态
├── 模型层 (Models)
│   ├── Chat Models (对话模型)
│   └── LLMs (文本模型)
│
├── 提示工程 (Prompts)
│   ├── PromptTemplate / ChatPromptTemplate
│   └── FewShotPromptTemplate
│
├── 链 (Chains / LCEL)
│   ├── LCEL (LangChain Expression Language)
│   ├── Runnable 接口
│   └── 内置链
│
├── 记忆系统 (Memory)
│   ├── ConversationBufferMemory
│   ├── ConversationBufferWindowMemory
│   ├── ConversationTokenBufferMemory
│   ├── ConversationSummaryMemory
│   └── VectorStoreRetrieverMemory
│
├── 上下文管理 (Context Engineering)
│   ├── 指令类上下文
│   ├── 知识类上下文
│   ├── 工具类上下文
│   └── Token 预算控制
│
├── 索引与检索 (Indexing & Retrieval)
│   ├── Document Loaders
│   ├── Text Splitters
│   ├── Embeddings
│   ├── Vector Stores
│   └── Retrievers
│
├── 工具与智能体 (Tools & Agents)
│   ├── Tool 定义 / StructuredTool
│   ├── Agent Executor
│   ├── ReAct Agent
│   └── OpenAI Functions Agent
│
├── 回调系统 (Callbacks)
│   └── LangSmith 集成
│
└── LangGraph (进阶)
    ├── State / Nodes / Edges
    ├── Checkpointing
    ├── Human-in-the-loop
    └── Multi-Agent
```

---

## 六阶段学习计划

### 第一阶段：基础认知（1-2 周）

调用 LLM、写 Prompt、用 LCEL 串联流程。

### 第二阶段：数据驱动（2-3 周）

搭建完整 RAG 链路：文档加载 → 分割 → 向量化 → 存储 → 检索 → 问答。

### 第三阶段：记忆与对话（2-3 周）

上下文管理、多轮对话、记忆策略。

### 第四阶段：工具与智能体（3-4 周）

Agent 使用工具、自主决策。**本项目当前主要学习的阶段**。

### 第五阶段：LangGraph 工作流（3-4 周）

状态机编排、复杂 Agent 流程。**本项目已涉及此阶段内容**。

### 第六阶段：生产化与进阶（持续）

监控、评估、部署、优化。

---

## 学习资源推荐

| 类型 | 资源 |
|------|------|
| 官方文档 | [LangChain Python 官方文档](https://langchain-doc.cn/v1/python/langchain/overview.html) |
| 官方文档 | [LangGraph 官方文档](https://langchain-doc.cn/v1/python/langgraph/) |
| 官方文档 | [LangSmith 文档](https://docs.smith.langchain.com/) |
| 视频教程 | [2025 LangChain 5小时完整课程](https://www.youtube.com/watch?v=Cyv-dgm80kE) |
| 视频教程 | [LangGraph 实战：从零开始](https://apframework.com/blog/essay/2025-06-08-LangGraph-Tutorials) |

---

## 阶段概览速查

| 阶段 | 主题 | 核心能力 | 建议时间 |
|------|------|----------|----------|
| 一 | 基础认知 | 调用 LLM、写 Prompt、用 LCEL 串联流程 | 1-2 周 |
| 二 | 数据驱动 | 搭建完整 RAG 链路 | 2-3 周 |
| 三 | 记忆与对话 | 上下文管理、多轮对话、记忆策略 | 2-3 周 |
| 四 | 工具与智能体 | Agent 使用工具、自主决策 | 3-4 周 |
| 五 | LangGraph 工作流 | 状态机编排、复杂 Agent 流程 | 3-4 周 |
| 六 | 生产化与进阶 | 监控、评估、部署、优化 | 持续 |
