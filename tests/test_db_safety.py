"""P3 自测：验证 sql_builder + safety 的核心防御能力。

不做完整 pytest，直接用断言式脚本，跑完打印"全部通过"。
运行：uv run python -m tests.test_db_safety
"""

from __future__ import annotations

from src.tools.db_analysis import safety
from src.tools.db_analysis.schemas import (
    Aggregation,
    Filter,
    JoinQueryParams,
    JoinSpec,
    OrderBy,
    QuerySingleTableParams,
    TimeRange,
)
from src.tools.db_analysis.sql_builder import (
    SQLBuildError,
    build_join_sql,
    build_single_table_sql,
)


def case(name, fn):
    try:
        fn()
        print(f"[PASS] {name}")
    except AssertionError as e:
        print(f"[FAIL] {name} -> {e}")
    except Exception as e:
        print(f"[ERROR] {name} -> {type(e).__name__}: {e}")


# ======== sql_builder 测试 ========

def t_simple_select():
    p = QuerySingleTableParams(
        table="nr_helper_daily_statistics",
        columns=["statistical_time", "user_active_num"],
        limit=10,
    )
    sql, params = build_single_table_sql(p)
    assert "SELECT `statistical_time`, `user_active_num`" in sql, sql
    assert "FROM `nr_helper_daily_statistics`" in sql, sql
    assert "LIMIT 10" in sql, sql
    assert params == ()


def t_filter_and_time_range():
    p = QuerySingleTableParams(
        table="t",
        columns=["a"],
        filters=[Filter(field="a", op=">", value=10)],
        time_range=TimeRange(field="d", last_days=7),
        limit=5,
    )
    sql, params = build_single_table_sql(p)
    assert "WHERE `a` > %s AND `d` BETWEEN %s AND %s" in sql, sql
    assert len(params) == 3 and params[0] == 10, params


def t_aggregation_group():
    p = QuerySingleTableParams(
        table="t",
        aggregations=[Aggregation(func="SUM", field="v", alias="total")],
        group_by=["d"],
        order_by=[OrderBy(field="d", dir="ASC")],
    )
    sql, params = build_single_table_sql(p)
    assert "SUM(`v`) AS `total`" in sql, sql
    assert "GROUP BY `d`" in sql, sql
    assert "ORDER BY `d` ASC" in sql, sql


def t_in_op():
    p = QuerySingleTableParams(
        table="t",
        columns=["a"],
        filters=[Filter(field="a", op="IN", value=[1, 2, 3])],
    )
    sql, params = build_single_table_sql(p)
    assert "`a` IN (%s, %s, %s)" in sql, sql
    assert params == (1, 2, 3)


def t_is_null():
    p = QuerySingleTableParams(
        table="t",
        columns=["a"],
        filters=[Filter(field="a", op="IS NULL")],
    )
    sql, params = build_single_table_sql(p)
    assert "`a` IS NULL" in sql, sql
    assert params == ()


def t_injection_blocked():
    p = QuerySingleTableParams(table="t; DROP TABLE x", columns=["a"])
    try:
        build_single_table_sql(p)
        raise AssertionError("应拒绝非法表名")
    except SQLBuildError:
        pass

    p = QuerySingleTableParams(table="t", columns=["a; DROP"])
    try:
        build_single_table_sql(p)
        raise AssertionError("应拒绝非法字段")
    except SQLBuildError:
        pass


def t_limit_clamp():
    # 测 MAX_LIMIT 钳制
    p = QuerySingleTableParams(table="t", columns=["a"], limit=500)
    sql, _ = build_single_table_sql(p)
    assert "LIMIT 500" in sql, sql


def t_join_sql():
    p = JoinQueryParams(
        main_table="a",
        joins=[JoinSpec(table="b", on_left="id", on_right="aid", type="LEFT")],
        columns=["a.name", "b.value"],
        limit=5,
    )
    sql, params = build_join_sql(p)
    assert "FROM `a` LEFT JOIN `b` ON `a`.`id` = `b`.`aid`" in sql, sql
    assert "`a`.`name`, `b`.`value`" in sql, sql


# ======== safety 测试（仅离线逻辑） ========

def t_select_only():
    ok, _ = safety._is_safe_select("UPDATE t SET x = 1")
    assert not ok

    ok, _ = safety._is_safe_select("SELECT 1; DELETE FROM t")
    assert not ok

    ok, _ = safety._is_safe_select("SELECT SLEEP(10)")
    assert not ok

    ok, _ = safety._is_safe_select("SELECT * FROM t WHERE a = %s")
    assert ok


def t_timeout_hint():
    sql = safety._inject_timeout_hint("SELECT a FROM t")
    assert "MAX_EXECUTION_TIME(5000)" in sql, sql


def t_error_translate():
    class E(Exception):
        def __str__(self):
            return "Unknown column 'dau' in 'field list'"
    msg = safety._translate_error(E())
    assert "db_get_table" in msg, msg

    class E2(Exception):
        def __str__(self):
            return "max_statement_time exceeded"
    msg = safety._translate_error(E2())
    assert "超时" in msg


def t_scan_budget():
    # 已废弃：safety 改为统一 10 万 EXPLAIN 阈值，不再使用动态比例
    pass


def t_summarize():
    # 已废弃：_summarize_rows 已移除
    pass


if __name__ == "__main__":
    case("简单查询", t_simple_select)
    case("过滤+时间范围", t_filter_and_time_range)
    case("聚合+GROUP BY", t_aggregation_group)
    case("IN 操作符", t_in_op)
    case("IS NULL", t_is_null)
    case("SQL 注入拒绝", t_injection_blocked)
    case("Limit 上限", t_limit_clamp)
    case("JOIN SQL", t_join_sql)
    case("SELECT only 防御", t_select_only)
    case("超时 Hint", t_timeout_hint)
    case("错误翻译", t_error_translate)
    case("动态扫描预算", t_scan_budget)
    case("结果摘要", t_summarize)
    print("\n全部测试执行完成")
