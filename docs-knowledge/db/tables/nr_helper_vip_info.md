# nr_helper_vip_info

> 角色: config | 行数: 8 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
会员套餐定价与功能权限矩阵配置表。定义每个VIP等级的价格（月/半年/年）、账号绑定上限、发布限制、混剪配额、数据中心权限、互动管理权限等 60+ 功能开关。是会员体系的核心配置表。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | int | 主键ID | - | ✗ | 1 |
| uuid | varchar(32) | 会员UUID | - | ✗ | 46f047e5... |
| level | tinyint | 会员等级 | 0免费/1基础 | ✗ | 0 |
| name | varchar(16) | 会员名称 | - | ✗ | 专业版 |
| month_price | decimal | 月价格(元) | - | ✓ | 299.00 |
| half_year_price | decimal | 半年价格(元) | - | ✓ | 1499.00 |
| year_price | decimal | 年价格(元) | - | ✓ | 2499.00 |
| bind_account_num | int | 绑定账号上限 | - | ✓ | 50 |
| auth_account_num | int | 授权账号上限 | - | ✓ | 10 |
| reply_comment_num | int | 回复评论条数 | - | ✓ | 300 |
| auto_reply_strategy_num | int | 自动回复策略数 | - | ✓ | 5 |
| one_push_account_num | int | 单次发布账号数 | - | ✓ | 20 |
| one_day_push_num | int | 每日发布次数 | - | ✓ | 10 |
| video_batch_num | int | 混剪使用次数 | - | ✓ | 100 |
| material_space_size | bigint | 素材空间(B) | - | ✓ | 536870912000 |
| environment_num | int | 环境数量限制 | - | ✓ | 5 |
| team_people_num | int | 团队人数上限 | - | ✓ | 1 |
| creation_points | bigint | 创作点数 | - | ✓ | 200 |
| vip_type | tinyint | 会员类型 | 0个人/1团队 | ✗ | 0 |
| delete_flag | tinyint | 删除标记 | - | ✗ | 0 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user | vip_uuid = uuid | LEFT |
| nr_helper_team_info | vip_uuid = uuid | LEFT |
| nr_helper_user_vip_indent | vip_uuid = uuid | LEFT |

## 常见查询场景
- 查询所有有效套餐: `SELECT name, month_price, year_price, bind_account_num FROM nr_helper_vip_info WHERE delete_flag=0 ORDER BY level`
- 会员用户分布: `SELECT vi.name, COUNT(u.id) FROM nr_helper_vip_info vi LEFT JOIN nr_helper_user u ON vi.uuid=u.vip_uuid GROUP BY vi.name`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
