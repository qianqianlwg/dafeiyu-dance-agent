# nr_helper_vip_daily_statistics

> 角色: fact | 行数: 343 | 时间字段: statistical_time

<!-- machine-generated start -->

## 业务含义
VIP会员每日统计表，按天+VIP套餐维度汇总团队使用数据：团队总数、活跃团队数、活跃人数、发布成功率等。用于VIP套餐效果评估和客户成功分析。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | int unsigned | 主键ID | — | ✗ | 344 |
| statistical_time | date | 统计日期 | — | ✗ | 2025-07-15 |
| vip_uuid | varchar(32) | 会员UUID | — | ✗ | vip_xxx |
| team_num | int | 团队版总数 | — | ✓ | 120 |
| active_team_num | int | 活跃团队数 | — | ✓ | 85 |
| active_num | int | 活跃总人数 | — | ✓ | 256 |
| active_proportion | decimal(10,2) | 活跃团队占比 | — | ✓ | 70.83 |
| team_num_details | longtext | 各团队人数明细 | — | ✗ | [...] |
| team_active_num_details | longtext | 各团队活跃人数明细 | — | ✗ | [...] |
| publish_team_num | int | 发布团队数 | — | ✓ | 60 |
| publish_success_rate | decimal(10,2) | 发布成功率 | — | ✓ | 92.50 |
| publish_team_success_rate | longtext | 各团队发布成功率 | — | ✗ | [...] |
| publish_num | int | 发布总条数 | — | ✓ | 450 |
| publish_frequency_num | int | 发布总次数 | — | ✓ | 120 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-16 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_vip_info | vip_uuid = uuid | LEFT |

## 常见查询场景
- VIP套餐活跃趋势：`SELECT statistical_time, vip_uuid, active_team_num, active_proportion FROM nr_helper_vip_daily_statistics ORDER BY statistical_time DESC`
- 发布成功率对比：`SELECT vip_uuid, AVG(publish_success_rate) FROM nr_helper_vip_daily_statistics GROUP BY vip_uuid`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
