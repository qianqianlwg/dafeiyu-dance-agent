"""Tool 1: db_search_term - 业务术语检索。

工作流中 Agent 收到用户问题时的第一步：
从问题中提取业务关键词（如 "DAU"、"token 消耗"、"vip 用户"），
调用此工具查询词典得到对应的表名、字段名、默认参数。
"""

from __future__ import annotations

import json

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from .kb_loader import search_term, search_terms_multi


class SearchTermInput(BaseModel):
    term: str = Field(description="业务术语（单个，如 'dau' / '日活' / 'token消耗'）。多词请用逗号或空格分隔。")


@tool(args_schema=SearchTermInput)
def db_search_term(term: str) -> str:
    """在业务术语词典中检索，获取术语对应的表/字段/默认参数。

    【何时调用】
    用户问题中包含业务术语（如 "DAU"、"token 消耗"、"VIP 用户"）时，
    调用此工具获取标准表名和字段名，避免猜字段。

    【使用方式】
    尽可能一次传入多个相关术语（逗号或空格分隔），减少工具调用次数。
    例如 term="dau 收入" 或 term="dau,收入,token消耗"

    【返回内容】
    多词命中：{"multi": true, "results": [{term, table, column, ...}]}
    单个命中：{"found": true, "term": ..., "table": ..., "column": ...}
    未命中：{"found": false, "hint": "..."}
    """
    # 拆分术语：支持逗号、空格分隔
    tokens = [t.strip() for t in term.replace(",", " ").split() if t.strip()]

    if len(tokens) <= 1:
        # 单个术语走原有逻辑，保持返回格式一致
        q = tokens[0] if tokens else term.strip()
        entry = search_term(q)
        if entry is None:
            return json.dumps({
                "found": False,
                "hint": f"未在业务术语词典中找到 '{q}'。"
                        "请从系统 prompt 的 L1 索引中人工判断相关表，然后调用 db_get_table 查看字段。",
            }, ensure_ascii=False)
        return json.dumps({
            "found": True,
            "term": entry.term,
            "table": entry.table,
            "column": entry.column,
            "time_window": entry.time_window,
            "aggregation": entry.aggregation,
            "aliases": entry.aliases,
        }, ensure_ascii=False)

    # 多词搜索
    results = search_terms_multi(tokens)
    if not results:
        return json.dumps({
            "multi": True,
            "results": [],
            "hint": f"未在业务术语词典中找到任何匹配（查询词: {tokens}）。",
        }, ensure_ascii=False)

    items = []
    for r in results:
        entry = r["entry"]
        items.append({
            "term": entry.term,
            "table": entry.table,
            "column": entry.column,
            "time_window": entry.time_window,
            "aggregation": entry.aggregation,
            "aliases": entry.aliases,
            "matched_query": r["query"],
            "score": r["score"],
        })
    return json.dumps({"multi": True, "results": items}, ensure_ascii=False, default=str)
