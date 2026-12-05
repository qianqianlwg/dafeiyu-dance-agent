"""数据库 schema 只读探查工具 - KBBuilderAgent 专用。

所有工具都只执行只读查询（SHOW / DESCRIBE / SELECT），
为知识库构建 Agent 提供原始 schema 与采样数据。
"""

from __future__ import annotations

import json

from langchain_core.tools import tool

from src.db import get_db_connection


# ============================================================
# 内部工具：SQL 执行与格式化
# ============================================================

def _fetch_all(sql: str, params: tuple = ()) -> list[dict]:
    """执行只读查询并返回字典列表，失败时返回 [{"__error__": msg}]。"""
    try:
        conn = get_db_connection()
    except Exception as e:
        return [{"__error__": f"数据库连接失败: {e}"}]
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            return list(rows) if rows else []
    except Exception as e:
        return [{"__error__": f"SQL 执行失败: {e}"}]
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _format_as_text(rows: list[dict], empty_msg: str = "（无数据）") -> str:
    """将字典列表格式化为可读文本，供 LLM 阅读。"""
    if not rows:
        return empty_msg
    if rows and "__error__" in rows[0]:
        return f"错误: {rows[0]['__error__']}"
    # 用 JSON 串行化，保证 LLM 可靠解析（含中文、datetime 等）
    def _default(o):
        return str(o)
    return json.dumps(rows, ensure_ascii=False, indent=2, default=_default)


# ============================================================
# Tool 1: db_list_tables
# ============================================================

@tool
def db_list_tables() -> str:
    """列出当前数据库中所有表的名称及其大小。

    返回格式：JSON 数组字符串，每个元素包含表名和大小信息。
    例如：[{"table": "table_a", "size_mb": 1.23}, {"table": "table_b", "size_mb": 0.45}, ...]
    KBBuilderAgent 在第一步调用此工具获取完整表清单及大小信息。
    """
    # 使用 information_schema.tables 获取表大小信息
    sql = """
    SELECT 
        TABLE_NAME as table_name,
        ROUND((DATA_LENGTH + INDEX_LENGTH) / 1024 / 1024, 2) as size_mb
    FROM information_schema.TABLES 
    WHERE TABLE_SCHEMA = DATABASE()
    ORDER BY (DATA_LENGTH + INDEX_LENGTH) DESC
    """
    rows = _fetch_all(sql)
    if rows and "__error__" in rows[0]:
        return f"错误: {rows[0]['__error__']}"
    
    # 格式化结果
    result = []
    for row in rows:
        size_mb = row.get("size_mb")
        result.append({
            "table": row.get("table_name", ""),
            "size_mb": float(size_mb) if size_mb is not None else 0.0
        })
    return json.dumps(result, ensure_ascii=False, indent=2)


# ============================================================
# Tool 2: db_describe
# ============================================================

@tool
def db_describe(table_name: str) -> str:
    """查看指定表的结构，包括列定义、主键、索引、外键。

    Args:
        table_name: 表名，必须是 db_list_tables 返回的合法表名。

    返回：JSON 字典，包含 columns / create_sql 两个字段。
    """
    if not _is_safe_identifier(table_name):
        return f"错误: 非法表名 '{table_name}'"

    columns = _fetch_all(f"DESCRIBE `{table_name}`")
    if columns and "__error__" in columns[0]:
        return f"错误: {columns[0]['__error__']}"

    create_rows = _fetch_all(f"SHOW CREATE TABLE `{table_name}`")
    create_sql = ""
    if create_rows and "__error__" not in create_rows[0]:
        # SHOW CREATE TABLE 返回 {"Table": ..., "Create Table": ...}
        for k, v in create_rows[0].items():
            if k.lower().replace(" ", "") == "createtable":
                create_sql = str(v)
                break

    result = {
        "table": table_name,
        "columns": columns,
        "create_sql": create_sql,
    }
    return json.dumps(result, ensure_ascii=False, indent=2, default=str)


# ============================================================
# Tool 3: db_sample
# ============================================================

@tool
def db_sample(table_name: str, limit: int = 3) -> str:
    """从指定表中采样少量数据，用于 LLM 推断字段业务含义。

    Args:
        table_name: 表名
        limit: 采样行数，默认 3，最大 5（防止采到大 TEXT 字段撑爆上下文）
    """
    if not _is_safe_identifier(table_name):
        return f"错误: 非法表名 '{table_name}'"
    safe_limit = max(1, min(int(limit), 5))
    rows = _fetch_all(f"SELECT * FROM `{table_name}` LIMIT {safe_limit}")
    return _format_as_text(rows, empty_msg="（空表）")


# ============================================================
# Tool 4: db_count
# ============================================================

@tool
def db_count(table_name: str) -> str:
    """获取指定表的行数（精确 COUNT(*)）。

    Args:
        table_name: 表名

    返回：JSON 字典 {"table": ..., "row_count": N, "level": "S/M/L/XL"}
    其中 level 是行数级别：S<1k, M<10w, L<1000w, XL>=1000w。
    """
    if not _is_safe_identifier(table_name):
        return f"错误: 非法表名 '{table_name}'"
    rows = _fetch_all(f"SELECT COUNT(*) AS cnt FROM `{table_name}`")
    if not rows or "__error__" in rows[0]:
        return f"错误: {rows[0].get('__error__', '未知错误') if rows else '无结果'}"
    cnt = int(rows[0].get("cnt", 0))
    level = _row_count_level(cnt)
    return json.dumps({"table": table_name, "row_count": cnt, "level": level}, ensure_ascii=False)


# ============================================================
# 辅助函数
# ============================================================

def _is_safe_identifier(name: str) -> bool:
    """仅允许字母/数字/下划线，防止表名注入。"""
    if not name or len(name) > 64:
        return False
    return all(c.isalnum() or c == "_" for c in name)


def _row_count_level(cnt: int) -> str:
    if cnt < 1_000:
        return "S"
    if cnt < 100_000:
        return "M"
    if cnt < 10_000_000:
        return "L"
    return "XL"
