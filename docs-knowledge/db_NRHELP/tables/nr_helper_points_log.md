# nr_helper_points_log

> **角色**: fact | **行数**: 154 (S) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

积分变动日志表。记录用户/团队每一次积分增减明细，包括变动类型、变动数量、来源场景、关联业务及变动后余额。每行代表一次积分流水。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| parent_uuid | CHAR(32) | 团队UUID | ✗ | 07848af7e458… |
| user_id | INT(11) | 用户ID | ✓ | 27 |
| change_type | INT(11) | 变动类型 | ✓ | 1(增加)/2(减少) |
| change_points | INT(11) | 变动积分数 | ✓ | 3 |
| remaining_points | INT(11) | 变动后剩余积分 | ✓ | 23 |
| source | INT(11) | 变动来源 | ✓ | 1(每日活动)/2(限定活动)/3(商品兑换) |
| task_type | VARCHAR(50) | 任务类型 | ✗ | 绑定账号、签到 |
| memo | VARCHAR(128) | 备注 | ✗ | 绑定小红书账号: Madao |
| business_uuid | VARCHAR(64) | 关联业务UUID | ✗ | 522681f66a2f… |
| create_time | DATETIME | 创建时间 | ✗ | 2025-10-13 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_user | user_id | id | LEFT |
| nr_helper_team_info | parent_uuid | uuid | LEFT |

## 常见查询场景

1. **用户积分流水**: `SELECT * FROM nr_helper_points_log WHERE user_id=? ORDER BY create_time DESC LIMIT 20;`
2. **积分消耗统计**: `SELECT source, SUM(change_points) FROM nr_helper_points_log WHERE change_type=2 GROUP BY source;`

<!-- machine-generated end -->

## 人工备注

（无）
