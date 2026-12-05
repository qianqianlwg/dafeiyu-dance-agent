"""SQL 安全执行中间件 - 所有数据查询工具的唯一出口。

安全机制（按执行顺序）：
1. 入参校验：构建好的 SQL 必须以 SELECT 开头，禁止多语句
2. EXPLAIN 预检：预估扫描行数 ≤ 300,000（统一阈值），超过即拦截
3. 注入 MAX_EXECUTION_TIME hint（5 秒超时）
4. 参数化执行
5. 结果裁剪：>500 行截断，>32KB 截断到前 5 行
6. 错误翻译：MySQL 原始错误 → Agent 友好提示
"""

from __future__ import annotations

import json
import re

from src.db import get_db_connection

# ============================================================
# 参数阈值（按决策确认）
# ============================================================

DEFAULT_LIMIT = 100
MAX_LIMIT = 500
TIMEOUT_MS = 5000
RESULT_ROW_SUMMARY = 500  # 完整模式（full_result=True）最多返回行数
PREVIEW_ROW_LIMIT = 300   # 预览模式（full_result=False）最多返回行数
RESULT_BYTE_LIMIT = 32 * 1024
# EXPLAIN 预估扫描行数上限（统一阈值）
EXPLAIN_ROW_LIMIT = 300_000


# ============================================================
# SQL 预检
# ============================================================

_SELECT_RE = re.compile(r"^\s*SELECT\s", re.IGNORECASE)
# 禁止多语句
_FORBIDDEN_RE = re.compile(r";\s*\S", re.IGNORECASE)
# 禁用的危险关键字
# 禁用的危险关键字——要求前面必须是空白或字符串开头，后面是空白或括号，
# 避免误杀字段名（如 create_time 中的 create）。
_FORBIDDEN_KEYWORDS = re.compile(
    r"(?i)(?:^|(?<=\s))(?:"
    r"UPDATE|DELETE|INSERT|DROP|ALTER|CREATE|TRUNCATE|REPLACE|GRANT|REVOKE|"
    r"LOAD_FILE(?=\()|INTO\s+OUTFILE|INTO\s+DUMPFILE|"
    r"SLEEP(?=\()|BENCHMARK(?=\()|GET_LOCK(?=\()"
    r")(?:\s|\(|$)",
)


def _is_safe_select(sql: str) -> tuple[bool, str]:
    """判定 SQL 是否为安全 SELECT。返回 (ok, reason)。"""
    if not _SELECT_RE.match(sql):
        return False, "只允许 SELECT 查询"
    if _FORBIDDEN_RE.search(sql):
        return False, "禁止多语句查询（检测到分号后内容）"
    if _FORBIDDEN_KEYWORDS.search(sql):
        return False, "SQL 包含禁止的关键字（数据修改/文件操作/延时函数）"
    return True, ""


def _inject_timeout_hint(sql: str) -> str:
    """在 SELECT 后注入 MAX_EXECUTION_TIME hint。"""
    hint = f"/*+ MAX_EXECUTION_TIME({TIMEOUT_MS}) */ "
    return _SELECT_RE.sub(f"SELECT {hint}", sql, count=1)


# ============================================================
# EXPLAIN 预检
# ============================================================

def _explain_estimate(conn, sql: str, params: tuple) -> dict:
    """EXPLAIN 预检。返回 {rows, details, allowed, reason}。"""
    try:
        with conn.cursor() as cur:
            cur.execute("EXPLAIN " + sql, params)
            rows = cur.fetchall()
    except Exception as e:
        return {"rows": 0, "details": [], "allowed": True, "reason": f"EXPLAIN 失败: {e}"}

    estimated = 0
    is_full_scan = False
    for r in rows:
        n = r.get("rows") or r.get("Rows") or 0
        try:
            n = int(n)
        except (TypeError, ValueError):
            n = 0
        estimated = max(estimated, n)
        scan_type = str(r.get("type") or r.get("Type") or "").upper()
        if scan_type == "ALL":
            is_full_scan = True

    if estimated > EXPLAIN_ROW_LIMIT:
        return {"rows": estimated, "is_full_scan": is_full_scan, "details": list(rows),
                "allowed": False, "reason": (
                    f"查询预估扫描 {estimated} 行，超过上限 {EXPLAIN_ROW_LIMIT} 行。"
                    f"请增加过滤条件、缩小时间范围，或改用已建立索引的字段。"
                )}

    return {"rows": estimated, "is_full_scan": is_full_scan, "details": list(rows), "allowed": True, "reason": ""}


# ============================================================
# 结果裁剪
# ============================================================

def _enforce_byte_limit(payload: dict) -> dict:
    """字节数超限时强制截断到前 5 行。"""
    s = json.dumps(payload, ensure_ascii=False, default=str)
    if len(s.encode("utf-8")) <= RESULT_BYTE_LIMIT:
        return payload
    rows = payload.get("rows", [])
    if len(rows) > 5:
        payload["rows"] = rows[:5]
        payload["row_count"] = len(rows)  # 保留原始总数
        payload["hint"] = (payload.get("hint", "") +
                           f"；结果超出 {RESULT_BYTE_LIMIT} 字节上限，已截断到 5 行")
    return payload


# ============================================================
# 错误翻译
# ============================================================

_UNKNOWN_COLUMN_RE = re.compile(r"Unknown column '([^']+)' in", re.IGNORECASE)
_UNKNOWN_TABLE_RE = re.compile(r"Table '[^']*\.([^'.]+)' doesn't exist", re.IGNORECASE)


def _translate_error(err: Exception) -> str:
    """将 MySQL 原始错误翻译为 Agent 友好提示。"""
    msg = str(err)
    m = _UNKNOWN_COLUMN_RE.search(msg)
    if m:
        return (
            f"字段 '{m.group(1)}' 不存在。请先调用 db_get_table 获取该表的字段列表，"
            "确认字段名后再重试。"
        )
    m = _UNKNOWN_TABLE_RE.search(msg)
    if m:
        return (
            f"表 '{m.group(1)}' 不存在。请先调用 db_search_term 或查看 L1 索引，"
            "确认表名后再重试。"
        )
    if "max_statement_time" in msg.lower() or "1317" in msg or "timeout" in msg.lower():
        return "查询超时（>5秒）。请增加过滤条件、缩小时间范围或使用聚合函数减少数据量。"
    return f"查询执行失败: {msg}"


# ============================================================
# 对外统一执行函数
# ============================================================

def execute_safe_query(
    sql: str,
    params: tuple,
    primary_table: str | None = None,
) -> dict:
    """安全执行一条 SELECT 查询。

    Args:
        sql: 已由 sql_builder 构建的 SQL（参数化）
        params: 对应的参数元组
        primary_table: 主表名（用于 EXPLAIN 预检）

    返回:
        dict，结构如下之一：
        - {"ok": True, "rows": [...]}                       # 结果在阈值内
        - {"ok": True, "rows": [...], "truncated": True,     # 结果被截断
                   "row_count": N, "hint": "请缩小范围"}
        - {"ok": False, "error": "..."}
    """
    # 1. SQL 安全性校验
    ok, reason = _is_safe_select(sql)
    if not ok:
        return {"ok": False, "error": reason}

    # 2. 注入超时 hint
    sql_with_hint = _inject_timeout_hint(sql)

    # 3. 建立连接
    try:
        conn = get_db_connection()
    except Exception as e:
        return {"ok": False, "error": f"数据库连接失败: {e}"}

    try:
        # 4. EXPLAIN 预检（用原 SQL，避免 hint 干扰）
        if primary_table:
            est = _explain_estimate(conn, sql, params)
            if not est.get("allowed", True):
                return {"ok": False, "error": est.get("reason", ""), "explain_rows": est["rows"]}

        # 5. 执行
        try:
            with conn.cursor() as cur:
                cur.execute(sql_with_hint, params)
                rows = cur.fetchall() or []
                rows = [dict(r) for r in rows]
        except Exception as e:
            return {"ok": False, "error": _translate_error(e)}

        # 6. 结果裁剪：最多返回 RESULT_ROW_SUMMARY 行，超出的提示缩小范围
        if len(rows) > RESULT_ROW_SUMMARY:
            payload = {
                "ok": True,
                "rows": rows[:RESULT_ROW_SUMMARY],
                "row_count": len(rows),
                "truncated": True,
                "hint": f"查询返回 {len(rows)} 行数据，已截断到前 {RESULT_ROW_SUMMARY} 行。"
                        f"如需查看完整或特定范围数据，请缩小时间范围或添加过滤条件。",
            }
        else:
            payload = {"ok": True, "rows": rows, "row_count": len(rows)}

        # 7. 字节上限
        payload = _enforce_byte_limit(payload)
        return payload
    finally:
        try:
            conn.close()
        except Exception:
            pass


def explain_query(sql: str, params: tuple) -> dict:
    """仅执行 EXPLAIN，供 db_explain 工具使用。"""
    ok, reason = _is_safe_select(sql)
    if not ok:
        return {"ok": False, "error": reason}
    try:
        conn = get_db_connection()
    except Exception as e:
        return {"ok": False, "error": f"数据库连接失败: {e}"}
    try:
        est = _explain_estimate(conn, sql, params)
        return {"ok": True, **est}
    finally:
        try:
            conn.close()
        except Exception:
            pass
