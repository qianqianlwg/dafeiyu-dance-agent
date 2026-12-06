# nr_helper_vip_daily_statistics

> **角色**: fact | **行数**: 147 (S) | **时间字段**: statistical_time

<!-- machine-generated start -->

## 业务含义

VIP会员维度每日统计表。按VIP套餐+日期汇总其下所有团队的人数、活跃度、发布成功率等指标。每行代表某VIP套餐在某日的统计数据。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | INT(11) | 主键ID | ✓ | 1 |
| statistical_time | DATE | 统计日期 | ✗ | 2026-04-20 |
| vip_uuid | VARCHAR(32) | VIP套餐UUID | ✗ | 912f289f56e6… |
| team_num | INT(11) | 团队版总数 | ✓ | 11 |
| active_team_num | INT(11) | 活跃团队数 | ✓ | 6 |
| active_num | INT(11) | 活跃总人数 | ✓ | 13 |
| active_proportion | DECIMAL(10,2) | 活跃团队占比 | ✓ | 0.55 |
| publish_team_num | INT(11) | 发布团队数 | ✓ | 2 |
| publish_success_rate | DECIMAL(10,2) | 发布成功率 | ✓ | 1.00 |
| publish_num | INT(11) | 发布总条数 | ✓ | 1 |
| publish_frequency_num | INT(11) | 发布总次数 | ✓ | 1 |
| create_time | DATETIME | 创建时间 | ✗ | 2026-04-22 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_vip_info | vip_uuid | uuid | LEFT |

## 常见查询场景

1. **VIP套餐活跃趋势**: `SELECT statistical_time, active_team_num FROM nr_helper_vip_daily_statistics WHERE vip_uuid=? ORDER BY statistical_time;`

<!-- machine-generated end -->

## 人工备注

（无）
