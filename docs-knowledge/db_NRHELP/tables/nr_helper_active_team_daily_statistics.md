# nr_helper_active_team_daily_statistics

> **角色**: fact | **行数**: 151 (S) | **时间字段**: statistical_time

<!-- machine-generated start -->

## 业务含义

活跃团队每日统计表。按团队粒度记录每日团队人数、活跃成员、发布成功率。每行代表某团队在某日的活跃统计。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | INT(11) | 主键ID | ✓ | 1 |
| statistical_time | DATE | 统计日期 | ✗ | 2026-04-22 |
| team_code | VARCHAR(16) | 团队邀请码 | ✗ | 2CBCBF |
| vip_uuid | VARCHAR(32) | VIP套餐UUID | ✗ | 912f289f56e6… |
| team_num | INT(11) | 团队人数 | ✓ | 13 |
| team_active_num | INT(11) | 团队活跃人数 | ✓ | 2 |
| team_nr_id | LONGTEXT | 团队成员明细 | ✗ | nr_ql544dp52,… |
| team_active_num_details | LONGTEXT | 活跃成员明细 | ✗ | nr_0p617q3qz,… |
| publish_success_rate | DECIMAL(10,2) | 发布成功率 | ✓ | 1.00 |
| publish_num | INT(11) | 发布总条数 | ✓ | 0 |
| publish_frequency_num | INT(11) | 发布总次数 | ✓ | 0 |
| create_time | DATETIME | 创建时间 | ✗ | 2026-04-23 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_team_info | team_code | code | LEFT |
| nr_helper_vip_info | vip_uuid | uuid | LEFT |

## 常见查询场景

1. **团队活跃排行**: `SELECT team_code, team_active_num FROM nr_helper_active_team_daily_statistics WHERE statistical_time=CURDATE() ORDER BY team_active_num DESC;`

<!-- machine-generated end -->

## 人工备注

（无）
