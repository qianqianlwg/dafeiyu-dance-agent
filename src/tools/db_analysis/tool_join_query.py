"""Tool 4: db_join_query - 多表 JOIN 查询。

多表关联场景使用。调用前 Agent 必须通过 db_get_table 确认主表的 relations 区块，
然后按 "关联关系" 表格中列出的 on_clause 指定 on_left / on_right。
"""

from __future__ import annotations

import json

from langchain_core.tools import tool

from .safety import execute_safe_query
from .schemas import JoinQueryParams
from .sql_builder import build_join_sql


@tool(args_schema=JoinQueryParams)
def db_join_query(
    main_table: str,
    joins: list | None = None,
    columns: list[str] | None = None,
    filters: list | None = None,
    aggregations: list | None = None,
    group_by: list[str] | None = None,
    order_by: list | None = None,
    limit: int = 200,
) -> str:
    """对多张表执行关联查询。

    关联关系必须先通过 db_get_table 查看主表 L2 文档的"关联关系"章节确认。
    不要任意指定无索引的 JOIN 键，否则会被 EXPLAIN 预检拒绝。

    参数结构：
    - joins 项: {"table", "on_left", "on_right", "type": "INNER"|"LEFT"|"RIGHT"}
    - columns/filters/aggregations 中字段用 "table.field" 形式消除歧义
    - 其余字段含义与 db_query_single 相同

    返回 JSON 文本，格式同 db_query_single。
    """
    try:
        params = JoinQueryParams(
            main_table=main_table,
            joins=joins or [],
            columns=columns or [],
            filters=filters or [],
            aggregations=aggregations or [],
            group_by=group_by or [],
            order_by=order_by or [],
            limit=limit,
        )
    except Exception as e:
        return json.dumps({"ok": False, "error": f"参数校验失败: {e}"}, ensure_ascii=False)

    try:
        sql, sql_params = build_join_sql(params)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"SQL 构建失败: {e}"}, ensure_ascii=False)

    result = execute_safe_query(sql, sql_params, primary_table=params.main_table)
    return json.dumps(result, ensure_ascii=False, default=str)
