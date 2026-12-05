"""知识库构建工具集 - 供 KBBuilderAgent 扫描数据库并生成 MD 知识库。

本包对外暴露的工具列表（全部只读或仅写入知识库白名单目录）：
- db_list_tables: 列出数据库所有表
- db_describe: 查看表结构（列 + 索引 + 外键）
- db_sample: 采样表数据
- db_count: 获取表行数
- md_write: 写入 MD 文件到 docs-knowledge/db/ 目录
- md_read: 读取知识库中已有的 MD 文件
"""

from .db_schema_tools import (
    db_count,
    db_describe,
    db_list_tables,
    db_sample,
)
from .md_writer import md_read, md_write

__all__ = [
    "db_list_tables",
    "db_describe",
    "db_sample",
    "db_count",
    "md_write",
    "md_read",
]
