# nr_helper_active_team_daily_statistics

> 角色: fact | 行数: 335,706 | 时间字段: statistical_time

<!-- machine-generated start -->

## 业务含义
活跃团队每日统计表，按天+团队维度统计每个团队的成员数、活跃人数、发布成功率等。粒度比 vip_daily_statistics 更细（到团队级别），用于团队运营健康度监控。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | int unsigned | 主键ID | — | ✗ | 335707 |
| statistical_time | date | 统计日期 | — | ✗ | 2025-07-15 |
| team_code | varchar(16) | 团队邀请码 | — | ✗ | ABCD1234 |
| vip_uuid | varchar(32) | 会员UUID | — | ✗ | vip_xxx |
| team_num | int | 团队人数 | — | ✓ | 8 |
| team_active_num | int | 团队活跃人数 | — | ✓ | 5 |
| team_nr_id | longtext | 团队人数明细 | — | ✗ | [...] |
| team_active_num_details | longtext | 活跃人数明细 | — | ✗ | [...] |
| publish_success_rate | decimal(10,2) | 发布成功率 | — | ✓ | 95.00 |
| publish_num | int | 发布总条数 | — | ✓ | 30 |
| publish_frequency_num | int | 发布总次数 | — | ✓ | 8 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-16 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_team_info | team_code = code | LEFT |
| nr_helper_vip_info | vip_uuid = uuid | LEFT |

## 常见查询场景
- 团队活跃趋势：`SELECT statistical_time, team_code, team_active_num, team_num FROM nr_helper_active_team_daily_statistics ORDER BY statistical_time DESC`
- 低活跃团队预警：`SELECT team_code, team_active_num, team_num FROM nr_helper_active_team_daily_statistics WHERE statistical_time=CURDATE() AND team_active_num < 3`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
