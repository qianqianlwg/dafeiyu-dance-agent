"""Pydantic 参数模型 - 给 LangChain tool 的 args_schema 用，同时约束 LLM 输入。

所有 tool 的参数结构在这里集中定义，确保类型安全且 LLM 可以填出合法 JSON。
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ============================================================
# 基础结构
# ============================================================

FilterOp = Literal[
    "=", "!=", ">", ">=", "<", "<=",
    "IN", "NOT IN", "BETWEEN", "LIKE", "IS NULL", "IS NOT NULL",
]


class Filter(BaseModel):
    """单个 WHERE 条件。"""
    field: str = Field(description="字段名")
    op: FilterOp = Field(description="比较操作符")
    value: Any = Field(default=None, description="比较值；IS NULL/IS NOT NULL 时忽略；IN/NOT IN 传列表；BETWEEN 传 [a, b]")


class Aggregation(BaseModel):
    """聚合函数。"""
    func: Literal["SUM", "COUNT", "AVG", "MIN", "MAX"] = Field(description="聚合函数")
    field: str = Field(description="聚合字段，COUNT 可传 '*'")
    alias: str = Field(default="", description="结果列别名")


class OrderBy(BaseModel):
    field: str
    dir: Literal["ASC", "DESC"] = "DESC"


class TimeRange(BaseModel):
    """时间范围语法糖。"""
    field: str = Field(description="时间字段名")
    last_days: int | None = Field(default=None, description="最近 N 天")
    start: str | None = Field(default=None, description="起始日期（yyyy-mm-dd）")
    end: str | None = Field(default=None, description="结束日期（yyyy-mm-dd）")


# ============================================================
# 查询参数
# ============================================================

class JoinSpec(BaseModel):
    """JOIN 规范。"""
    table: str = Field(description="要关联的目标表")
    on_left: str = Field(description="主表的关联字段")
    on_right: str = Field(description="目标表的关联字段")
    type: Literal["INNER", "LEFT", "RIGHT"] = Field(default="LEFT")


class QuerySingleTableParams(BaseModel):
    """单表查询参数。当指定 joins 时自动升级为多表关联查询。"""
    table: str = Field(description="主表名（FROM 表）")
    joins: list[JoinSpec] = Field(
        default_factory=list,
        description="JOIN 列表。指定后自动进入多表模式，"
                    "字段可用 'table.field' 消除歧义。"
                    "项格式: {\"table\": str, \"on_left\": str, \"on_right\": str, \"type\": \"LEFT|INNER|RIGHT\"}")
    columns: list[str] = Field(default_factory=list, description="要查询的字段列表；为空且无聚合时返回全部字段")
    filters: list[Filter] = Field(default_factory=list, description="WHERE 条件列表（AND 连接）")
    aggregations: list[Aggregation] = Field(default_factory=list, description="聚合函数列表")
    group_by: list[str] = Field(default_factory=list, description="GROUP BY 字段")
    order_by: list[OrderBy] = Field(default_factory=list, description="排序规则")
    limit: int = Field(default=200, ge=1, le=500, description="结果行数上限，默认 200，最大 500")
    time_range: TimeRange | None = Field(default=None, description="时间范围过滤（与 filters 合并）")
    full_result: bool = Field(
        default=False,
        description="是否返回完整结果。"
                    "false（默认）：仅返回前 300 行预览并提示总行数；"
                    "true：返回完整结果（最多 500 行，受 limit 参数控制）。"
                    "数据分析通常用少量样本就够，需要分析全量时才用 true。"
    )


class JoinQueryParams(BaseModel):
    """多表 JOIN 查询参数。考虑改用 db_query_single 的 joins 参数代替。"""
    main_table: str = Field(description="主表（FROM 表）")
    joins: list[JoinSpec] = Field(default_factory=list, description="JOIN 关系列表")
    columns: list[str] = Field(
        default_factory=list,
        description="要查询的字段列表；用 'table.field' 形式消除歧义",
    )
    filters: list[Filter] = Field(default_factory=list)
    aggregations: list[Aggregation] = Field(default_factory=list)
    group_by: list[str] = Field(default_factory=list)
    order_by: list[OrderBy] = Field(default_factory=list)
    limit: int = Field(default=200, ge=1, le=500)


class PresetQueryParams(BaseModel):
    """预定义模板查询参数。"""
    template: Literal[
        "time_series_trend",
        "group_ranking",
        "period_over_period",
        "year_over_year",
    ] = Field(description="模板名称")
    params: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "模板参数字典。\n"
            "time_series_trend（时间分桶趋势）: "
            "{table, time_field, granularity(day|week|month), last_n, value_fields:[], "
            "agg_func, group_by:[], filters:[], joins:[]}\n"
            "group_ranking（分组排行）: "
            "{table, group_by:[], metrics:[{func,field,alias}], order_by(别名), n, "
            "time_range, filters:[], joins:[]}\n"
            "period_over_period（环比）: "
            "{table, value_field, time_field, granularity(day|week|month), end_date, agg_func, "
            "filters:[{field,op,value}], joins:[{table,on_left,on_right,type}]}\n"
            "year_over_year（同比）: "
            "{table, value_field 或 value_fields:[], time_field, date, granularity(day|week|month), "
            "agg_func, group_by:[], filters:[{field,op,value}], joins:[{table,on_left,on_right,type}]}"
        ),
    )


class TableOverviewParams(BaseModel):
    """表总览查询参数。一次调用返回总行数、时间范围、枚举分布、数值统计，避免多次试探查询。"""
    table: str = Field(description="表名")
    time_field: str | None = Field(
        default=None,
        description="时间字段名，提供后返回 min/max（最早/最晚记录时间）",
    )
    enum_fields: list[str] = Field(
        default_factory=list,
        description="枚举/状态类字段列表，每个会做 GROUP BY COUNT 返回取值分布",
    )
    numeric_fields: list[str] = Field(
        default_factory=list,
        description="数值字段列表，每个返回 min/max/avg/non_null_count",
    )


class ExplainParams(BaseModel):
    """EXPLAIN 预检参数。可以传 QuerySingleTableParams 或 JoinQueryParams 的 JSON 形式。"""
    query_type: Literal["single", "join"] = Field(description="查询类型")
    spec: dict[str, Any] = Field(description="查询规格（QuerySingleTableParams 或 JoinQueryParams 的字典形式）")


# 由于 from __future__ import annotations 使注解延迟，Pydantic 需要手动解析 forward ref
QuerySingleTableParams.model_rebuild()
JoinQueryParams.model_rebuild()
