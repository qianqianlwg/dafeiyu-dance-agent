# 预定义查询模板

> DataAnalysisAgent 可通过语义匹配调用。参数使用 `{param}` 格式。

<!-- machine-generated start -->

## trend_recent_days

查询指标在最近 N 天的趋势。

| 参数 | 类型 | 说明 | 示例 |
|------|------|------|------|
| table | string | 事实表名 | nr_helper_daily_statistics |
| value_field | string | 数值字段 | user_active_num |
| time_field | string | 时间字段 | statistical_time |
| days | integer | 天数 | 7 |

```sql
SELECT {time_field}, SUM({value_field}) AS total
FROM {table}
WHERE {time_field} >= DATE_SUB(CURDATE(), INTERVAL {days} DAY)
GROUP BY {time_field}
ORDER BY {time_field};
```

## top_n

按某字段排序取 Top N。

| 参数 | 类型 | 说明 | 示例 |
|------|------|------|------|
| table | string | 表名 | nr_helper_product |
| rank_field | string | 排序字段 | sales_amount30d |
| display_fields | string | 展示字段(逗号分隔) | product_name, sales_count30d |
| n | integer | 条数 | 10 |
| order | enum | DESC/ASC | DESC |

```sql
SELECT {display_fields}
FROM {table}
ORDER BY {rank_field} {order}
LIMIT {n};
```

## period_over_period

按周期汇总并计算环比。

| 参数 | 类型 | 说明 | 示例 |
|------|------|------|------|
| table | string | 事实表名 | nr_helper_daily_statistics |
| value_field | string | 数值字段 | user_active_num |
| time_field | string | 时间字段 | statistical_time |
| granularity | enum | %Y-%m-%d / %Y-%m / %Y-%u | %Y-%m |
| end_date | date | 截止日期 | CURDATE() |

```sql
WITH agg AS (
  SELECT DATE_FORMAT({time_field}, '{granularity}') AS period,
         SUM({value_field}) AS current_value
  FROM {table}
  WHERE {time_field} <= {end_date}
  GROUP BY period
)
SELECT period, current_value,
       LAG(current_value) OVER (ORDER BY period) AS prev_value,
       ROUND((current_value - LAG(current_value) OVER (ORDER BY period))
             / LAG(current_value) OVER (ORDER BY period) * 100, 2) AS change_pct
FROM agg ORDER BY period;
```

## group_by_dimension

按维度分组聚合。

| 参数 | 类型 | 说明 | 示例 |
|------|------|------|------|
| table | string | 表名 | nr_helper_user_vip_indent |
| dim_field | string | 维度字段 | vip_pay_type |
| agg_field | string | 聚合字段 | price |
| agg_func | enum | SUM/COUNT/AVG/MAX/MIN | SUM |

```sql
SELECT {dim_field}, {agg_func}({agg_field}) AS value
FROM {table}
GROUP BY {dim_field}
ORDER BY value DESC;
```

## config_lookup

全量拉取配置表数据。

| 参数 | 类型 | 说明 | 示例 |
|------|------|------|------|
| table | string | 配置表名 | nr_helper_vip_info |

```sql
SELECT * FROM {table};
```

## relation_expand

通过关联表展开多表数据。

| 参数 | 类型 | 说明 | 示例 |
|------|------|------|------|
| main_table | string | 主表 | nr_helper_user |
| join_table | string | 关联表 | nr_helper_team_bind_relation |
| join_condition | string | ON 条件 | USING(user_id) |
| columns | string | 选取字段 | * |

```sql
SELECT {columns}
FROM {main_table}
LEFT JOIN {join_table} {join_condition};
```

## vip_revenue_by_type

VIP收入按购买类型统计（模块特化模板）。

| 参数 | 类型 | 说明 | 示例 |
|------|------|------|------|
| start_date | date | 开始日期 | 2024-01-01 |
| end_date | date | 结束日期 | CURDATE() |

```sql
SELECT vip_pay_type,
       CASE vip_pay_type WHEN 0 THEN '月' WHEN 1 THEN '半年' WHEN 2 THEN '年' END AS type_name,
       COUNT(*) AS order_cnt, SUM(price) AS revenue
FROM nr_helper_user_vip_indent
WHERE pay_status = 1 AND pay_time BETWEEN {start_date} AND {end_date}
GROUP BY vip_pay_type;
```

## account_platform_distribution

账号按平台分布统计。

```sql
SELECT platform, COUNT(*) AS cnt
FROM nr_helper_account
WHERE delete_flag = 0
GROUP BY platform
ORDER BY cnt DESC;
```

## team_active_leaderboard

团队活跃排行榜（最近一天）。

```sql
SELECT t.team_name, a.team_active_num, a.publish_num
FROM nr_helper_active_team_daily_statistics a
LEFT JOIN nr_helper_team_info t ON a.team_code = t.code
WHERE a.statistical_time = (SELECT MAX(statistical_time) FROM nr_helper_active_team_daily_statistics)
ORDER BY a.team_active_num DESC;
```

<!-- machine-generated end -->
