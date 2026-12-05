"""MD 知识库模板 - 给 KBBuilderAgent 参考的 Markdown 格式规范。

通过 md_write 工具写入时，LLM 会参照此处的模板来生成符合解析规范的 MD 文件。
所有模板都包含 <!-- machine-generated start --> ... <!-- machine-generated end --> 标记，
kb_loader 只解析该区块内的内容，允许人工在标记外自由编辑备注。
"""

MACHINE_BLOCK_START = "<!-- machine-generated start -->"
MACHINE_BLOCK_END = "<!-- machine-generated end -->"


# ============================================================
# L1 总索引模板
# ============================================================

L1_INDEX_TEMPLATE = f"""# 数据库知识库索引

> 数据库: {{db_name}} | 总表数: {{total}} | 构建时间: {{build_time}}

{MACHINE_BLOCK_START}

## 表目录

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数级别 |
|---|---|---|---|---|---|
{{rows}}

{MACHINE_BLOCK_END}

## 说明

- **角色**: fact(事实表) / dim(维度表) / config(配置表) / relation(关系表)
- **行数级别**: S(<1k) / M(1k-10w) / L(10w-1kw) / XL(>=1kw)
- 本文件由 KBBuilderAgent 自动生成，标记区块内容请勿人工修改。
"""


# ============================================================
# L2 表详情模板
# ============================================================

L2_TABLE_TEMPLATE = f"""# {{table_name}}

> 角色: {{role}} | 行数: {{row_count}} | 时间字段: {{time_field}}

{MACHINE_BLOCK_START}

## 业务含义
{{business_domain}}

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
{{columns}}

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
{{relations}}

## 常见查询场景
{{common_queries}}

{MACHINE_BLOCK_END}

## 人工备注

（可在此区域添加人工修正的业务解释，不会被 KBBuilderAgent 覆盖）
"""


# ============================================================
# 业务术语词典模板
# ============================================================

BUSINESS_TERMS_TEMPLATE = f"""# 业务术语词典

> 用户问题中的业务术语到数据库表/字段的映射。

{MACHINE_BLOCK_START}

{{terms}}

{MACHINE_BLOCK_END}

## 说明
- 每个术语独立为一个 `## 术语名` 二级标题
- 字段包括：**表** / **字段** / **默认时间窗** / **默认聚合** / **别名**
- 本文件由 KBBuilderAgent 自动生成初版，可人工补充完善
"""


# 单个术语条目格式（供 LLM 拼接使用）
TERM_ENTRY_TEMPLATE = """## {term}
- **表**: {table}
- **字段**: {column}
- **默认时间窗**: {time_window}
- **默认聚合**: {aggregation}
- **别名**: {aliases}
"""


# ============================================================
# 预定义查询模板
# ============================================================

PRESET_QUERIES_CONTENT = """# 预定义查询模板

> DataAnalysisAgent 可通过 db_preset_query 工具按模板名调用。

## trend_recent_days
最近 N 天趋势查询。
- **参数**: `table`, `value_field`, `time_field`, `days`
- **用途**: 查询某指标在最近 N 天的时间序列
- **示例**: 最近 7 天的 DAU 趋势

## period_over_period
环比分析（任意粒度：日/周/月）。
- **参数**: `table`, `value_field`, `time_field`, `granularity`(day/week/month), `end_date`
- **用途**: 对比相邻两个周期的指标变化

## year_over_year
同比分析（去年同期对比）。
- **参数**: `table`, `value_field`, `time_field`, `date`
- **用途**: 对比今年与去年同一天/月的指标

## top_n
Top N 榜单（按指定字段排序）。
- **参数**: `table`, `rank_field`, `display_fields`, `n`, `order`(desc/asc)
- **用途**: 获取按某指标排名前 N 的记录

---

每个模板在 DataAnalysisAgent 内部对应一段参数化 SQL，
无需暴露 SQL 细节，只需 Agent 按参数调用即可。
"""
