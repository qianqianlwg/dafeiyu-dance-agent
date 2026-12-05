"""Tool 5: db_preset_query - 预定义查询模板。

覆盖 4 个最高频的聚合分析场景（都强制返回聚合结果，不返回明细）：
- time_series_trend:   按时间分桶趋势（day/week/month）
- group_ranking:       分组排行 Top N
- period_over_period:  环比（对比上一周期），自动计算差值/百分比
- year_over_year:      同比（对比去年同期），支持多指标/分组

所有模板均支持 joins 参数，可关联额外表做过滤。
内部复用 build_single_table_sql / build_join_sql，继承完整安全机制。
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any

from langchain_core.tools import tool

from .safety import execute_safe_query
from .schemas import (
    Aggregation,
    Filter,
    JoinQueryParams,
    JoinSpec,
    OrderBy,
    PresetQueryParams,
    QuerySingleTableParams,
    TimeRange,
)
from .sql_builder import build_join_sql, build_single_table_sql


# ============================================================
# 内部工具函数
# ============================================================

_VALID_AGG_FUNCS = {"SUM", "AVG", "MAX", "MIN", "COUNT"}


def _parse_filters(raw: list | None) -> list[Filter]:
    """把 dict 列表解析为 Filter 列表，忽略非法项。"""
    out: list[Filter] = []
    for f in (raw or []):
        try:
            out.append(Filter(**f) if isinstance(f, dict) else f)
        except Exception:
            pass
    return out


def _parse_joins(raw: list | None) -> list[JoinSpec]:
    """把 dict 列表解析为 JoinSpec 列表，忽略非法项。"""
    out: list[JoinSpec] = []
    for j in (raw or []):
        try:
            out.append(JoinSpec(**j) if isinstance(j, dict) else j)
        except Exception:
            pass
    return out


def _run_query(
    table: str,
    joins: list[JoinSpec],
    aggregations: list[Aggregation],
    filters: list[Filter],
    group_by: list[str] | None = None,
    limit: int = 500,
) -> dict:
    """统一执行单表或多表聚合查询。有 joins 时走 build_join_sql，否则走 build_single_table_sql。"""
    if joins:
        q = JoinQueryParams(
            main_table=table,
            joins=joins,
            aggregations=aggregations,
            filters=filters,
            group_by=group_by or [],
            limit=limit,
        )
        sql, params = build_join_sql(q)
    else:
        q = QuerySingleTableParams(
            table=table,
            aggregations=aggregations,
            filters=filters,
            group_by=group_by or [],
            limit=limit,
        )
        sql, params = build_single_table_sql(q)
    return execute_safe_query(sql, params, primary_table=table)


# ============================================================
# 模板实现
# ============================================================

def _period_over_period(p: dict) -> dict:
    """环比：对比 end_date 与前一周期的指标，自动计算差值与百分比。

    支持 joins 参数关联额外表做过滤（如关联 nr_helper_account 过滤 platform）。
    """
    table = p["table"]
    value_field = p["value_field"]
    time_field = p["time_field"]
    gran = p.get("granularity", "day")
    agg_func = str(p.get("agg_func", "SUM")).upper()
    if agg_func not in _VALID_AGG_FUNCS:
        return {"ok": False, "error": f"不支持的聚合函数: {agg_func}，可选: {', '.join(sorted(_VALID_AGG_FUNCS))}"}

    end_date_str = p.get("end_date") or str(date.today())
    end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()

    if gran == "day":
        curr_start = curr_end = end_date
        prev_start = prev_end = end_date - timedelta(days=1)
    elif gran == "week":
        curr_start = end_date - timedelta(days=6)
        curr_end = end_date
        prev_start = curr_start - timedelta(days=7)
        prev_end = curr_end - timedelta(days=7)
    elif gran == "month":
        curr_start = end_date.replace(day=1)
        curr_end = end_date
        if curr_start.month == 1:
            prev_start = curr_start.replace(year=curr_start.year - 1, month=12)
        else:
            prev_start = curr_start.replace(month=curr_start.month - 1)
        prev_end = curr_start - timedelta(days=1)
    else:
        return {"ok": False, "error": f"不支持的 granularity: {gran}，可选 day/week/month"}

    extra_filters = _parse_filters(p.get("filters"))
    joins = _parse_joins(p.get("joins"))
    aggregations = [Aggregation(func=agg_func, field=value_field, alias="value")]

    curr_filters = extra_filters + [Filter(field=time_field, op="BETWEEN", value=[str(curr_start), str(curr_end)])]
    prev_filters = extra_filters + [Filter(field=time_field, op="BETWEEN", value=[str(prev_start), str(prev_end)])]

    curr_res = _run_query(table, joins, aggregations, curr_filters, limit=1)
    prev_res = _run_query(table, joins, aggregations, prev_filters, limit=1)

    def _extract_value(res: dict):
        if not res.get("ok"):
            return None
        rows = res.get("rows") or []
        return rows[0].get("value") if rows else None

    curr_val = _extract_value(curr_res)
    prev_val = _extract_value(prev_res)

    change_info: dict[str, Any] = {}
    try:
        c = float(curr_val) if curr_val is not None else None
        pr = float(prev_val) if prev_val is not None else None
        if c is not None and pr is not None:
            change_info["change_abs"] = round(c - pr, 4)
            change_info["change_pct"] = round((c - pr) / pr * 100, 2) if pr != 0 else None
            change_info["direction"] = "up" if c > pr else ("down" if c < pr else "flat")
    except (ValueError, TypeError, ZeroDivisionError):
        pass

    return {
        "ok": curr_res.get("ok", False) and prev_res.get("ok", False),
        "template": "period_over_period",
        "aggregation": agg_func,
        "current_value": curr_val,
        "previous_value": prev_val,
        "current_range": [str(curr_start), str(curr_end)],
        "previous_range": [str(prev_start), str(prev_end)],
        "change": change_info or None,
    }


def _year_over_year(p: dict) -> dict:
    """同比：对比当期与去年同期，支持多指标/分组/joins。

    支持 joins 参数关联额外表做过滤（如关联 nr_helper_account 按 platform 过滤）。
    """
    table = p["table"]
    # 兼容旧版单字段写法
    value_fields: list[str] = p.get("value_fields") or ([p["value_field"]] if p.get("value_field") else [])
    if not value_fields:
        return {"ok": False, "error": "必须提供 value_field 或 value_fields"}
    time_field = p["time_field"]
    group_by: list[str] = p.get("group_by") or []
    gran = p.get("granularity", "day")
    agg_func = str(p.get("agg_func", "SUM")).upper()
    if agg_func not in _VALID_AGG_FUNCS:
        return {"ok": False, "error": f"不支持的聚合函数: {agg_func}"}

    d_str = p.get("date") or str(date.today())
    curr_date = datetime.strptime(d_str, "%Y-%m-%d").date()

    # 根据 granularity 计算当期 / 去年同期时间范围
    if gran == "month":
        curr_start = curr_date.replace(day=1)
        if curr_start.month == 12:
            curr_end = curr_start.replace(year=curr_start.year + 1, month=1, day=1) - timedelta(days=1)
        else:
            curr_end = curr_start.replace(month=curr_start.month + 1, day=1) - timedelta(days=1)
        prev_start = curr_start.replace(year=curr_start.year - 1)
        prev_end = curr_end.replace(year=curr_end.year - 1)
        curr_tf = Filter(field=time_field, op="BETWEEN", value=[str(curr_start), str(curr_end)])
        prev_tf = Filter(field=time_field, op="BETWEEN", value=[str(prev_start), str(prev_end)])
    elif gran == "week":
        curr_start = curr_date - timedelta(days=curr_date.weekday())
        curr_end = curr_start + timedelta(days=6)
        prev_start = curr_start - timedelta(weeks=52)
        prev_end = curr_end - timedelta(weeks=52)
        curr_tf = Filter(field=time_field, op="BETWEEN", value=[str(curr_start), str(curr_end)])
        prev_tf = Filter(field=time_field, op="BETWEEN", value=[str(prev_start), str(prev_end)])
    else:  # day
        curr_start = curr_end = curr_date
        prev_start = prev_end = curr_date.replace(year=curr_date.year - 1)
        curr_tf = Filter(field=time_field, op="=", value=str(curr_start))
        prev_tf = Filter(field=time_field, op="=", value=str(prev_start))

    extra_filters = _parse_filters(p.get("filters"))
    joins = _parse_joins(p.get("joins"))
    aggregations = [
        Aggregation(func=agg_func, field=f, alias=f"{agg_func.lower()}_{f}")
        for f in value_fields
    ]

    curr_res = _run_query(table, joins, aggregations, extra_filters + [curr_tf], group_by, limit=500)
    prev_res = _run_query(table, joins, aggregations, extra_filters + [prev_tf], group_by, limit=500)

    return {
        "ok": curr_res.get("ok", False) and prev_res.get("ok", False),
        "template": "year_over_year",
        "aggregation": agg_func,
        "granularity": gran,
        "current_range": [str(curr_start), str(curr_end)],
        "previous_range": [str(prev_start), str(prev_end)],
        "group_by": group_by,
        "current_rows": curr_res.get("rows") or [],
        "previous_rows": prev_res.get("rows") or [],
    }


def _time_series_trend(p: dict) -> dict:
    """时间分桶趋势：按 day/week/month 聚合，强制返回聚合结果。

    例：最近 30 天按平台分组的播放量趋势
    返回行数：last_n × group_by 各字段取值数，通常几十到几百行。
    """
    table = p["table"]
    time_field = p["time_field"]
    gran = p.get("granularity", "day")
    last_n = int(p.get("last_n", 30))
    if last_n < 1 or last_n > 365:
        return {"ok": False, "error": "last_n 必须介于 1-365"}

    value_fields: list[str] = p.get("value_fields") or ([p["value_field"]] if p.get("value_field") else [])
    if not value_fields:
        return {"ok": False, "error": "必须提供 value_field 或 value_fields"}
    agg_func = str(p.get("agg_func", "SUM")).upper()
    if agg_func not in _VALID_AGG_FUNCS:
        return {"ok": False, "error": f"不支持的聚合函数: {agg_func}"}

    # 时间分桶表达式（优先选只读账号允许的函数：SUBSTRING/YEARWEEK/CAST）
    # 某些安全策略下 DATE/DATE_FORMAT/LEFT 被 denied for routine，但 SUBSTRING 通常允许
    if gran == "day":
        bucket_expr = f"SUBSTRING({time_field}, 1, 10)"
        days_back = last_n - 1
    elif gran == "week":
        bucket_expr = f"YEARWEEK({time_field}, 1)"
        days_back = last_n * 7 - 1
    elif gran == "month":
        bucket_expr = f"SUBSTRING({time_field}, 1, 7)"
        # 近似 last_n 个月
        days_back = last_n * 31 - 1
    else:
        return {"ok": False, "error": f"不支持的 granularity: {gran}\uff0c可选 day/week/month"}

    end = date.today()
    start = end - timedelta(days=days_back)
    end_str = p.get("end_date")
    if end_str:
        end = datetime.strptime(end_str, "%Y-%m-%d").date()
        start = end - timedelta(days=days_back)

    # 主表或外关联表：joins 下时间字段可能是 "main.field"。
    extra_filters = _parse_filters(p.get("filters"))
    joins = _parse_joins(p.get("joins"))
    user_group_by: list[str] = p.get("group_by") or []

    # 聚合列（alias 需为合法标识符，特殊符号替换）
    def _safe_alias(f: str) -> str:
        return f.replace(".", "_").replace("*", "all")
    aggregations = [
        Aggregation(func=agg_func, field=f, alias=f"{agg_func.lower()}_{_safe_alias(f)}")
        for f in value_fields
    ]

    # GROUP BY = [时间桶] + 用户额外分组
    full_group_by = [bucket_expr] + list(user_group_by)

    time_filter = Filter(field=time_field, op="BETWEEN", value=[str(start), str(end)])
    all_filters = extra_filters + [time_filter]

    # 为了让 columns 里有时间桶可读，走定制化路径：在 select_columns 里加上 bucket_expr
    # 由于 _run_query 仅接受 aggregations + group_by，这里手动构造 sql。
    if joins:
        q = JoinQueryParams(
            main_table=table,
            joins=joins,
            columns=full_group_by,  # SELECT 里带上时间桶和分组字段
            aggregations=aggregations,
            filters=all_filters,
            group_by=full_group_by,
            order_by=[OrderBy(field=bucket_expr, dir="ASC")],
            limit=500,
        )
        sql, sql_params = build_join_sql(q)
    else:
        q = QuerySingleTableParams(
            table=table,
            columns=full_group_by,
            aggregations=aggregations,
            filters=all_filters,
            group_by=full_group_by,
            order_by=[OrderBy(field=bucket_expr, dir="ASC")],
            limit=500,
        )
        sql, sql_params = build_single_table_sql(q)

    res = execute_safe_query(sql, sql_params, primary_table=table)

    # 后处理：把表达式列名重命名为 'bucket'、让返回结果可读
    rows = res.get("rows") or []
    if rows and isinstance(rows[0], dict):
        # 找到表达式列（不是 group_by 中的裸字段）重命名为 bucket
        renamed_rows = []
        for r in rows:
            new_row = {}
            for k, v in r.items():
                # 包含括号或反引号表示是表达式列
                if ("(" in k or "`" in k) and k not in user_group_by:
                    new_row["bucket"] = v
                else:
                    new_row[k] = v
            renamed_rows.append(new_row)
        rows = renamed_rows

    return {
        "ok": res.get("ok", False),
        "template": "time_series_trend",
        "granularity": gran,
        "aggregation": agg_func,
        "time_range": [str(start), str(end)],
        "group_by": user_group_by,
        "rows": rows,
        "row_count": res.get("row_count"),
        "error": res.get("error"),
    }


def _group_ranking(p: dict) -> dict:
    """分组排行 Top N：GROUP BY + ORDER BY 聚合值 + LIMIT N。

    例：近一个月播放量 Top 10 账号。
    返回行数严格受 n 控制（1-200）。
    """
    table = p["table"]
    user_group_by: list[str] = p.get("group_by") or []
    if not user_group_by:
        return {"ok": False, "error": "必须提供 group_by"}

    metrics_raw = p.get("metrics") or []
    if not metrics_raw:
        return {"ok": False, "error": "必须提供 metrics\uff0c格式: [{func, field, alias}]"}
    aggregations: list[Aggregation] = []
    for m in metrics_raw:
        try:
            aggregations.append(Aggregation(**m) if isinstance(m, dict) else m)
        except Exception as e:
            return {"ok": False, "error": f"metrics 参数非法: {e}"}

    n = int(p.get("n", 10))
    if n < 1 or n > 200:
        return {"ok": False, "error": "n 必须介于 1-200"}

    order_alias = p.get("order_by") or aggregations[0].alias or aggregations[0].field
    order_dir = str(p.get("order", "DESC")).upper()
    if order_dir not in ("ASC", "DESC"):
        order_dir = "DESC"

    extra_filters = _parse_filters(p.get("filters"))
    joins = _parse_joins(p.get("joins"))
    time_range_raw = p.get("time_range")
    time_range = TimeRange(**time_range_raw) if isinstance(time_range_raw, dict) else None

    # 时间范围转为 filter（多表路径需人工展开）
    if time_range is not None:
        from .sql_builder import time_range_to_filters
        extra_filters = list(extra_filters) + list(time_range_to_filters(time_range))

    if joins:
        q = JoinQueryParams(
            main_table=table,
            joins=joins,
            columns=list(user_group_by),
            aggregations=aggregations,
            filters=extra_filters,
            group_by=user_group_by,
            order_by=[OrderBy(field=order_alias, dir=order_dir)],
            limit=n,
        )
        sql, sql_params = build_join_sql(q)
    else:
        q = QuerySingleTableParams(
            table=table,
            columns=list(user_group_by),
            aggregations=aggregations,
            filters=extra_filters,
            group_by=user_group_by,
            order_by=[OrderBy(field=order_alias, dir=order_dir)],
            limit=n,
        )
        sql, sql_params = build_single_table_sql(q)

    res = execute_safe_query(sql, sql_params, primary_table=table)
    return {
        "ok": res.get("ok", False),
        "template": "group_ranking",
        "group_by": user_group_by,
        "order_by": order_alias,
        "order": order_dir,
        "n": n,
        "rows": res.get("rows") or [],
        "row_count": res.get("row_count"),
        "error": res.get("error"),
    }


# ============================================================
# 主入口
# ============================================================

@tool(args_schema=PresetQueryParams)
def db_preset_query(template: str, params: dict[str, Any] | None = None) -> str:
    """预定义聚合分析模板。强制返回聚合结果（几十到几百行），不会返回明细。

    【何时优先使用】
    - 看趋势（最近 N 天/周/月的某指标变化） → time_series_trend
    - Top N 排行（分组后取前几名） → group_ranking
    - 环比分析（对比上一周期） → period_over_period
    - 同比分析（对比去年同期） → year_over_year

    【该避免的场景】
    - 查明细（某个账号的详情、某个记录的完整信息）请用 db_query_single。

    支持的模板：

    time_series_trend（时间趋势）
      params: {
        "table": str,
        "time_field": str,
        "value_field": str  或  "value_fields": [str,...],
        "granularity": "day|week|month",   # 默认 day
        "last_n": int,                     # 时间桶个数，默认 30
        "end_date": "yyyy-mm-dd",          # 默认今天
        "agg_func": "SUM|AVG|COUNT|MAX|MIN",  # 默认 SUM
        "group_by": [str,...],             # 额外分组，可选
        "filters": [{field,op,value},...],
        "joins": [{table,on_left,on_right,type},...],
      }
      返回: rows（按时间桶 + 分组聘合，含聚合值）

    group_ranking（分组排行 Top N）
      params: {
        "table": str,
        "group_by": [str,...],             # 分组字段，必填
        "metrics": [{func, field, alias},...],  # 聚合指标，必填
        "order_by": str,                   # 按哪个别名排序，默认第一个指标
        "order": "ASC|DESC",               # 默认 DESC
        "n": int,                          # Top N，默认 10，上限 200
        "time_range": {field, last_days}、或 {field, start, end},  # 可选
        "filters": [{field,op,value},...],
        "joins": [{table,on_left,on_right,type},...],
      }
      返回: rows（最多 n 行，含分组字段 + 聚合指标）

    period_over_period（环比）
      params: {
        "table": str,
        "value_field": str,
        "time_field": str,
        "granularity": "day|week|month",
        "end_date": "yyyy-mm-dd",
        "agg_func": "SUM|AVG|COUNT|MAX|MIN",
        "filters": [...], "joins": [...],
      }
      返回: current_value/previous_value + change_abs/change_pct/direction

    year_over_year（同比）
      params: {
        "table": str,
        "value_field" 或 "value_fields": [...],
        "time_field": str,
        "date": "yyyy-mm-dd",
        "granularity": "day|week|month",
        "agg_func": "SUM|AVG|COUNT|MAX|MIN",
        "group_by": [...], "filters": [...], "joins": [...],
      }
      返回: current_rows/previous_rows

    返回 JSON 文本。
    """
    p = params or {}
    try:
        if template == "time_series_trend":
            result = _time_series_trend(p)
        elif template == "group_ranking":
            result = _group_ranking(p)
        elif template == "period_over_period":
            result = _period_over_period(p)
        elif template == "year_over_year":
            result = _year_over_year(p)
        else:
            return json.dumps(
                {
                    "ok": False,
                    "error": (
                        f"未知模板: {template}\uff0c可选: "
                        "time_series_trend, group_ranking, period_over_period, year_over_year"
                    ),
                },
                ensure_ascii=False,
            )
    except Exception as e:
        return json.dumps({"ok": False, "error": f"模板执行失败: {e}"}, ensure_ascii=False)

    return json.dumps(result, ensure_ascii=False, default=str)
