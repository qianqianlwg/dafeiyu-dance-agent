# nr_helper_user_statistics

> 角色: dim | 行数: 615,047 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
用户扩展统计表（1:1 关联 nr_helper_user），存储用户的地理位置信息（最近30天/3天的IP、省份、城市）、客户端版本号、最近使用时间等扩展属性。用于用户行为地域分析和版本分布统计。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 用户ID(=user.id) | — | ✗ | 615047 |
| last_thirty_days_ip | varchar(64) | 最近30天常用IP | — | ✗ | 192.168.1.1 |
| last_thirty_days_province | varchar(32) | 最近30天省份 | — | ✗ | 浙江省 |
| last_thirty_days_city | varchar(128) | 最近30天城市 | — | ✗ | 杭州市 |
| last_thirty_days_update_time | datetime | 30天IP更新时间 | — | ✗ | 2025-07-15 |
| last_three_days_ip | varchar(64) | 最近3天常用IP | — | ✗ | 192.168.1.2 |
| last_three_days_province | varchar(32) | 最近3天省份 | — | ✗ | 浙江省 |
| last_three_days_city | varchar(128) | 最近3天城市 | — | ✗ | 杭州市 |
| last_three_days_update_time | datetime | 3天IP更新时间 | — | ✗ | 2025-07-16 |
| last_version | varchar(32) | 最新客户端版本号 | — | ✗ | 3.2.1 |
| last_version_update_time | datetime | 版本更新时间 | — | ✗ | 2025-07-15 |
| last_use_time | date | 最近使用日期 | — | ✗ | 2025-07-16 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-15 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user | id = id | LEFT (1:1) |

## 常见查询场景
- 用户省份分布：`SELECT last_thirty_days_province, COUNT(*) FROM nr_helper_user_statistics GROUP BY 1 ORDER BY 2 DESC`
- 版本分布：`SELECT last_version, COUNT(*) FROM nr_helper_user_statistics WHERE last_version IS NOT NULL GROUP BY 1`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
