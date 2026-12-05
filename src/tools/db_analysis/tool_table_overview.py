"""Tool: db_table_overview - 表总览查询。

一次调用返回表的全局信息（总行数 + 时间范围 + 枚举分布 + 数值统计），
代替 Agent 多次试探查询，是「我先看看这张表长什么样」场景的首选。

返回信息（按需开启）：
- row_count:       表总行数（COUNT(*)）
- time_range:      时间字段的 min/max（最早/最晚记录）
- enum_distribution: 枚举字段的 GROUP BY COUNT 分布
- numeric_stats:   数值字段的 min/max/avg/non_null_count
"""

from __future__ import annotations

import json

from langchain_core.tools import tool

from .safety import execute_safe_query
from .schemas import Aggregation, OrderBy, QuerySingleTableParams, TableOverviewParams
from .sql_builder import build_single_table_sql

# 枚举字段分布最多返回的取值数（防止字段误填为高基数列时炸结果）
_ENUM_TOP_N = 50


def _query_row_count(table: str) -> dict:
    """表总行数：优先用 information_schema.tables 取近似值（不扫表）。

    原因：COUNT(*) 不带 WHERE 会被扫描预算阈值拦截，而 information_schema 的
    table_rows 指标是 MySQL 维护的近似值，不扫表、足够用于总览。
    """
    try:
        from src.db.connection import get_db_connection
        conn = get_db_connection()
    except Exception as e:
        return {"ok": False, "error": f"数据库连接失败: {e}"}
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT TABLE_ROWS AS cnt FROM information_schema.tables "
                "WHERE table_schema = DATABASE() AND table_name = %s LIMIT 1",
                (table,),
            )
            row = cur.fetchone()
            if not row:
                return {"ok": False, "error": f"表 {table} 不存在"}
            cnt = row.get("cnt") if isinstance(row, dict) else row[0]
            return {"ok": True, "rows": [{"cnt": cnt}]}
    except Exception as e:
        return {"ok": False, "error": f"查询 information_schema 失败: {e}"}
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _query_time_range(table: str, time_field: str) -> dict:
    p = QuerySingleTableParams(
        table=table,
        aggregations=[
            Aggregation(func="MIN", field=time_field, alias="min_time"),
            Aggregation(func="MAX", field=time_field, alias="max_time"),
            Aggregation(func="COUNT", field=time_field, alias="non_null_count"),
        ],
        limit=1,
    )
    sql, params = build_single_table_sql(p)
    # 总览查询必须扫全表才能拿全局 min/max，跳过扫描预算阈值，依靠 5秒超时作为安全兑底
    return execute_safe_query(sql, params, primary_table=table)


def _query_enum_distribution(table: str, field: str) -> dict:
    p = QuerySingleTableParams(
        table=table,
        columns=[field],
        aggregations=[Aggregation(func="COUNT", field="*", alias="cnt")],
        group_by=[field],
        order_by=[OrderBy(field="cnt", dir="DESC")],
        limit=_ENUM_TOP_N,
    )
    sql, params = build_single_table_sql(p)
    return execute_safe_query(sql, params, primary_table=table)


def _query_numeric_stats(table: str, field: str) -> dict:
    p = QuerySingleTableParams(
        table=table,
        aggregations=[
            Aggregation(func="MIN", field=field, alias="min_val"),
            Aggregation(func="MAX", field=field, alias="max_val"),
            Aggregation(func="AVG", field=field, alias="avg_val"),
            Aggregation(func="COUNT", field=field, alias="non_null_count"),
        ],
        limit=1,
    )
    sql, params = build_single_table_sql(p)
    return execute_safe_query(sql, params, primary_table=table)


@tool(args_schema=TableOverviewParams)
def db_table_overview(
    table: str,
    time_field: str | None = None,
    enum_fields: list[str] | None = None,
    numeric_fields: list[str] | None = None,
) -> str:
    """一次性返回表总览信息，避免 Agent 多次试探查询。

    【何时使用】
    - 需要了解表的整体规模、数据时间范围、字段取值分布时
    - 想知道「这张表有没有数据」、「数据是哪个时间段的」、「platform 字段取哪些值」时
    - 写聚合查询前先做一次"地形侦察"

    【返回内容】（按传入参数选择性返回）
    - row_count:           表总行数
    - time_range:          time_field 的 min/max + 非空行数（提供 time_field 时）
    - enum_distribution:   每个 enum_field 的 Top 50 取值及计数
    - numeric_stats:       每个 numeric_field 的 min/max/avg/non_null_count

    参数：
    - table: 表名（必填）
    - time_field: 时间字段名，传入后返回该字段的 min/max
    - enum_fields: 枚举/状态字段列表，每个返回 GROUP BY COUNT Top 50
    - numeric_fields: 数值字段列表，每个返回 min/max/avg/非空数

    返回 JSON 文本：
    {
      "ok": true,
      "table": "xxx",
      "row_count": N,
      "time_range": {"field": "...", "min_time": "...", "max_time": "...", "non_null_count": N},
      "enum_distribution": {"field_name": [{"field_name": "...", "cnt": N}, ...], ...},
      "numeric_stats": {"field_name": {"min_val": ..., "max_val": ..., "avg_val": ..., "non_null_count": ...}, ...},
      "errors": {"section": "原因", ...}   # 如果某段查询失败，记录到这里，主流程继续
    }
    """
    enum_fields = enum_fields or []
    numeric_fields = numeric_fields or []

    out: dict = {"ok": True, "table": table}
    errors: dict[str, str] = {}

    # 1. 总行数
    try:
        rc_res = _query_row_count(table)
        if rc_res.get("ok"):
            rows = rc_res.get("rows") or []
            out["row_count"] = rows[0].get("cnt") if rows else None
        else:
            errors["row_count"] = rc_res.get("error", "未知错误")
    except Exception as e:
        errors["row_count"] = f"执行异常: {e}"

    # 2. 时间范围
    if time_field:
        try:
            tr_res = _query_time_range(table, time_field)
            if tr_res.get("ok"):
                rows = tr_res.get("rows") or []
                if rows:
                    r = rows[0]
                    out["time_range"] = {
                        "field": time_field,
                        "min_time": r.get("min_time"),
                        "max_time": r.get("max_time"),
                        "non_null_count": r.get("non_null_count"),
                    }
            else:
                errors["time_range"] = tr_res.get("error", "未知错误")
        except Exception as e:
            errors["time_range"] = f"执行异常: {e}"

    # 3. 枚举分布
    if enum_fields:
        enum_out: dict[str, list] = {}
        for f in enum_fields:
            try:
                er = _query_enum_distribution(table, f)
                if er.get("ok"):
                    enum_out[f] = er.get("rows") or []
                else:
                    errors[f"enum.{f}"] = er.get("error", "未知错误")
            except Exception as e:
                errors[f"enum.{f}"] = f"执行异常: {e}"
        if enum_out:
            out["enum_distribution"] = enum_out

    # 4. 数值统计
    if numeric_fields:
        num_out: dict[str, dict] = {}
        for f in numeric_fields:
            try:
                nr = _query_numeric_stats(table, f)
                if nr.get("ok"):
                    rows = nr.get("rows") or []
                    if rows:
                        num_out[f] = rows[0]
                else:
                    errors[f"numeric.{f}"] = nr.get("error", "未知错误")
            except Exception as e:
                errors[f"numeric.{f}"] = f"执行异常: {e}"
        if num_out:
            out["numeric_stats"] = num_out

    if errors:
        out["errors"] = errors

    return json.dumps(out, ensure_ascii=False, default=str)
