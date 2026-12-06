# nr_helper_vip_info

> 角色: config | 行数: 8 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
VIP会员套餐配置表，定义各等级会员的定价（月/半年/年）、功能权限开关（发布、数据中心、互动管理、混剪等60+项）及资源配额。是定价与权限体系的唯一配置源，通过 vip_uuid 被 user 和 team_info 引用。

## 字段（核心 20 字段，共 65 列）

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | int unsigned | 主键ID | — | ✗ | 8 |
| uuid | varchar(32) | 会员套餐UUID | — | ✗ | vip_xxx |
| level | tinyint | 会员等级 | — | ✗ | 2 |
| name | varchar(16) | 会员名称 | — | ✗ | 商务版 |
| month_price | decimal(10,2) | 月费价格 | — | ✓ | 299.00 |
| half_year_price | decimal(10,2) | 半年价格 | — | ✓ | 1499.00 |
| year_price | decimal(10,2) | 年费价格 | — | ✓ | 2499.00 |
| bind_account_num | int unsigned | 最多绑定账号数 | — | ✓ | 50 |
| one_push_account_num | int | 单次发布账号数 | — | ✓ | 10 |
| one_day_push_num | int | 每日发布限制次数 | — | ✓ | 50 |
| video_batch_num | int | 混剪使用次数 | — | ✓ | 50 |
| material_space_size | bigint | 素材空间容量(字节) | — | ✓ | 10737418240 |
| environment_num | int | 环境数量限制 | — | ✓ | 3 |
| team_people_num | int | 团队人数 | — | ✓ | 10 |
| vip_type | tinyint | 会员类型 | 个人版/团队版 | ✗ | 1 |
| creation_points | bigint | 创作点数(年) | — | ✓ | 500 |
| month_creation_points | bigint | 月创作点数 | — | ✓ | 50 |
| data_core_platform_data_auth | tinyint | 数据中心平台数据权限 | — | ✗ | 1 |
| timer_publish_auth | tinyint | 定时发布权限 | — | ✗ | 1 |
| shopping_cart_auth | tinyint | 挂购物车权限 | — | ✗ | 1 |
| delete_flag | tinyint | 删除标记 | — | ✗ | 0 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-01-01 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-15 |

> 完整 65 列含 40+ 项 `*_auth` 权限开关字段，详见 DDL。

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user | vip_uuid = uuid | LEFT |
| nr_helper_team_info | vip_uuid = uuid | LEFT |
| nr_helper_user_vip_indent | vip_uuid = uuid | LEFT |
| nr_helper_vip_daily_statistics | vip_uuid = uuid | LEFT |

## 常见查询场景
- 套餐定价对比：`SELECT name, month_price, half_year_price, year_price, creation_points FROM nr_helper_vip_info WHERE delete_flag=0`
- 某等级完整权限：`SELECT * FROM nr_helper_vip_info WHERE level=2`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
