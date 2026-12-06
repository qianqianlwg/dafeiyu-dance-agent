# 工具系统 — 分类清单（Layer B）

> **所属分类：** tools **上级入口：** `../knowledge-catalog.md`
> 本文件列出该分类下所有条目的摘要，找到目标后再读对应 TK-*.md 完整内容。

---

## 条目清单

| ID | 标题 | 文件 | 成熟度 | 标签 | 一句话摘要 |
|----|------|------|--------|------|-----------|
| TK-021 | 工具注册表 | `TK-021-工具注册表.md` | ✅ 稳定 | `#Registry` `#全局单例` | ToolRegistry 设计、全局单例模式、手动注册机制 |
| TK-022 | 内置工具清单 | `TK-022-内置工具清单.md` | ✅ 稳定 | `#工具` `#清单` `#签名` | time / math 两个核心工具的函数签名与实现 |
| TK-023 | 知识库构建工具集 | `TK-023-知识库构建工具集.md` | 🟡 新增 | `#kb` `#schema` `#MD` | 6 个工具：kb_list_tables / kb_describe / kb_sample / kb_count / kb_md_write / kb_md_read |
| TK-024 | 数据分析工具集 | `TK-024-数据分析工具集.md` | 🟡 新增 | `#数据分析` `#安全` `#结构化查询` | 6 个工具：db_search_term / db_get_table / db_query_single / db_join_query / db_preset_query / db_explain |

---

## 快速定位指引

- **排查工具未生效** → TK-021（检查注册是否成功）
- **查找某个工具的细节** → TK-022（工具清单）
- **构建数据库知识库相关工具** → TK-023
- **执行安全数据库查询相关工具** → TK-024

---

## 工具注册机制速查

```python
# 全局工具注册表（单例）
from src.tools.registry import get_tool_registry, ToolRegistry

registry = get_tool_registry()
registry.register("time", get_current_time)
registry.register("math", calculate)
```

## 工具文件清单

| 文件 | 注册名 | 函数名 | 功能 |
|------|--------|--------|------|
| `src/tools/time_tool.py` | `time` | `get_current_time` | 获取当前日期时间 |
| `src/tools/math_tool.py` | `math` | `calculate` | 数学表达式计算 |
| `src/tools/kb_builder/` | `kb_list_tables` / `kb_describe` / `kb_sample` / `kb_count` / `kb_md_write` / `kb_md_read` | — | 知识库构建工具集（详见 TK-023）|
| `src/tools/db_analysis/` | `db_search_term` / `db_get_table` / `db_query_single` / `db_join_query` / `db_preset_query` / `db_explain` | — | 数据分析工具集（详见 TK-024）|

> 新增工具：创建 `src/tools/xxx_tool.py`，在 `src/tools/__init__.py` 中导入并注册。参考 TK-022 中的安全规范。
