# nr_helper_user_statistics

> **角色**: dim | **行数**: 12,686 (M) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

用户扩展统计信息表。存储每个用户最近30天/3天的常用IP、省份城市、客户端版本和最近使用时间。每行与nr_helper_user.id一一对应。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 用户ID(主键) | ✓ | 1 |
| last_thirty_days_ip | VARCHAR(16) | 最近30天常用IP | ✗ | 171.212.106.124 |
| last_thirty_days_province | VARCHAR(32) | 最近30天IP省份 | ✗ | 四川 |
| last_thirty_days_city | VARCHAR(128) | 最近30天IP城市 | ✗ | 成都 |
| last_three_days_ip | VARCHAR(16) | 最近3天常用IP | ✗ | 221.237.21.112 |
| last_three_days_province | VARCHAR(32) | 最近3天IP省份 | ✗ | 四川 |
| last_three_days_city | VARCHAR(128) | 最近3天IP城市 | ✗ | 成都 |
| last_version | VARCHAR(32) | 最新客户端版本 | ✗ | 2.0.85 |
| last_use_time | DATE | 最近使用时间 | ✗ | 2026-05-11 |
| create_time | DATETIME | 创建时间 | ✗ | 2024-07-15 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_user | id | id | LEFT |

## 常见查询场景

1. **用户地域分布**: `SELECT last_thirty_days_province, COUNT(*) FROM nr_helper_user_statistics GROUP BY last_thirty_days_province;`
2. **活跃用户**: `SELECT id FROM nr_helper_user_statistics WHERE last_use_time >= DATE_SUB(CURDATE(), INTERVAL 7 DAY);`

<!-- machine-generated end -->

## 人工备注

（无）
