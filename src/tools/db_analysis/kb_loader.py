"""知识库 MD 加载器 - 把 KBBuilderAgent 产出的 Markdown 知识库读取为结构化对象。

解析原则：只解析 <!-- machine-generated start --> ... <!-- machine-generated end --> 区块，
人工备注区块被忽略，既保证 LLM 输出可被程序读取，又保留人工编辑空间。

对外接口：
- load_l1_index()          -> L1Index
- load_table_detail(name)  -> TableDetail | None
- load_business_terms()    -> dict[str, TermEntry]
- search_term(query)       -> TermEntry | None
- get_l1_raw_md()          -> str   （注入 prompt 用的原始 MD）
- init_safety_cache()      -> None  （把所有表行数写入 safety 的缓存）
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from src.config.settings import PROJECT_ROOT

from . import safety

KB_ROOT = PROJECT_ROOT / "docs-knowledge" / "db"
INDEX_PATH = KB_ROOT / "index.md"
TABLES_DIR = KB_ROOT / "tables"
TERMS_PATH = KB_ROOT / "business_terms.md"
PRESET_PATH = KB_ROOT / "preset_queries.md"

MACHINE_START = "<!-- machine-generated start -->"
MACHINE_END = "<!-- machine-generated end -->"


# ============================================================
# 数据结构
# ============================================================

@dataclass
class L1Entry:
    table: str
    role: str = ""
    desc: str = ""
    key_fields: str = ""
    time_field: str = ""
    row_level: str = ""


@dataclass
class L1Index:
    db_name: str = ""
    total: int = 0
    entries: list[L1Entry] = field(default_factory=list)
    raw_md: str = ""


@dataclass
class ColumnInfo:
    name: str
    type: str = ""
    business_name: str = ""
    aliases: str = ""
    aggregatable: bool = False
    sample_value: str = ""


@dataclass
class Relation:
    target_table: str
    on_clause: str = ""
    join_type: str = "LEFT"


@dataclass
class TableDetail:
    table: str
    role: str = ""
    row_count: int = 0
    time_field: str = ""
    business_domain: str = ""
    columns: list[ColumnInfo] = field(default_factory=list)
    relations: list[Relation] = field(default_factory=list)
    common_queries: list[str] = field(default_factory=list)
    raw_md: str = ""


@dataclass
class TermEntry:
    term: str
    table: str = ""
    column: str = ""
    time_window: str = ""
    aggregation: str = ""
    aliases: str = ""


# ============================================================
# 解析工具
# ============================================================

def _extract_machine_block(md: str) -> str:
    """提取 machine-generated 区块内容。"""
    if MACHINE_START not in md or MACHINE_END not in md:
        return md  # 向后兼容：未包裹则整文解析
    start = md.index(MACHINE_START) + len(MACHINE_START)
    end = md.index(MACHINE_END)
    return md[start:end]


def _parse_markdown_table(lines: list[str]) -> list[list[str]]:
    """解析 Markdown 表格（含表头），返回每行的单元格列表（不含分隔行）。"""
    rows: list[list[str]] = []
    for line in lines:
        line = line.strip()
        if not line.startswith("|"):
            continue
        # 跳过分隔行 |---|---|
        if set(line.replace("|", "").replace("-", "").replace(":", "").strip()) == set():
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        rows.append(cells)
    return rows


def _header_meta(md: str, key: str) -> str:
    """从 '> 数据库: xxx | 总表数: 143 | ...' 行中抽取某 key 的值。"""
    m = re.search(r"^>\s*(.+)$", md, re.MULTILINE)
    if not m:
        return ""
    parts = [p.strip() for p in m.group(1).split("|")]
    for p in parts:
        if ":" in p:
            k, v = p.split(":", 1)
            if k.strip() == key:
                return v.strip()
    return ""


def _section(md: str, header: str) -> str:
    """提取某个 ## 二级标题下、到下一个 ## 之前的内容。"""
    pattern = re.compile(
        rf"^##\s+{re.escape(header)}\s*$(.*?)(?=^##\s+|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    m = pattern.search(md)
    return m.group(1).strip() if m else ""


# ============================================================
# L1 索引加载
# ============================================================

def load_l1_index() -> L1Index:
    if not INDEX_PATH.exists():
        return L1Index()
    md = INDEX_PATH.read_text(encoding="utf-8")
    idx = L1Index(raw_md=md)
    idx.db_name = _header_meta(md, "数据库")
    total_str = _header_meta(md, "总表数")
    try:
        idx.total = int(total_str)
    except (ValueError, TypeError):
        idx.total = 0

    block = _extract_machine_block(md)
    section = _section(block, "表目录") or block
    lines = section.splitlines()
    rows = _parse_markdown_table(lines)
    if not rows:
        return idx
    # 跳过表头
    for cells in rows[1:]:
        if len(cells) < 6:
            continue
        idx.entries.append(L1Entry(
            table=cells[0],
            role=cells[1],
            desc=cells[2],
            key_fields=cells[3],
            time_field=cells[4],
            row_level=cells[5],
        ))
    if idx.total == 0:
        idx.total = len(idx.entries)
    return idx


def get_l1_raw_md() -> str:
    """返回 L1 MD 原文（用于注入 Agent prompt）。"""
    if not INDEX_PATH.exists():
        return "（知识库尚未构建，请先运行 kb_builder Agent）"
    return INDEX_PATH.read_text(encoding="utf-8")


# ============================================================
# L2 表详情加载
# ============================================================

_ROW_LEVEL_TO_COUNT = {"S": 500, "M": 10_000, "L": 1_000_000, "XL": 10_000_000}


def load_table_detail(table_name: str) -> TableDetail | None:
    """读取 tables/{name}.md。找不到返回 None。"""
    path = TABLES_DIR / f"{table_name}.md"
    if not path.exists():
        return None
    md = path.read_text(encoding="utf-8")
    detail = TableDetail(table=table_name, raw_md=md)

    # 从首行元信息提取
    detail.role = _header_meta(md, "角色")
    try:
        detail.row_count = int(_header_meta(md, "行数") or "0")
    except (ValueError, TypeError):
        detail.row_count = 0
    detail.time_field = _header_meta(md, "时间字段")

    block = _extract_machine_block(md)
    detail.business_domain = _section(block, "业务含义").strip()

    # 字段表
    fields_section = _section(block, "字段")
    for cells in _parse_markdown_table(fields_section.splitlines())[1:]:
        if len(cells) < 6:
            continue
        detail.columns.append(ColumnInfo(
            name=cells[0],
            type=cells[1],
            business_name=cells[2],
            aliases=cells[3],
            aggregatable=("✓" in cells[4] or "是" in cells[4] or "true" in cells[4].lower()),
            sample_value=cells[5],
        ))

    # 关联关系
    rel_section = _section(block, "关联关系")
    for cells in _parse_markdown_table(rel_section.splitlines())[1:]:
        if len(cells) < 3:
            continue
        if cells[0] in ("", "-", "无"):
            continue
        detail.relations.append(Relation(
            target_table=cells[0],
            on_clause=cells[1],
            join_type=cells[2] or "LEFT",
        ))

    # 常见查询场景
    queries_section = _section(block, "常见查询场景")
    for line in queries_section.splitlines():
        s = line.strip()
        if s.startswith("-"):
            detail.common_queries.append(s[1:].strip())

    return detail


# ============================================================
# 业务术语词典
# ============================================================

def load_business_terms() -> dict[str, TermEntry]:
    """从 business_terms.md 加载术语词典。

    支持两种格式：
    1. 分类 + 表格：## 分类名 + | 规范术语 | 对应字段 | ... 表格（KBBuilder 产出的格式）
    2. 术语段落：## 术语名 + - **表**: xxx 行（设计文档中的格式）
    """
    if not TERMS_PATH.exists():
        return {}
    md = TERMS_PATH.read_text(encoding="utf-8")
    block = _extract_machine_block(md)
    terms: dict[str, TermEntry] = {}

    # 先尝试表格格式（## 分类 + 表格行）
    sections = re.split(r"^##\s+", block, flags=re.MULTILINE)
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        lines = sec.splitlines()
        if not lines:
            continue
        # 检查是否为表格段（含有 | 分隔的行）
        table_rows = [l for l in lines[1:] if l.strip().startswith("|")]
        if len(table_rows) >= 2:
            # 格式 1：分类 + 表格
            rows = _parse_markdown_table(lines[1:])
            if not rows:
                continue
            # 第一行是表头，查找"规范术语"和"对应字段"列索引
            header = rows[0]
            term_idx = None
            field_idx = None
            for i, h in enumerate(header):
                h_lower = h.strip().lower()
                if "规范术语" in h_lower or "术语" in h_lower:
                    term_idx = i
                elif "对应字段" in h_lower or "字段" in h_lower:
                    field_idx = i
            if term_idx is None:
                term_idx = 0
            if field_idx is None and len(header) > 1:
                field_idx = 1

            for cells in rows[1:]:
                if len(cells) <= max(term_idx, field_idx):
                    continue
                term_name = cells[term_idx].strip()
                if not term_name or term_name in ("-", ""):
                    continue
                field_str = cells[field_idx].strip() if len(cells) > field_idx else ""
                # 说明列（最后列）
                desc = cells[-1].strip() if len(cells) > 2 else ""
                # 别名：规范术语 + 所有字段名（用逗号分隔）
                alias_parts = [term_name]
                if field_str:
                    alias_parts.extend(f.strip() for f in field_str.split(",") if f.strip())
                entry = TermEntry(
                    term=term_name,
                    column=field_str,
                    aliases=", ".join(alias_parts),
                )
                terms[term_name.lower()] = entry
                # 同时把说明里的关键词注册为别名
                if desc:
                    # 说明中可能包含额外的同义信息
                    pass
            continue

        # 格式 2：术语段落
        term = lines[0].strip()
        if not term:
            continue
        entry = TermEntry(term=term)
        for line in lines[1:]:
            line = line.strip()
            m = re.match(r"^-\s*\*\*([^*]+)\*\*\s*[:：]\s*(.+)$", line)
            if not m:
                continue
            key, value = m.group(1).strip(), m.group(2).strip()
            if key == "表":
                entry.table = value
            elif key == "字段":
                entry.column = value
            elif key == "默认时间窗":
                entry.time_window = value
            elif key == "默认聚合":
                entry.aggregation = value
            elif key == "别名":
                entry.aliases = value
        terms[term.lower()] = entry
    return terms


def _fuzzy_match(query: str, key: str) -> float:
    """简易模糊匹配打分。返回 0~1，越高越匹配。

    策略（从重到轻）：
    1. 精确匹配 → 1.0
    2. query 完全包含 key 或 key 完全包含 query → 0.8
    3. query 拆分后的某个 token 包含 key 或反之 → 0.6
    4. 编辑距离相似度（仅对短词）→ 0.3~0.5
    """
    q, k = query.strip().lower(), key.strip().lower()
    if q == k:
        return 1.0
    if q in k or k in q:
        return 0.8
    # token 拆分匹配
    tokens = _tokenize(q)
    for t in tokens:
        if t in k or k in t:
            return 0.6
    # 编辑距离（仅短词）
    if len(q) <= 10 and len(k) <= 10:
        dist = _levenshtein(q, k)
        max_len = max(len(q), len(k))
        if max_len > 0:
            score = 1 - dist / max_len
            if score > 0.3:
                return round(score * 0.5, 2)
    return 0.0


def _tokenize(text: str) -> list[str]:
    """简易中文分词：按常见中文单字边界和英文单词拆分。"""
    import re
    # 提取英文单词
    words = re.findall(r'[a-zA-Z0-9]+', text)
    # 中文按单字拆分
    chinese_chars = list(re.sub(r'[a-zA-Z0-9\s]+', '', text))
    return words + chinese_chars


def _levenshtein(s1: str, s2: str) -> int:
    """编辑距离。"""
    if len(s1) < len(s2):
        return _levenshtein(s2, s1)
    if len(s2) == 0:
        return len(s1)
    prev_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1, 1):
        curr_row = [i] * (len(s2) + 1)
        for j, c2 in enumerate(s2, 1):
            curr_row[j] = min(
                prev_row[j] + 1,
                curr_row[j - 1] + 1,
                prev_row[j - 1] + (0 if c1 == c2 else 1),
            )
        prev_row = curr_row
    return prev_row[-1]


def search_term(query: str) -> TermEntry | None:
    """在业务术语词典中查询（支持精确匹配、别名、子串匹配）。"""
    if not query:
        return None
    terms = load_business_terms()
    q = query.strip().lower()
    # 1. 精确匹配主词
    if q in terms:
        return terms[q]
    # 2. 别名精确匹配
    for t in terms.values():
        aliases = [a.strip().lower() for a in (t.aliases or "").split(",")]
        if q in aliases:
            return t
    # 3. 子串匹配主词（保留原有逻辑，作为高优先级回退）
    for k, t in terms.items():
        if q in k or k in q:
            return t
    return None


def search_terms_multi(queries: list[str]) -> list[dict]:
    """批量搜索多个术语，返回按匹配度排序的结果列表。

    每个返回 dict：{"term": 主词, "entry": TermEntry, "query": 命中词, "score": 0~1}
    同一主词只保留最高分的一次命中。
    """
    terms = load_business_terms()
    results: dict[str, dict] = {}  # keyed by term_name to deduplicate

    for query in queries:
        q = query.strip()
        if not q:
            continue
        q_lower = q.lower()

        # 精确匹配（包括别名）
        if q_lower in terms:
            entry = terms[q_lower]
            _add_result(results, entry.term, entry, q, 1.0)
            continue

        # 别名精确匹配
        found_alias = False
        for t in terms.values():
            aliases = [a.strip().lower() for a in (t.aliases or "").split(",")]
            if q_lower in aliases:
                _add_result(results, t.term, t, q, 0.9)
                found_alias = True
                break
        if found_alias:
            continue

        # 子串匹配
        for k, t in terms.items():
            if q_lower in k or k in q_lower:
                _add_result(results, t.term, t, q, 0.8)
                continue

        # 模糊匹配
        for k, t in terms.items():
            score = _fuzzy_match(q, k)
            if score >= 0.5:
                _add_result(results, t.term, t, q, score)

        # 别名模糊匹配
        for t in terms.values():
            aliases = [a.strip() for a in (t.aliases or "").split(",")]
            for alias in aliases:
                if alias and _fuzzy_match(q, alias) >= 0.5:
                    _add_result(results, t.term, t, q, 0.45)
                    break

    # 按 score 降序
    return sorted(results.values(), key=lambda x: -x["score"])


def _add_result(results: dict, term_key: str, entry: TermEntry, query: str, score: float) -> None:
    """去重：同一主词只保留最高分。"""
    if term_key in results:
        if score <= results[term_key]["score"]:
            return
    results[term_key] = {"term": term_key, "entry": entry, "query": query, "score": score}


# ============================================================
# 初始化：保留兼容空函数（不再需要表行数缓存，EXPLAIN 已改为统一阈值）
# ============================================================

def init_safety_cache() -> int:
    """兼容空函数，不再写入缓存。返回 0。"""
    return 0
