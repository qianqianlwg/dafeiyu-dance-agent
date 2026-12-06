# nr_helper_team_info

> 角色: dim | 行数: 121,508 | 时间字段: create_time, vip_start_time, vip_end_time

<!-- machine-generated start -->

## 业务含义
团队/工作空间信息表，B端核心。每个团队有独立配额（人数/账号数/创作点数/素材空间/混剪时长），支持团队版VIP订阅。通过邀请码(code)机制添加成员。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 主键ID | - | ✗ | 1 |
| uuid | char(32) | 团队UUID | - | ✗ | 59f9f1e3... |
| code | varchar(16) | 团队邀请码 | - | ✗ | ABC123 |
| team_name | varchar(64) | 团队名称 | - | ✗ | 测试团队 |
| team_icon | varchar(256) | 团队图标 | - | ✗ | https://... |
| user_id | int | 创建者用户ID | - | ✗ | 1 |
| team_status | int | 团队状态 | 1正常/-1解散 | ✗ | 1 |
| vip_level | int | 会员等级 | 0免费/1运营/2专业/3店主 | ✓ | 2 |
| vip_name | varchar(16) | 会员名称 | - | ✗ | 专业版 |
| vip_uuid | char(32) | 会员UUID | - | ✗ | 46f047e5... |
| reply_comment_num | int | 回复评论配额 | - | ✓ | 300 |
| team_user_num | int | 团队人数上限 | - | ✓ | 5 |
| team_account_num | int | 账号绑定上限 | - | ✓ | 50 |
| creation_points | int | 创作点数(会员版) | - | ✓ | 20 |
| remaining_creation_points | int | 剩余创作点数 | - | ✓ | 15 |
| aliyun_video_resource_time | int | 混剪资源总数(秒) | - | ✓ | 18000 |
| material_space_size | bigint | 素材空间(B) | - | ✓ | 536870912000 |
| material_space_use_size | bigint | 素材空间已用(B) | - | ✓ | 3296851 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_team_bind_relation | uuid = parent_uuid | LEFT |
| nr_helper_vip_info | vip_uuid = uuid | LEFT |
| nr_helper_user | user_id = id | LEFT |
| nr_helper_account | parent_uuid = uuid | LEFT |

## 常见查询场景
- 团队人数统计: `SELECT ti.team_name, COUNT(tbr.id) AS member_count FROM nr_helper_team_info ti LEFT JOIN nr_helper_team_bind_relation tbr ON ti.uuid=tbr.parent_uuid AND tbr.status=1 GROUP BY ti.uuid`
- 团队会员到期预警: `SELECT team_name, vip_end_time FROM nr_helper_team_info WHERE vip_end_time BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 7 DAY)`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
