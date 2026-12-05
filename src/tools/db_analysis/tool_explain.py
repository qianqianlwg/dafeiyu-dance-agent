"""Tool 6: db_explain - 查询预检。

Agent 不确定查询是否合理时（特别是写大查询之前），可以先调此工具看 EXPLAIN：
- 预估扫描行数
- 是否用到索引
- JOIN 顺序

不执行实际查询，成本极低。
"""

from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import tool

from .safety import explain_query
from .schemas import ExplainParams, JoinQueryParams, QuerySingleTableParams
from .sql_builder import build_join_sql, build_single_table_sql, time_range_to_filters


@tool(args_schema=ExplainParams)
def db_explain(query_type: str, spec: dict[str, Any]) -> str:
    """对拟执行的查询做 EXPLAIN 预检，返回预估扫描行数与执行计划。

    Args:
        query_type: "single" 或 "join"
        spec: QuerySingleTableParams 或 JoinQueryParams 的字典形式

    返回: JSON 文本，含 rows 预估值和 details 执行计划。
    """
    try:
        if query_type == "single":
            p = QuerySingleTableParams(**spec)
            if p.joins:
                # spec 含 joins 时升级为 JOIN 路径，支持 dotted fields（如 table.field）
                merged_filters = list(p.filters)
                if p.time_range is not None:
                    merged_filters.extend(time_range_to_filters(p.time_range))
                join_p = JoinQueryParams(
                    main_table=p.table,
                    joins=p.joins,
                    columns=p.columns,
                    filters=merged_filters,
                    aggregations=p.aggregations,
                    group_by=p.group_by,
                    order_by=p.order_by,
                    limit=p.limit,
                )
                sql, sql_params = build_join_sql(join_p)
            else:
                sql, sql_params = build_single_table_sql(p)
        elif query_type == "join":
            p = JoinQueryParams(**spec)
            sql, sql_params = build_join_sql(p)
        else:
            return json.dumps({"ok": False, "error": f"未知 query_type: {query_type}"},
                              ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"参数或 SQL 构建失败: {e}"}, ensure_ascii=False)

    result = explain_query(sql, sql_params)
    # 为了让 Agent 更直观，附上 sql 预览（字段名已在 sql_builder 做了校验）
    result["sql_preview"] = sql
    return json.dumps(result, ensure_ascii=False, default=str)
