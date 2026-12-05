"""MD 写入工具 - KBBuilderAgent 专用，只允许写入 docs-knowledge/db/ 目录。

安全设计：
1. 路径白名单：相对路径必须落在 KB_ROOT 下
2. 文件名校验：只允许字母/数字/下划线/连字符/斜杠
3. 扩展名限制：仅允许 .md
4. 内容长度限制：单文件最大 64KB，防止上下文爆炸

设计思路：
- 提供 md_write 工具让 LLM 写入 MD 内容
- 提供 md_read 工具让 LLM 读取已有内容（用于增量更新时判断是否已存在）
- 路径支持：index.md / business_terms.md / preset_queries.md / tables/xxx.md
"""

from __future__ import annotations

from langchain_core.tools import tool

from src.config.settings import PROJECT_ROOT

# 知识库根目录（白名单根）
KB_ROOT = PROJECT_ROOT / "docs-knowledge" / "db"

# 单文件内容上限 64KB
MAX_FILE_SIZE = 64 * 1024


def _resolve_safe_path(rel_path: str):
    """解析相对路径到 KB_ROOT，返回 (ok, abs_path_or_error_msg)。"""
    if not rel_path or not isinstance(rel_path, str):
        return False, "路径不能为空"
    # 归一化分隔符
    rel_path = rel_path.replace("\\", "/").strip().lstrip("/")
    # 禁止向上穿越
    if ".." in rel_path.split("/"):
        return False, "路径非法: 禁止使用 '..'"
    # 文件名合法字符
    allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-./")
    if not all(c in allowed for c in rel_path):
        return False, "路径含非法字符，仅允许字母/数字/下划线/连字符/点/斜杠"
    # 扩展名限制
    if not rel_path.endswith(".md"):
        return False, "仅允许写入 .md 文件"
    # 绝对路径二次校验
    abs_path = (KB_ROOT / rel_path).resolve()
    try:
        abs_path.relative_to(KB_ROOT.resolve())
    except ValueError:
        return False, "路径越过知识库根目录"
    return True, abs_path


@tool
def md_write(rel_path: str, content: str) -> str:
    """将 Markdown 内容写入知识库文件（docs-knowledge/db/ 目录下）。

    【重要：两个参数都必须提供，缺一不可！】

    使用方式（必须同时传入 rel_path 和 content）：
    - rel_path: 相对于 docs-knowledge/db/ 的文件路径（必填！不能省略！）
        示例:
          "index.md"                    → 写入 L1 总索引
          "business_terms.md"           → 写入业务术语词典
          "preset_queries.md"           → 写入预定义查询模板
          "tables/nr_helper_daily_statistics.md" → 写入 L2 表详情
    - content: 完整的 Markdown 文件内容（必填！不能省略！）

    常见错误：
      ❌ md_write({"content": "..."})        → 错误！缺少 rel_path
      ❌ md_write({"rel_path": "index.md"})  → 错误！缺少 content
      ✅ md_write({"rel_path": "index.md", "content": "# 索引\\n..."})  → 正确！

    返回：写入成功或错误信息。
    """
    ok, result = _resolve_safe_path(rel_path)
    if not ok:
        return f"错误: {result}"
    if not isinstance(content, str):
        return "错误: content 必须是字符串"
    if len(content.encode("utf-8")) > MAX_FILE_SIZE:
        return f"错误: 内容超过 {MAX_FILE_SIZE} 字节上限"

    abs_path = result
    abs_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        abs_path.write_text(content, encoding="utf-8")
    except Exception as e:
        return f"错误: 写入失败 {e}"
    return f"已写入: {rel_path} ({len(content)} 字符)"


@tool
def md_read(rel_path: str) -> str:
    """读取知识库中已有的 Markdown 文件内容（用于增量更新判断）。

    Args:
        rel_path: 相对于 docs-knowledge/db/ 的路径

    返回：文件内容或"不存在"提示。
    """
    ok, result = _resolve_safe_path(rel_path)
    if not ok:
        return f"错误: {result}"
    abs_path = result
    if not abs_path.exists():
        return "（文件不存在）"
    try:
        return abs_path.read_text(encoding="utf-8")
    except Exception as e:
        return f"错误: 读取失败 {e}"
