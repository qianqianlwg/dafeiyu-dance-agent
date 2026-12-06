# LangChain Agent 项目知识库（Layer A · 全景目录）

> **本文件是知识库的唯一入口，Agent 和开发者必须从此处开始。**

---

## 零、知识库维护规则（🔴 P0 最高优先级）

> **⚠️ 此规则优先级高于所有其他规则。违反此规则的代码提交视为未完成。**

**规则：**

**如果你参考本知识库进行了以下任一操作，必须在完成开发后立即更新对应的知识库文档：**

- 新增 Agent 类型 / 新增工具 / 新增模型提供商
- 修改 Agent 配置结构或 YAML 字段
- 修改架构分层、组件职责或调用链路
- 修改配置项（增删改 .env / models.yaml / agent_configs/ 字段）
- 修改工具注册机制或 BaseAgent 接口
- 修复与知识库描述不一致的 Bug
- 替换了已知局限（如将 MemorySaver 改为 SQLite 持久化）

**更新方法：**
1. 在 `knowledge-catalog.md` 中找到对应分类 → 对应 TK-xxx 文档
2. 更新该文档的受影响章节
3. 如有新增模块或接口，在对应 catalog.md 中新增一条记录
4. 更新该条目的"成熟度"和"最后更新"日期

**为什么：** 知识库是 Agent 理解项目的唯一依据。知识库过期 = Agent 基于错误信息做决策 = 产生更多 Bug。

---

## 一、Agent 使用规则（必读）

### 三级渐进查询流程（严格按序执行）

```
第一步  读本文件（Layer A）         约 60 行   零成本 — 了解知识库全貌
           ↓ 定位到相关分类后
第二步  读对应 catalog.md（Layer B）约 100-200 行  低成本 — 获取条目摘要列表
           ↓ 找到目标条目后
第三步  读完整条目 TK-*.md（Layer C）50-300 行  按需读取
           ↓ 需要深入溯源时（可选）
第四步  按文中 source_refs 追溯源码文件
```

> **为什么这样做：** 直接读全部文档 ≈ 数千行；三级渐进读取 ≈ 60 → 200 → 按需，**效率提升 10 倍**。

### 任务 → 分类 快速对照表

| 当前任务 | 优先读这里 |
|---------|----------|
| 从零了解项目 | `architecture/` → TK-001 |
| 新增 Agent 类型 | `agents/` → TK-011、TK-015 |
| 开发或调试工具 | `tools/` → TK-021 |
| 修改模型/Agent配置 | `config/` → TK-031、TK-032 |
| 排查对话/流式问题 | `agents/` → TK-012（BaseAgent）|
| 构建 / 重建数据库知识库 | `agents/` → TK-016 + `tools/` → TK-023 |
| 组织数据分析 / 自然语言查询 | `agents/` → TK-017 + `tools/` → TK-024 |
| 了解学习路线 | `learning/` → TK-041 |

---

## 二、知识库分类总览

### 分类一 — 架构设计（architecture）
**路径：** `architecture/catalog.md` **条目数：** 3 **标签：** `#架构` `#设计` `#总览`

| ID | 标题 | 关键内容 |
|----|------|---------|
| TK-001 | 项目总览 | 项目结构、核心流程图、模块依赖关系、技术栈 |
| TK-002 | 架构设计 | 分层架构、各层职责说明、数据流 |
| TK-003 | 组件交互 | 启动流程、Agent 创建链路、对话执行时序 |

---

### 分类二 — Agent 系统（agents）
**路径：** `agents/catalog.md` **条目数：** 7 **标签：** `#Agent` `#LangGraph` `#状态机`

| ID | 标题 | 关键内容 |
|----|------|---------|
| TK-011 | Agent 总览 | Agent 类型清单、工厂模式、类型注册机制 |
| TK-012 | BaseAgent 抽象基类 | 统一接口：build_graph/compile/chat/stream_chat |
| TK-013 | SimpleAgent | 最简 Agent：单节点 + 工具调用 |
| TK-014 | ReActAgent | ReAct 模式：推理-行动循环、多节点工作流 |
| TK-015 | ChatAgent / PlannerAgent | 对话式 Agent、规划式 Agent |
| TK-016 | KBBuilderAgent | 数据库 Schema 扫描 + Markdown 知识库生成 |
| TK-017 | DataAnalysisAgent | 自然语言 → 安全数据库查询与分析 |

---

### 分类三 — 工具系统（tools）
**路径：** `tools/catalog.md` **条目数：** 4 **标签：** `#工具` `#注册表`

| ID | 标题 | 关键内容 |
|----|------|---------|
| TK-021 | 工具注册表 | ToolRegistry 设计、全局单例、注册机制 |
| TK-022 | 内置工具清单 | time / math 两个核心工具的签名与实现 |
| TK-023 | 知识库构建工具集 | kb_* 系列 6 个 Schema 探查与 MD 读写工具 |
| TK-024 | 数据分析工具集 | db_* 系列 6 个结构化查询工具，统一走 SafeSQLExecutor |

---

### 分类四 — 配置管理（config）
**路径：** `config/catalog.md` **条目数：** 5 **标签：** `#配置` `#YAML` `#模型` `#环境变量` `#LangSmith`

| ID | 标题 | 关键内容 |
|----|------|---------|
| TK-031 | 配置系统总览 | ConfigLoader、models.yaml、agent_configs/*.yaml |
| TK-032 | 模型配置 | ModelProviderConfig、ModelInfo、thinking/effort 机制 |
| TK-033 | Agent 配置 | AgentConfig 数据结构、YAML 章节说明 |
| TK-034 | 环境变量与 .env | 必需/可选环境变量、默认值 |
| TK-035 | LangSmith 调试 | 环境变量配置、接入方式、Web 面板使用、典型调试场景 |

---

### 分类五 — 学习路线（learning）
**路径：** `learning/catalog.md` **条目数：** 1 **标签：** `#学习` `#路线图` `#LangChain`

| ID | 标题 | 关键内容 |
|----|------|---------|
| TK-041 | LangChain 学习路线 | 六阶段学习计划、核心知识图谱、资源推荐 |

---

## 三、知识库元数据

| 字段 | 值 |
|------|---|
| 总条目数 | 17 篇 |
| 分类数 | 5 个 |
| 项目 | LangChain Agent（LangGraph + LangChain + Anthropic SDK） |
| 技术栈 | Python 3.14、LangChain、LangGraph、langchain-anthropic、langsmith、PyYAML |
| 已接入模型提供商 | DeepSeek（Anthropic 协议，6 个模型变体）|
| Agent 类型 | simple / react / chat / planner / kb_builder / data_analysis（6 种）|
| 工具数 | 14（time、math、kb_* × 6、db_* × 6）|
| LangSmith | 已接入，环境变量控制 |
| 最后更新 | 2026-05-09 |
| 知识库根目录 | `docs-knowledge/` |
