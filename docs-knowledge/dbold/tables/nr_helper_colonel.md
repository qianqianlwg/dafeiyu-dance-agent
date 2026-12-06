# nr_helper_colonel

> 角色: dim | 行数: 13 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
团长信息表，存储电商带货团长的基础信息，包括团长名称、联系电话、团队达人数量（目标/当前）、商品数量、审核状态等。用于团长资格管理和达人资源对接。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 主键ID | — | ✗ | 19 |
| userid | int | 团长用户ID | — | ✗ | 12345 |
| name | varchar(128) | 团长名称 | — | ✗ | 张三团长 |
| contact_phone | varchar(11) | 联系电话 | — | ✗ | 13800138000 |
| talent_count | int | 达人数量(目标) | — | ✓ | 50 |
| current_talent_count | int | 当前达人数量 | — | ✓ | 35 |
| product_count | int | 商品数量 | — | ✓ | 200 |
| state | int | 审核状态 | -1拒绝/0待通过/1已通过 | ✗ | 1 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-15 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user | userid = id | LEFT |

## 常见查询场景
- 已通过团长列表：`SELECT * FROM nr_helper_colonel WHERE state=1`
- 团长达人完成率：`SELECT name, current_talent_count, talent_count, current_talent_count/talent_count AS rate FROM nr_helper_colonel`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
