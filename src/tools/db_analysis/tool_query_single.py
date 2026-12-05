"""Tool 3: db_query_single - 单表结构化查询。

单表场景的主力 Tool。参数全部结构化，经 SafeSQLExecutor 做三重防御：
- 只读、参数化、LIMIT 强制
- EXPLAIN 预检（动态阈值）
- 结果自动裁剪 + 错误翻译
"""

from __future__ import annotations

import json

from langchain_core.tools import tool

from .safety import execute_safe_query, PREVIEW_ROW_LIMIT
from .schemas import JoinQueryParams, QuerySingleTableParams
from .sql_builder import build_join_sql, build_single_table_sql, time_range_to_filters


@tool(args_schema=QuerySingleTableParams)
def db_query_single(
    table: str,
    joins: list | None = None,
    columns: list[str] | None = None,
    filters: list | None = None,
    aggregations: list | None = None,
    group_by: list[str] | None = None,
    order_by: list | None = None,
    limit: int = 200,
    time_range: dict | None = None,
    full_result: bool = False,
) -> str:
    """对表执行结构化查询，支持单表和多表关联。

    【重要：字段名规则】
    - 单表模式（无 joins）：columns/filters/group_by 填裸字段名，如 "create_time"
    - 多表模式（有 joins）：用 "表名.字段名" 消除歧义，如 "nr_helper_team_info.uuid"
      注意：字段名只包含一个点，格式必须是 "主表名.字段" 或 "JOIN表名.字段"
      错误示例: "nr_helper_team_info.nr_helper_team_bind_relation.user_id"（三层）
      正确示例: "nr_helper_team_bind_relation.user_id"（两层：JOIN表名.字段）

    【JOIN 使用方式】
    - joins 中每项指定要关联的表、关联字段、JOIN 类型
    - on_left 和 on_right 只填裸字段名，不加表名前缀，如 "uuid"（不是 "nr_helper_team_info.uuid"）
      但如果字段名在两张表中都出现，才需要加表名前缀

    【常用操作】
    1. GROUP BY 支持 SQL 表达式，如 "DATE(create_time)"、"DATE_FORMAT(create_time, '%Y-%m')"
    2. 聚合函数支持 SUM/COUNT/AVG/MIN/MAX
    3. 时间过滤可用 time_range 参数简化：{{"field": "create_time", "last_days": 7}}

    【明细查询硬约束】
    - 无 aggregations 且无 group_by 时为「明细查询」，limit 强制 ≤ 200
    - 需要趋势/总量/排名/环比/同比请改用聚合查询或 db_preset_query

    【返回行数控制】
    - full_result=false（默认）：最多返回 300 行预览，超出时提示总行数
    - full_result=true：返回完整结果（最多 500 行，受 limit 参数控制）
    - 数据分析通常用前 300 行即可，仅需要分析全量时才用 full_result=true

    请先调用 db_get_table 确认字段名再使用。
    默认 limit=200，最大 500。

    参数：
    - joins: JOIN 列表，指定后自动进入多表模式。
        项格式: {{"table": str, "on_left": str, "on_right": str, "type": "LEFT|INNER|RIGHT"}}
        fields 用 'table.field' 消除歧义（只能有一个点）。
    - filters 项: {{"field", "op", "value"}}，op 支持 =/!=/>/>=/</<=/IN/NOT IN/BETWEEN/LIKE/IS NULL/IS NOT NULL
    - aggregations 项: {{"func": "SUM"|"COUNT"|"AVG"|"MIN"|"MAX", "field", "alias"}}
    - time_range: {{"field", "last_days"}} 或 {{"field", "start", "end"}}
    - full_result: false=仅返回前 300 行预览；true=返回完整结果

    返回 JSON 文本：
    - 预览模式: {{"ok": true, "rows": [...], "row_count": N, "preview": true, "hint": "..."}}
    - 完整模式: {{"ok": true, "rows": [...], "row_count": N}}
    - 失败: {{"ok": false, "error": "..."}}
    """
    try:
        params = QuerySingleTableParams(
            table=table,
            joins=joins or [],
            columns=columns or [],
            filters=filters or [],
            aggregations=aggregations or [],
            group_by=group_by or [],
            order_by=order_by or [],
            limit=limit,
            time_range=time_range,
            full_result=full_result,
        )
    except Exception as e:
        return json.dumps({"ok": False, "error": f"参数校验失败: {e}"}, ensure_ascii=False)

    # 明细查询硬约束：无聚合且无分组时，limit 必须 ≤ 200。
    # 这是为了防止 Agent 误用 db_query_single 拉大表明细。
    # 任何分析场景应走聚合路径（有 aggregations 或 group_by）或 db_preset_query。
    _DETAIL_LIMIT_MAX = 200
    is_aggregated = bool(params.aggregations) or bool(params.group_by)
    if not is_aggregated and params.limit > _DETAIL_LIMIT_MAX:
        return json.dumps(
            {
                "ok": False,
                "error": (
                    f"明细查询（无 aggregations 且无 group_by）的 limit 不得超过 {_DETAIL_LIMIT_MAX}\uff0c"
                    f"当前 limit={params.limit}\u3002\n"
                    "如需分析总量/趋势/排名\uff0c请改用聚合查询\uff1a\n"
                    "  - 传 aggregations + group_by\uff0c或\n"
                    "  - 调用 db_preset_query\uff08time_series_trend / group_ranking / period_over_period / year_over_year\uff09"
                ),
            },
            ensure_ascii=False,
        )

    # 根据是否有 joins 分派 SQL 构建器
    if params.joins:
        # 多表模式：将 time_range 展开并合并进 filters
        merged_filters = list(params.filters)
        if params.time_range is not None:
            merged_filters.extend(time_range_to_filters(params.time_range))
        try:
            join_params = JoinQueryParams(
                main_table=params.table,
                joins=params.joins,
                columns=params.columns,
                filters=merged_filters,
                aggregations=params.aggregations,
                group_by=params.group_by,
                order_by=params.order_by,
                limit=params.limit,
            )
        except Exception as e:
            return json.dumps({"ok": False, "error": f"JOIN 参数校验失败: {e}"}, ensure_ascii=False)
        try:
            sql, sql_params = build_join_sql(join_params)
        except Exception as e:
            return json.dumps({"ok": False, "error": f"SQL 构建失败: {e}"}, ensure_ascii=False)
        result = execute_safe_query(sql, sql_params, primary_table=join_params.main_table)
    else:
        # 单表模式
        try:
            sql, sql_params = build_single_table_sql(params)
        except Exception as e:
            return json.dumps({"ok": False, "error": f"SQL 构建失败: {e}"}, ensure_ascii=False)
        result = execute_safe_query(sql, sql_params, primary_table=params.table)

    # 预览截断：默认模式下最多返回 PREVIEW_ROW_LIMIT 行
    if result.get("ok") and not params.full_result:
        rows = result.get("rows", [])
        if len(rows) > PREVIEW_ROW_LIMIT:
            total = result.get("row_count", len(rows))
            result["rows"] = rows[:PREVIEW_ROW_LIMIT]
            result["preview"] = True
            result["hint"] = (
                f"预览模式：共返回 {total} 行，已截断到前 {PREVIEW_ROW_LIMIT} 行。"
                f"如需完整数据，请设 full_result=true（最多 500 行）。"
            )

    return json.dumps(result, ensure_ascii=False, default=str)
