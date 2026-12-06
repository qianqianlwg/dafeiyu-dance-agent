# nr_helper_vip_info

> **角色**: config | **行数**: 8 (S) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

小助手VIP会员套餐配置表。定义各等级会员的定价（月/半年/年）、功能权限位、资源配额限制。每行代表一个VIP套餐版本，共8行覆盖免费版/标准版/专业版/团队版等。属于典型配置表。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | INT(11) | 主键ID | ✓ | — |
| uuid | VARCHAR(32) | 会员UUID | ✗ | — |
| level | TINYINT(1) | 会员等级 | ✓ | 0(免费)/1(基础) |
| name | VARCHAR(16) | 会员名称 | ✗ | 标准版 |
| month_price | DECIMAL(10,2) | 月价 | ✓ | — |
| half_year_price | DECIMAL(10,2) | 半年价 | ✓ | — |
| year_price | DECIMAL(10,2) | 年价 | ✓ | — |
| vip_type | TINYINT(4) | 会员类型(0个人/1团队) | ✓ | 0 |
| team_people_num | INT(11) | 团队人数限制 | ✓ | 1 |
| bind_account_num | INT(11) | 最多绑定账号数 | ✓ | — |
| auth_account_num | INT(11) | 最多授权账号数 | ✓ | — |
| reply_comment_num | INT(11) | 回复评论条数 | ✓ | — |
| one_push_account_num | INT(11) | 单次发布账号数 | ✓ | — |
| one_day_push_num | INT(11) | 单日发布限制次数 | ✓ | — |
| material_space_size | BIGINT(20) | 素材空间容量(字节) | ✓ | — |
| environment_num | INT(11) | 环境数量限制 | ✓ | — |
| creation_points | BIGINT(20) | 创作点数 | ✓ | — |
| account_group_auth | TINYINT(1) | 账号分组权限 | ✓ | 1(有) |
| timer_publish_auth | TINYINT(1) | 定时发布权限 | ✓ | 1(有) |
| data_core_platform_data_auth | TINYINT(1) | 数据中心平台数据权限 | ✓ | — |
| … | … | …（共 67 字段，折叠 44 个权限位字段） | … | … |
| create_time | DATETIME | 创建时间 | ✗ | — |
| update_time | DATETIME | 更新时间 | ✗ | — |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_user | uuid | vip_uuid | LEFT | VIP套餐→用户 1:N |
| nr_helper_team_info | uuid | vip_uuid | LEFT | VIP套餐→团队 1:N |
| nr_helper_user_vip_indent | uuid | vip_uuid | LEFT | VIP套餐→订单 1:N |
| nr_helper_vip_daily_statistics | uuid | vip_uuid | LEFT | VIP套餐→日统计 1:N |

## 常见查询场景

1. **全量套餐列表**: `SELECT name, month_price, year_price, bind_account_num FROM nr_helper_vip_info WHERE delete_flag=0 ORDER BY level;`

2. **用户当前套餐权限**: `SELECT u.nick_name, v.* FROM nr_helper_user u LEFT JOIN nr_helper_vip_info v ON u.vip_uuid=v.uuid WHERE u.id=?;`

<!-- machine-generated end -->

## 人工备注

（无）
