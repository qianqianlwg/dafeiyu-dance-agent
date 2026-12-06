# nr_helper_colonel

> **角色**: dim | **行数**: 4 (S) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

团长信息表。记录带货团长基本信息，包括联系方式、团队达人数量、商品数量和审核状态。属于极小型维度表，仅4行。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | — |
| userid | INT(11) | 团长用户ID | ✓ | — |
| name | VARCHAR(128) | 团长名称 | ✗ | — |
| contact_phone | VARCHAR(11) | 联系电话 | ✗ | — |
| talent_count | INT(11) | 团队达人数量 | ✓ | — |
| current_talent_count | INT(11) | 当前人数 | ✓ | 0 |
| product_count | INT(11) | 商品数量 | ✓ | — |
| state | INT(11) | 状态 | ✓ | -1(拒绝)/0(待通过)/1(已通过) |
| create_time | DATETIME | 创建时间 | ✗ | — |

## 常见查询场景

1. **已通过团长列表**: `SELECT name, talent_count FROM nr_helper_colonel WHERE state=1;`

<!-- machine-generated end -->

## 人工备注

（无）
