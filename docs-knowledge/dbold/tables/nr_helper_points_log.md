# nr_helper_points_log

> 角色: fact | 行数: 57,684 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
积分变动日志表，记录用户/团队每一次积分变动的详细流水：变动类型（增加/减少）、变动数量、变动来源（每日活动/限定活动/商品兑换）、关联业务标识等。是积分体系的审计追踪核心表。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint unsigned | 主键ID | — | ✗ | 58006 |
| parent_uuid | char(32) | 团队UUID | — | ✗ | team_xxx |
| user_id | int | 用户ID | — | ✗ | 12345 |
| change_type | int | 变动类型 | 1增加/2减少 | ✗ | 1 |
| change_points | int | 变动积分数 | — | ✓ | 10 |
| remaining_points | int | 变动后剩余积分 | — | ✓ | 300 |
| source | int | 积分来源 | 1每日活动/2限定活动/3兑换 | ✗ | 1 |
| task_type | varchar(50) | 任务类型 | 绑定账号/前往数据中心等 | ✗ | 绑定账号 |
| memo | varchar(128) | 备注 | — | ✗ | 每日任务奖励 |
| business_uuid | varchar(64) | 关联业务标识 | 商品兑换/任务uuid等 | ✗ | task_xxx |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-16 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user | user_id = id | LEFT |
| nr_helper_team_info | parent_uuid = uuid | LEFT |

## 常见查询场景
- 用户积分流水：`SELECT change_type, change_points, remaining_points, source, task_type FROM nr_helper_points_log WHERE user_id=? ORDER BY create_time DESC`
- 每日积分发放统计：`SELECT DATE(create_time), SUM(CASE WHEN change_type=1 THEN change_points ELSE 0 END) FROM nr_helper_points_log GROUP BY 1`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
