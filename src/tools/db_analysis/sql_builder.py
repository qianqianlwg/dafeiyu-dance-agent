"""SQL 构建器 - 将结构化参数转换为参数化 SQL。

设计要点：
1. 所有字段/表名通过白名单正则校验，拼接到 SQL 时加反引号
2. 所有值走占位符 %s，绝不拼接到 SQL 字符串
3. 强制 LIMIT（默认 200，上限 500）
4. SELECT 开头，不允许任何其他语句
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from .schemas import (
    Aggregation,
    Filter,
    JoinQueryParams,
    OrderBy,
    QuerySingleTableParams,
    TimeRange,
)

# 标识符规则：字母/数字/下划线/点（用于 table.field）
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?$")
# 纯标识符（无点）
_SIMPLE_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
# 允许 SQL 表达式（如 DATE(create_time)）的宽松字符集
_EXP_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_() ,.'\"%@\-:]*$")

# 黑名单：禁止的危险函数和操作（用于 group_by / columns 中的表达式校验）
_FORBIDDEN_SQL = re.compile(
    r"(?i)\b(?:"
    r"SLEEP\s*\(|BENCHMARK\s*\(|GET_LOCK\s*\(|RELEASE_LOCK\s*\(|LOAD_FILE\s*\("
    r"|INTO\s+(?:OUTFILE|DUMPFILE)"
    r"|CONCAT(?:_WS)?\s*\(|LOAD_DATA\s*"
    r")",
)

ALLOWED_AGG_FUNCS = {"SUM", "COUNT", "AVG", "MIN", "MAX"}
ALLOWED_OPS_SIMPLE = {"=", "!=", ">", ">=", "<", "<=", "LIKE"}
ALLOWED_OPS_LIST = {"IN", "NOT IN"}
ALLOWED_OPS_NULL = {"IS NULL", "IS NOT NULL"}


class SQLBuildError(ValueError):
    """SQL 构建参数错误。"""


# ============================================================
# 标识符处理
# ============================================================

def _wrap_expr_idents(name: str) -> str:
    """给 SQL 表达式中的标识符加反引号，但跳过：
    - 引号内的字符串内容
    - 函数名（后跟 '('的标识符，如 SUBSTRING/COUNT/DATE 等）——加反引号会被 MySQL 误认为用户函数、报 routine 权限错误
    - SQL 关键字（INTERVAL/AS/AND/OR 等）
    """
    # SQL 常见关键字不加反引号
    _SQL_KEYWORDS = {
        "INTERVAL", "AS", "AND", "OR", "NOT", "IS", "NULL",
        "DAY", "WEEK", "MONTH", "YEAR", "HOUR", "MINUTE", "SECOND",
        "CASE", "WHEN", "THEN", "ELSE", "END", "DATE", "DATETIME",
        "DISTINCT", "BETWEEN", "IN", "LIKE",
    }
    parts: list[str] = []
    i = 0
    while i < len(name):
        ch = name[i]
        if ch in ("'", '"'):
            # 引号内的内容原样保留
            close = name.find(ch, i + 1)
            if close == -1:
                close = len(name)
            else:
                close += 1
            parts.append(name[i:close])
            i = close
        elif ch.isalpha() or ch == '_':
            # 提取标识符
            j = i
            while j < len(name) and (name[j].isalnum() or name[j] == '_'):
                j += 1
            ident = name[i:j]
            # 判断是函数名：后面跳过空格后是 '('
            k = j
            while k < len(name) and name[k] == ' ':
                k += 1
            is_func = (k < len(name) and name[k] == '(')
            is_keyword = ident.upper() in _SQL_KEYWORDS
            if is_func or is_keyword:
                parts.append(ident)  # 函数名和关键字保留原始大小写，不加反引号
            else:
                parts.append(f"`{ident}`")
            i = j
        else:
            parts.append(ch)
            i += 1
    return "".join(parts)


def _validate_ident(name: str, allow_dot: bool = False, allow_star: bool = False,
                    allow_expr: bool = False) -> str:
    """校验并返回安全标识符（已带反引号）。

    allow_expr=True 时允许 SQL 表达式（如 DATE(create_time)），
    但会进行黑名单检查。
    """
    name = name.strip()
    if allow_star and name == "*":
        return "*"
    if allow_expr:
        if _FORBIDDEN_SQL.search(name):
            raise SQLBuildError(f"SQL 表达式包含危险操作: {name!r}")
        if not _EXP_IDENT_RE.match(name):
            raise SQLBuildError(f"非法标识符: {name!r}")
        # 纯字段名加反引号
        if _SIMPLE_IDENT_RE.match(name):
            if allow_dot and "." in name:
                t, f = name.split(".", 1)
                return f"`{t}`.`{f}`"
            return f"`{name}`"
        # 表达式：智能处理引号和标识符
        return _wrap_expr_idents(name)
    if allow_dot:
        if not _IDENT_RE.match(name):
            raise SQLBuildError(f"非法标识符: {name!r}")
        if "." in name:
            t, f = name.split(".", 1)
            return f"`{t}`.`{f}`"
        return f"`{name}`"
    else:
        if not _SIMPLE_IDENT_RE.match(name):
            raise SQLBuildError(f"非法标识符: {name!r}")
        return f"`{name}`"


# ============================================================
# WHERE 子句
# ============================================================

def _build_where(filters: list[Filter], time_range: TimeRange | None = None,
                 allow_dotted_fields: bool = False) -> tuple[str, list[Any]]:
    """返回 (where_sql, params)；where_sql 含 WHERE 前缀，无条件时为空串。"""
    clauses: list[str] = []
    params: list[Any] = []

    # 时间范围转为等价 Filter
    if time_range is not None:
        tr_filters = _time_range_to_filters(time_range)
        filters = list(filters) + tr_filters

    for f in filters:
        op = f.op.upper()
        ident = _validate_ident(f.field, allow_dot=allow_dotted_fields)

        if op in ALLOWED_OPS_SIMPLE:
            clauses.append(f"{ident} {op} %s")
            params.append(f.value)
        elif op in ALLOWED_OPS_LIST:
            if not isinstance(f.value, (list, tuple)) or not f.value:
                raise SQLBuildError(f"{op} 的 value 必须是非空列表")
            placeholders = ", ".join(["%s"] * len(f.value))
            clauses.append(f"{ident} {op} ({placeholders})")
            params.extend(f.value)
        elif op == "BETWEEN":
            if not isinstance(f.value, (list, tuple)) or len(f.value) != 2:
                raise SQLBuildError("BETWEEN 的 value 必须是 [start, end] 两元素列表")
            clauses.append(f"{ident} BETWEEN %s AND %s")
            params.extend(f.value)
        elif op in ALLOWED_OPS_NULL:
            clauses.append(f"{ident} {op}")
        else:
            raise SQLBuildError(f"不支持的操作符: {op}")

    if not clauses:
        return "", []
    return " WHERE " + " AND ".join(clauses), params


def time_range_to_filters(tr: TimeRange) -> list[Filter]:
    """TimeRange 语法糖展开成普通 filter（公开接口）。"""
    return _time_range_to_filters(tr)


def _time_range_to_filters(tr: TimeRange) -> list[Filter]:
    """把 TimeRange 语法糖展开成普通 filter。"""
    out: list[Filter] = []
    if tr.last_days is not None and tr.last_days > 0:
        end = date.today()
        start = end - timedelta(days=tr.last_days - 1)
        out.append(Filter(field=tr.field, op="BETWEEN", value=[str(start), str(end)]))
        return out
    if tr.start and tr.end:
        out.append(Filter(field=tr.field, op="BETWEEN", value=[tr.start, tr.end]))
    elif tr.start:
        out.append(Filter(field=tr.field, op=">=", value=tr.start))
    elif tr.end:
        out.append(Filter(field=tr.field, op="<=", value=tr.end))
    return out


# ============================================================
# SELECT 子句
# ============================================================

def _build_select(columns: list[str], aggregations: list[Aggregation],
                  allow_dotted_fields: bool = False) -> str:
    """构建 SELECT 后的字段列表。"""
    parts: list[str] = []

    for c in columns or []:
        parts.append(_validate_ident(c, allow_dot=allow_dotted_fields, allow_star=True,
                                     allow_expr=True))

    for agg in aggregations or []:
        func = agg.func.upper()
        if func not in ALLOWED_AGG_FUNCS:
            raise SQLBuildError(f"不支持的聚合函数: {func}")
        field_sql = _validate_ident(agg.field, allow_dot=allow_dotted_fields, allow_star=True)
        piece = f"{func}({field_sql})"
        if agg.alias:
            alias_sql = _validate_ident(agg.alias, allow_dot=False)
            piece = f"{piece} AS {alias_sql}"
        parts.append(piece)

    if not parts:
        return "*"
    return ", ".join(parts)


def _build_group_by(fields: list[str], allow_dotted_fields: bool = False) -> str:
    if not fields:
        return ""
    idents = [_validate_ident(f, allow_dot=allow_dotted_fields, allow_expr=True) for f in fields]
    return " GROUP BY " + ", ".join(idents)


def _build_order_by(items: list[OrderBy], allow_dotted_fields: bool = False) -> str:
    if not items:
        return ""
    parts: list[str] = []
    for o in items:
        d = o.dir.upper()
        if d not in ("ASC", "DESC"):
            raise SQLBuildError(f"非法排序方向: {o.dir}")
        # allow_expr=True 支持 DATE(field) 等 SQL 表达式作为排序键
        parts.append(f"{_validate_ident(o.field, allow_dot=allow_dotted_fields, allow_expr=True)} {d}")
    return " ORDER BY " + ", ".join(parts)


# ============================================================
# 完整 SQL 构建
# ============================================================

def build_single_table_sql(p: QuerySingleTableParams) -> tuple[str, tuple]:
    """构建单表查询 SQL。"""
    table = _validate_ident(p.table)
    # 过滤 LLM 可能传入的空字符串（如 ["a", "b", ""]）
    columns = [c for c in (p.columns or []) if c.strip()]
    filters = [f for f in (p.filters or []) if (f.field or "").strip()]
    group_by = [g for g in (p.group_by or []) if g.strip()]
    order_by = [o for o in (p.order_by or []) if (o.field or "").strip()]

    select_sql = _build_select(columns, p.aggregations, allow_dotted_fields=False)
    where_sql, params = _build_where(filters, p.time_range, allow_dotted_fields=False)
    group_sql = _build_group_by(group_by, allow_dotted_fields=False)
    order_sql = _build_order_by(order_by, allow_dotted_fields=False)
    limit = max(1, min(int(p.limit or 200), 500))

    sql = f"SELECT {select_sql} FROM {table}{where_sql}{group_sql}{order_sql} LIMIT {limit}"
    return sql, tuple(params)


def build_join_sql(p: JoinQueryParams) -> tuple[str, tuple]:
    """构建多表 JOIN SQL。"""
    main = _validate_ident(p.main_table)
    # 过滤 LLM 可能传入的空字符串
    columns = [c for c in (p.columns or []) if c.strip()]
    filters = [f for f in (p.filters or []) if (f.field or "").strip()]
    group_by = [g for g in (p.group_by or []) if g.strip()]
    order_by = [o for o in (p.order_by or []) if (o.field or "").strip()]

    select_sql = _build_select(columns, p.aggregations, allow_dotted_fields=True)

    join_parts: list[str] = []
    for j in p.joins:
        jt = _validate_ident(j.table)
        left = _validate_ident(f"{p.main_table}.{j.on_left}", allow_dot=True)
        right = _validate_ident(f"{j.table}.{j.on_right}", allow_dot=True)
        typ = j.type.upper()
        if typ not in ("INNER", "LEFT", "RIGHT"):
            raise SQLBuildError(f"非法 JOIN 类型: {typ}")
        join_parts.append(f"{typ} JOIN {jt} ON {left} = {right}")
    joins_sql = " " + " ".join(join_parts) if join_parts else ""

    where_sql, params = _build_where(filters, None, allow_dotted_fields=True)
    group_sql = _build_group_by(group_by, allow_dotted_fields=True)
    order_sql = _build_order_by(order_by, allow_dotted_fields=True)
    limit = max(1, min(int(p.limit or 200), 500))

    sql = f"SELECT {select_sql} FROM {main}{joins_sql}{where_sql}{group_sql}{order_sql} LIMIT {limit}"
    return sql, tuple(params)
