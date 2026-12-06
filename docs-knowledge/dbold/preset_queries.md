# 预定义查询模板

> DataAnalysisAgent 可通过语义匹配调用 | 数据库: newrank_helper

<!-- machine-generated start -->

## trend_recent_days
最近 N 天趋势查询，适用于 DAU、发布量、收入等日指标趋势。
- **参数**: `table`, `value_field`, `time_field`, `days`
- **SQL**:
```sql
SELECT {time_field}, {value_field}
FROM {table}
WHERE {time_field} >= DATE_SUB(CURDATE(), INTERVAL {days} DAY)
ORDER BY {time_field}
```
- **示例**: `table=nr_helper_daily_statistics, value_field=user_active_num, time_field=statistical_time, days=7`

## top_n
Top N 榜单，适用于粉丝Top账号、热门作品、热销商品等。
- **参数**: `table`, `rank_field`, `display_fields`, `n`, `order`
- **SQL**:
```sql
SELECT {display_fields}
FROM {table}
ORDER BY {rank_field} {order}
LIMIT {n}
```
- **示例**: `table=nr_helper_account_statistics, rank_field=fans_num, display_fields=account_id,fans_num,play_count, n=100, order=DESC`

## period_over_period
环比分析，适用于月度收入、季度用户增长等周期对比。
- **参数**: `table`, `value_field`, `time_field`, `granularity`, `end_date`
- **SQL**:
```sql
SELECT DATE_FORMAT({time_field}, '%Y-%m') AS period,
       SUM({value_field}) AS current_value,
       LAG(SUM({value_field})) OVER (ORDER BY DATE_FORMAT({time_field}, '%Y-%m')) AS prev_value
FROM {table}
GROUP BY period ORDER BY period
```
- **示例**: `table=nr_helper_user_vip_indent, value_field=price, time_field=pay_time, granularity=month`

## vip_revenue_daily
VIP每日收入统计，按天汇总各套餐销售额。
- **SQL**:
```sql
SELECT DATE(pay_time) AS date,
       name,
       COUNT(*) AS order_count,
       SUM(price) AS revenue,
       SUM(refund_money) AS refund
FROM nr_helper_user_vip_indent
WHERE pay_status = 1
  AND pay_time >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
GROUP BY DATE(pay_time), name
ORDER BY date DESC
```

## account_login_health
账号登录健康检查，找出即将过期或登录异常的账号。
- **SQL**:
```sql
SELECT a.account_id, a.name, a.platform, a.login_status,
       a.login_expire_time, u.nick_name
FROM nr_helper_account a
JOIN nr_helper_user u ON a.user_id = u.id
WHERE a.delete_flag = 0
  AND (a.login_expire_time < DATE_ADD(NOW(), INTERVAL 3 DAY)
       OR a.login_status != 'Success')
ORDER BY a.login_expire_time
```

## team_active_daily
团队活跃度日报，按团队查看日活和发布数据。
- **SQL**:
```sql
SELECT statistical_time, team_code, team_num, team_active_num,
       publish_success_rate, publish_num
FROM nr_helper_active_team_daily_statistics
WHERE statistical_time >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
ORDER BY statistical_time DESC, team_active_num DESC
```

## clip_task_cost
混剪任务资源消耗统计，按时间段汇总阿里云时长消耗。
- **SQL**:
```sql
SELECT DATE(create_time) AS date,
       COUNT(*) AS task_count,
       SUM(CASE WHEN status IN (2,4) THEN 1 ELSE 0 END) AS success_count,
       SUM(consume_aliyun_all_time) AS total_aliyun_seconds,
       SUM(suc_count) AS total_output
FROM nr_helper_clip_task
WHERE create_time >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
GROUP BY DATE(create_time)
ORDER BY date DESC
```

## agent_token_cost
AI Agent Token消耗统计，按任务类型汇总。
- **SQL**:
```sql
SELECT task_type, model,
       COUNT(*) AS task_count,
       SUM(total_input_tokens) AS sum_input_tokens,
       SUM(total_output_tokens) AS sum_output_tokens,
       SUM(estimated_price) AS total_cost
FROM nr_helper_agent_task
WHERE status = 1
  AND create_time >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
GROUP BY task_type, model
ORDER BY total_cost DESC
```

## material_space_usage
素材空间使用率，按团队维度统计。
- **SQL**:
```sql
SELECT parent_uuid,
       COUNT(*) AS file_count,
       SUM(file_size) AS total_size_kb,
       SUM(CASE WHEN type='video' THEN file_size ELSE 0 END) AS video_size_kb,
       SUM(CASE WHEN type='img' THEN file_size ELSE 0 END) AS img_size_kb
FROM nr_helper_material
WHERE delete_flag = 0 AND type != 'folder'
GROUP BY parent_uuid
ORDER BY total_size_kb DESC
```

## publish_success_rate
发布成功率统计，区分主任务和子任务维度。
- **SQL**:
```sql
SELECT DATE(create_time) AS date,
       publish_status,
       COUNT(*) AS count
FROM nr_helper_publish_record
WHERE create_time >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
GROUP BY DATE(create_time), publish_status
ORDER BY date DESC
```

## user_province_distribution
用户省份分布统计。
- **SQL**:
```sql
SELECT last_thirty_days_province AS province,
       COUNT(*) AS user_count
FROM nr_helper_user_statistics
WHERE last_thirty_days_province IS NOT NULL
GROUP BY last_thirty_days_province
ORDER BY user_count DESC
```

## points_flow_daily
积分每日发放与消耗流水汇总。
- **SQL**:
```sql
SELECT DATE(create_time) AS date,
       SUM(CASE WHEN change_type=1 THEN change_points ELSE 0 END) AS points_added,
       SUM(CASE WHEN change_type=2 THEN change_points ELSE 0 END) AS points_used,
       COUNT(DISTINCT user_id) AS active_users
FROM nr_helper_points_log
WHERE create_time >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)
GROUP BY DATE(create_time)
ORDER BY date DESC
```

<!-- machine-generated end -->
