"""安全采样 nr_helper_ 系列表的数据，输出为 Markdown 文件。"""

import os
from pathlib import Path

import pymysql
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "database": os.getenv("DB_NAME"),
    "connect_timeout": 10,
}


def get_helper_tables():
    """获取所有 nr_helper_ 开头的表，按行数排序"""
    conn = pymysql.connect(**DB_CONFIG)
    cur = conn.cursor()
    sql = """
        SELECT TABLE_NAME, TABLE_ROWS,
               ROUND(DATA_LENGTH / 1024 / 1024, 2) AS size_mb
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = %s
          AND TABLE_TYPE = 'BASE TABLE'
          AND TABLE_NAME LIKE 'nr_helper_%%'
        ORDER BY TABLE_ROWS DESC
    """
    cur.execute(sql, (DB_CONFIG["database"],))
    rows = cur.fetchall()
    conn.close()
    return rows


def sample_table(table_name, limit=3):
    """采样单张表：结构 + 少量示例数据"""
    conn = pymysql.connect(**DB_CONFIG)
    cur = conn.cursor()

    cur.execute(f"DESCRIBE `{table_name}`")
    columns = cur.fetchall()

    cur.execute(f"SELECT * FROM `{table_name}` LIMIT {limit}")
    sample_rows = cur.fetchall()

    cur.close()
    conn.close()

    return columns, sample_rows


def safe_str(val, max_len=100):
    s = str(val)
    if len(s) > max_len:
        s = s[:max_len] + "..."
    return s


def main():
    tables = get_helper_tables()
    max_tables = 30

    lines = []
    lines.append("# nr_helper_ 系列表数据分析\n")
    lines.append(f"> 数据库: {DB_CONFIG['database']}  |  共 {len(tables)} 张表\n")
    lines.append("---\n")

    # 汇总表概览
    lines.append("## 表概览\n")
    lines.append("| 表名 | 行数 | 大小(MB) |")
    lines.append("|------|------|----------|")
    for name, row_count, size_mb in tables:
        lines.append(f"| {name} | {row_count:,} | {size_mb} |")
    lines.append("")
    lines.append("---\n")

    sample_count = 0

    for name, row_count, size_mb in tables:
        if row_count == 0:
            continue
        if sample_count >= max_tables:
            break

        sample_count += 1
        columns, sample_rows = sample_table(name)

        lines.append(f"## {name}\n")
        lines.append(f"- **行数**: {row_count:,}")
        lines.append(f"- **大小**: {size_mb} MB\n")

        # 列结构
        lines.append("### 列结构\n")
        lines.append("| 列名 | 类型 | 可空 | 键 |")
        lines.append("|------|------|------|-----|")
        for col in columns:
            nullable = "是" if col[2] == "YES" else "否"
            key = col[3] or ""
            lines.append(f"| {col[0]} | {col[1]} | {nullable} | {key} |")
        lines.append("")

        # 示例数据
        if sample_rows:
            col_names = [c[0] for c in columns]
            lines.append("### 示例数据\n")

            # 表头
            lines.append("| " + " | ".join(col_names) + " |")
            lines.append("| " + " | ".join(["---"] * len(col_names)) + " |")

            for row in sample_rows:
                vals = [safe_str(v) for v in row]
                # 转义 Markdown 中的管道符
                vals = [v.replace("|", "\\|") for v in vals]
                lines.append("| " + " | ".join(vals) + " |")
            lines.append("")

        lines.append("---\n")

    # 空表
    empty_tables = [t[0] for t in tables if t[1] == 0]
    if empty_tables:
        lines.append("## 空表（未采样）\n")
        for t in empty_tables:
            lines.append(f"- {t}")
        lines.append("")

    lines.append(f"\n> 采样完成: 共 {sample_count} 张表有数据\n")

    # 写入文件
    output = Path(__file__).resolve().parent / "02_全部表数据报告.md"
    output.write_text("\n".join(lines), encoding="utf-8")
    print(f"报告已写入: {output}")


if __name__ == "__main__":
    main()
