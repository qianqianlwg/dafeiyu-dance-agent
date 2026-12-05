"""Tool 2: db_get_table - 表详情获取。

Agent 确定要查某张表后，必须先调用此工具获取字段列表和关联关系，
再用字段名写 db_query_single 或 db_join_query，防止字段幻觉。

优先从知识库获取（快路径），不存在时自动 fallback 到 DESCRIBE 原表。
"""

from __future__ import annotations

import logging

from langchain_core.tools import tool

from .kb_loader import load_table_detail

logger = logging.getLogger(__name__)


def _describe_table_from_db(table_name: str) -> str:
    """直接 DESCRIBE 原表，当知识库缺失时兜底。"""
    try:
        from src.db.connection import get_db_connection

        conn = get_db_connection()
    except Exception as e:
        return f"错误: 无法连接数据库 ({e})"

    try:
        with conn.cursor() as cursor:
            cursor.execute(f"DESCRIBE `{table_name}`")
            columns = cursor.fetchall()
    except Exception as e:
        conn.close()
        return f"错误: 表 '{table_name}' 不存在 ({e})"

    # 获取行数
    try:
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) AS cnt FROM `{table_name}` LIMIT 1")
            row = cursor.fetchone()
            row_count = row.get("cnt", 0) if row else 0
    except Exception:
        row_count = "未知"

    conn.close()

    lines = [
        f"# {table_name}",
        f"> ⚠️ 知识库中无此表，以下为原表结构（实时查询）",
        f"> 行数: {row_count}",
        "",
        "## 字段",
        "",
        "| 字段 | 类型 | 允许NULL | 键 | 默认值 |",
        "|---|---|---|---|---|",
    ]
    for c in columns:
        lines.append(
            f"| {c['Field']} | {c['Type']} | {c['Null']} | {c['Key']} | {c['Default']} |"
        )
    return "\n".join(lines)


def _get_single_table(table_name: str) -> str:
    """获取单张表详情，供内部复用。"""
    detail = load_table_detail(table_name)
    if detail is None:
        logger.info("知识库无表 '%s'，fallback 到 DESCRIBE 原表", table_name)
        return _describe_table_from_db(table_name)
    if detail.raw_md:
        return detail.raw_md
    # fallback（极少走到）
    lines = [
        f"# {detail.table}",
        f"角色: {detail.role} | 行数: {detail.row_count} | 时间字段: {detail.time_field}",
        "",
        "## 字段",
    ]
    for c in detail.columns:
        lines.append(f"- {c.name}({c.type}) = {c.business_name} [别名: {c.aliases}]")
    return "\n".join(lines)


@tool
def db_get_table(table_names: list[str]) -> str:
    """获取一张或多张表的详细信息（字段列表、业务含义、关联关系、常见查询场景）。

    【何时调用】
    在写查询（db_query_single / db_preset_query 等）之前，必须先用此工具确认目标表的
    字段名、类型和关联关系，禁止凭记忆或猜测字段名。
    需要 JOIN 多张表时，可一次性传入所有相关表名，减少工具调用次数。

    【返回内容】
    返回 Markdown 格式，每张表独立一节，包含：
    - 表角色（fact/dim/config）、行数级别、时间字段
    - 字段清单（字段名、类型、业务含义、别名、是否可聚合）
    - 关联关系（可 JOIN 的目标表和关联字段）
    - 常见查询场景

    Args:
        table_names: 表名列表（来自 L1 索引或 db_search_term 的结果）；
                     查询单张表时传含一个元素的列表，如 ["nr_helper_account"]。

    返回: 各表详情的 Markdown 文本，多张表时以分隔线区分；表不存在时返回提示。
    """
    if not table_names:
        return "错误: table_names 不能为空列表。"

    results = []
    for name in table_names:
        name = name.strip()
        if not name:
            continue
        results.append(_get_single_table(name))

    if not results:
        return "错误: 未提供有效的表名。"

    if len(results) == 1:
        return results[0]

    # 多张表时用分隔线拼接，让 LLM 清楚区分每张表的信息
    separator = "\n\n" + "=" * 60 + "\n\n"
    return separator.join(results)
