# 预定义查询模板

> DataAnalysisAgent 可通过语义匹配调用 | 构建时间: 2026-03-28

<!-- machine-generated start -->

## trend_recent_days
最近 N 天趋势查询。适用于每日统计类表（nr_helper_daily_statistics 等）。
- **参数**: `table`, `value_field`, `time_field`, `days`
- **SQL**:
```sql
SELECT {time_field}, {value_field}
FROM {table}
WHERE {time_field} >= DATE_SUB(CURDATE(), INTERVAL {days} DAY)
ORDER BY {time_field}
```
- **示例**: 最近30天DAU趋势
```sql
SELECT statistical_time, user_active_num
FROM nr_helper_daily_statistics
WHERE statistical_time >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
ORDER BY statistical_time
```

## trend_recent_months
最近 N 个月趋势查询（按月聚合）。
- **参数**: `table`, `value_field`, `time_field`, `months`, `agg_func`
- **SQL**:
```sql
SELECT DATE_FORMAT({time_field}, '%Y-%m') AS period,
       {agg_func}({value_field}) AS value
FROM {table}
WHERE {time_field} >= DATE_SUB(CURDATE(), INTERVAL {months} MONTH)
GROUP BY period ORDER BY period
```
- **示例**: 最近6个月每月支付总额
```sql
SELECT DATE_FORMAT(statistical_time, '%Y-%m') AS period, SUM(pay_intent_money) AS total_revenue
FROM nr_helper_daily_statistics
WHERE statistical_time >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
GROUP BY period ORDER BY period
```

## top_n
Top N 榜单查询。
- **参数**: `table`, `rank_field`, `display_fields`, `n`, `order`
- **SQL**:
```sql
SELECT {display_fields}
FROM {table}
ORDER BY {rank_field} {order}
LIMIT {n}
```
- **示例**: 播放量Top10作品
```sql
SELECT title, play_count, like_count, publish_time
FROM nr_helper_account_new_works
ORDER BY play_count DESC
LIMIT 10
```

## period_over_period
环比分析（同比上期变化）。
- **参数**: `table`, `value_field`, `time_field`, `granularity`, `end_date`
- **SQL**:
```sql
SELECT DATE_FORMAT({time_field}, '%Y-%m') AS period,
       SUM({value_field}) AS current_value,
       LAG(SUM({value_field})) OVER (ORDER BY DATE_FORMAT({time_field}, '%Y-%m')) AS prev_value
FROM {table}
GROUP BY period ORDER BY period
```
- **示例**: 每月支付额环比
```sql
SELECT DATE_FORMAT(statistical_time, '%Y-%m') AS period,
       SUM(pay_intent_money) AS current_revenue,
       LAG(SUM(pay_intent_money)) OVER (ORDER BY DATE_FORMAT(statistical_time, '%Y-%m')) AS prev_revenue
FROM nr_helper_daily_statistics
GROUP BY period ORDER BY period
```

## daily_summary
单日运营概览（多指标并列）。
- **参数**: `date`
- **SQL**:
```sql
SELECT statistical_time, user_active_num, down_num, web_register_num, app_register_num,
       bind_account_num, publish_num, publish_account_num, pay_intent_num, pay_intent_money
FROM nr_helper_daily_statistics
WHERE statistical_time = '{date}'
```
- **示例**: 查看2024-06-01当天运营数据
```sql
SELECT * FROM nr_helper_daily_statistics WHERE statistical_time = '2024-06-01'
```

## user_engagement
用户活跃度查询（按用户维度聚合发布/绑定行为）。
- **参数**: `days`
- **SQL**:
```sql
SELECT u.nick_name, u.vip_name,
       COUNT(DISTINCT abr.account_id) AS bind_account_count,
       COUNT(DISTINCT pr.publish_id) AS publish_count
FROM nr_helper_user u
LEFT JOIN nr_helper_account_bind_relation abr ON u.id = abr.user_id AND abr.bind_status = 0
LEFT JOIN nr_helper_publish_record pr ON u.id = pr.author_id
  AND pr.create_time >= DATE_SUB(CURDATE(), INTERVAL {days} DAY)
WHERE u.status = 0
GROUP BY u.id ORDER BY publish_count DESC
```

## account_health
账号健康度查询（在线率/掉线率/最近发布）。
- **参数**: (无)
- **SQL**:
```sql
SELECT a.name, a.platform, a.login_status,
       COUNT(off.id) AS offline_times,
       MAX(off.offline_time) AS last_offline_time,
       MAX(pt.publish_time) AS last_publish_time
FROM nr_helper_account a
LEFT JOIN nr_helper_account_offline_record off ON a.account_id = off.account_id
LEFT JOIN nr_helper_publish_task pt ON a.account_id = pt.account_id
WHERE a.delete_flag = 0
GROUP BY a.account_id ORDER BY offline_times DESC
```

## revenue_breakdown
收入分解（会员支付+微信收益+发布奖励）。
- **参数**: `start_date`, `end_date`
- **SQL**:
```sql
SELECT 'VIP收入' AS revenue_type, SUM(price - COALESCE(refund_money,0)) AS amount
FROM nr_helper_user_vip_indent
WHERE pay_status = 1 AND pay_time BETWEEN '{start_date}' AND '{end_date}'
UNION ALL
SELECT '微信流量主', SUM(income)
FROM nr_helper_weixin_account_income_log
WHERE income_time BETWEEN '{start_date}' AND '{end_date}'
UNION ALL
SELECT '发布奖励', SUM(publish_reward_money)
FROM nr_helper_external_case_account_sign_up
WHERE publish_reward_time BETWEEN '{start_date}' AND '{end_date}'
```

## clip_task_stats
混剪任务统计（成功率/产出量/耗时）。
- **参数**: `days`
- **SQL**:
```sql
SELECT status,
       COUNT(*) AS task_count,
       SUM(suc_count) AS total_success,
       AVG(all_time) AS avg_duration_sec
FROM nr_helper_clip_task
WHERE create_time >= DATE_SUB(CURDATE(), INTERVAL {days} DAY)
GROUP BY status
```

## publish_success_rate
发布成功率（按平台/按日期）。
- **参数**: `days`
- **SQL**:
```sql
SELECT DATE(pt.create_time) AS publish_date,
       COUNT(*) AS total,
       SUM(CASE WHEN pt.action = '发布成功' THEN 1 ELSE 0 END) AS success,
       ROUND(SUM(CASE WHEN pt.action = '发布成功' THEN 1 ELSE 0 END)/COUNT(*)*100, 1) AS success_rate
FROM nr_helper_publish_task pt
WHERE pt.create_time >= DATE_SUB(CURDATE(), INTERVAL {days} DAY)
GROUP BY DATE(pt.create_time) ORDER BY publish_date
```

## material_usage
素材使用排行（被使用最多的素材）。
- **参数**: `n`, `days`
- **SQL**:
```sql
SELECT m.uuid, m.type, m.dir_name, m.use_count, COUNT(mur.id) AS recent_use_count
FROM nr_helper_material m
LEFT JOIN nr_helper_material_use_record mur ON m.uuid = mur.material_uuid
  AND mur.create_time >= DATE_SUB(CURDATE(), INTERVAL {days} DAY)
WHERE m.delete_flag = 0
GROUP BY m.id
ORDER BY m.use_count DESC
LIMIT {n}
```

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
