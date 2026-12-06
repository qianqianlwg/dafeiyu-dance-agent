# TK-017 · DataAnalysisAgent（数据分析 Agent）（Layer C）

**所属分类：** agents **上级：** `catalog.md`
**标签：** `#react` `#数据分析` `#安全查询` `#知识库消费`
**成熟度：** 🟡 新增
**源文件引用：** `agent_configs/data_analysis.yaml` · `src/tools/db_analysis/`

---

## 一、定位

DataAnalysisAgent 是**在线实时**的 ReAct 类型 Agent，
消费 KBBuilderAgent（TK-016）生成的 Markdown 知识库，
将用户自然语言问题（如 "4月8日 DAU 是多少"、"最近 7 天 token 消耗"）
转换为**结构化安全查询**，返回可读分析结果。

**配置类型：** `type: react`
**模型：** `deepseek-v4-pro-thinking`
**步数：** `max_steps: 20`
**前置条件：** 先运行 `kb_builder` 生成 `docs-knowledge/db/`

---

## 二、知识库二级加载机制

| 层级 | 内容 | 加载方式 | 成本 |
|------|------|---------|------|
| L1 | `docs-knowledge/db/index.md` 全表目录 | Agent 启动时注入 system prompt（`{l1_table_index}` 占位符） | 一次性 |
| L2 | `docs-knowledge/db/tables/{table}.md` 表详情 | 运行时按需通过 `db_get_table` 工具拉取 | 按需 |
| 术语 | `docs-knowledge/db/business_terms.md` | 通过 `db_search_term` 工具查询 | 按需 |

注入机制位于 `src/agents/base.py::_resolve_prompt`：

```python
if "{l1_table_index}" in prompt:
    from src.tools.db_analysis.kb_loader import get_l1_raw_md
    l1_md = get_l1_raw_md()
    prompt = prompt.replace("{l1_table_index}", l1_md)
```

**降级策略：** 知识库文件不存在时 `get_l1_raw_md()` 返回提示字符串，Agent 仍可启动
（只是 L1 索引为空，Agent 会主动回复"当前知识库中未找到对应数据"）。

---

## 三、查询工作流（system prompt 内编排）

```
Step 1 语义理解    识别业务术语 / 时间范围 / 分析类型
Step 2 术语消歧    必要时调用 db_search_term
Step 3 选表选字段  L1 定位候选表 → db_get_table 拉 L2 详情
Step 4 构造查询    优先级：预设模板 > 单表 > JOIN，必要时先 db_explain
Step 5 结果解读    中文总结趋势 / 异常点 / 数据来源
```

**优先级原则：** 预设模板（趋势/环比/同比/Top N）最优先，因为参数最少、最安全。

---

## 四、安全执行层（SafeSQLExecutor）

所有查询最终都经过 `src/tools/db_analysis/safety.py::execute_safe_query`：

| 安全机制 | 值 | 说明 |
|---------|---|------|
| SQL 注入拦截 | 正则黑名单 + 标识符校验 | 所有值走 `%s` 占位符 |
| 危险关键字拦截 | UPDATE/DELETE/DROP/INTO OUTFILE/SLEEP/LOAD_FILE 等 | 编译期正则阻断 |
| SELECT only | 强制首词 SELECT | 代码层防御 |
| 超时 hint | `MAX_EXECUTION_TIME(5000)` | 注入 SELECT 后 |
| EXPLAIN 预检 | `EXPLAIN_ROW_LIMIT=100,000` | 预估扫描行数 ≤ 10 万才放行 |
| db_get_table 兜底 | DESCRIBE 原表 | 知识库缺失时自动 fallback |
| 结果裁剪 | >500 行 或 >32KB → 截断 | 返回 `truncated=true` |
| 错误翻译 | Unknown column / 超时 / 表不存在 | 翻译为中文友好提示 |

---

## 五、配置关键字段

| 字段 | 值 | 说明 |
|------|---|------|
| `agent.type` | `react` | ReAct 推理-行动循环 |
| `model.temperature` | `0` | 数据分析需要稳定性，不需要创造性 |
| `strategy.max_steps` | `20` | 3-8 步通常够，余量应对多轮追问 |
| `strategy.enable_human_confirm` | `false` | 只读查询，无需确认 |
| `prompt.system` | 含 `{tool_descriptions}` 与 `{l1_table_index}` 两个占位符 | |
| `tools` | 6 个 `db_*` + `time` | 查询 + 时间解析 |

---

## 六、工具使用决策树

```
用户问题
 ├─ 业务术语不明 ──→ db_search_term
 ├─ 需要字段详情 ──→ db_get_table
 ├─ 命中模板（最近N天/环比/同比/TopN）──→ db_preset_query ✓
 ├─ 单表查询 ──→ db_query_single
 ├─ 多表关联 ──→ db_join_query
 └─ 大表/不确定扫描量 ──→ 先 db_explain 预检
```

---

## 七、常见问题

| 问题 | 定位 |
|------|------|
| 启动报 "加载 L1 索引失败" | 先跑 kb_builder 生成 `docs-knowledge/db/index.md` |
| 查询返回"扫描行数超限" | 检查 WHERE 是否用到索引字段；或先跑 `db_explain` 定位 |
| 结果被截断 | `truncated=true` 时 Agent 应展示 `summary` 而非原始 rows |
| 字段找不到 | Agent 会从错误中读到"Unknown column"中文翻译，应回查 L2 字段表 |
| Agent 编造字段名 | 硬性规则：L1 无对应表时直接告诉用户"未找到"，不编造 |

---

## source_refs

- `agent_configs/data_analysis.yaml` — Agent 配置与 system prompt
- `src/tools/db_analysis/schemas.py` — Pydantic 参数模型
- `src/tools/db_analysis/sql_builder.py` — 参数化 SQL 构建
- `src/tools/db_analysis/safety.py` — SafeSQLExecutor 核心
- `src/tools/db_analysis/kb_loader.py` — MD 知识库解析
- `src/agents/base.py::_resolve_prompt` — L1 注入实现
- `tests/test_db_safety.py` — 13 项安全层测试
- `tests/test_data_analysis_smoke.py` — 端到端冒烟测试
