"""数据分析工具集 - DataAnalysisAgent 专用。

本包对外暴露的工具：
- db_search_term         业务术语检索
- db_get_table           表详情获取
- db_table_overview      表总览（行数/时间范围/枚举分布/数值统计）
- db_query_single        单表/多表结构化查询
- db_join_query          多表 JOIN 查询
- db_preset_query        预定义聚合模板查询
- db_explain             查询预检

所有查询工具都经 SafeSQLExecutor 做安全兑底：
只读、参数化、LIMIT 强制、超时、动态扫描阈值、结果裁剪、错误翻译。
"""

from .tool_explain import db_explain
from .tool_get_table import db_get_table
from .tool_join_query import db_join_query
from .tool_preset import db_preset_query
from .tool_query_single import db_query_single
from .tool_search_term import db_search_term
from .tool_table_overview import db_table_overview

__all__ = [
    "db_search_term",
    "db_get_table",
    "db_table_overview",
    "db_query_single",
    "db_join_query",
    "db_preset_query",
    "db_explain",
]
