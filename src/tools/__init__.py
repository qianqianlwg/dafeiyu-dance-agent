"""工具层 - 自动注册所有内置工具到全局 Registry。"""

from .registry import get_tool_registry
from .time_tool import get_current_time
from .math_tool import calculate

# 知识库构建工具集（KBBuilderAgent 专用）
from .kb_builder import (
    db_list_tables,
    db_describe,
    db_sample,
    db_count,
    md_write,
    md_read,
)

# 数据分析工具集（DataAnalysisAgent 专用）
from .db_analysis import (
    db_search_term,
    db_get_table,
    db_table_overview,
    db_query_single,
    db_join_query,
    db_preset_query,
    db_explain,
)

# 注册所有工具到全局 Registry
_registry = get_tool_registry()
_registry.register("time", get_current_time)
_registry.register("math", calculate)

# 注册知识库构建工具（kb_ 前缀，避免与数据分析工具混淆）
_registry.register("kb_list_tables", db_list_tables)
_registry.register("kb_describe", db_describe)
_registry.register("kb_sample", db_sample)
_registry.register("kb_count", db_count)
_registry.register("kb_md_write", md_write)
_registry.register("kb_md_read", md_read)

# 注册数据分析工具（db_ 前缀）
_registry.register("db_search_term", db_search_term)
_registry.register("db_get_table", db_get_table)
_registry.register("db_table_overview", db_table_overview)
_registry.register("db_query_single", db_query_single)
_registry.register("db_join_query", db_join_query)
_registry.register("db_preset_query", db_preset_query)
_registry.register("db_explain", db_explain)
