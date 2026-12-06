# nr_helper_team_info

> 角色: dim | 行数: 121,090 | 时间字段: create_time, vip_end_time

<!-- machine-generated start -->

## 业务含义
团队/工作空间主表。管理多人协作空间的创建、解散、会员等级、配额限制（人数/账号数/素材空间/创作点数/混剪时长）。团队通过 code 码对外邀请成员加入。

## 核心字段

| 字段 | 类型 | 业务名 | 值域 |
|---|---|---|---|
| uuid | char(32) | 团队UUID | 全局唯一 |
| code | varchar(16) | 团队邀请码 | 对外提供邀请 |
| team_name | varchar(64) | 团队名称 | |
| team_icon | varchar(256) | 团队图标 | |
| user_id | int(11) | 创建者用户ID | |
| team_status | int(11) | 空间状态 | 1:正常 -1:已解散 |
| vip_level | int(11) | 团队会员等级 | 0:免费 1:运营个人版 2:专业个人版 3:店主版 |
| vip_name | varchar(16) | 会员名称 | |
| vip_start_time | datetime | 会员开始时间 | |
| vip_end_time | datetime | 会员结束时间 | |
| team_user_num | int(11) | 团队人数限制 | |
| team_account_num | int(11) | 账号绑定限制 | 默认5 |
| creation_points | int(11) | 创作点数(会员) | |
| creation_points_resource | int(11) | 创作点数(资源包) | |
| remaining_creation_points | int(11) | 剩余创作点数 | |
| material_space_size | bigint(20) | 素材空间容量(byte) | |
| aliyun_video_resource_time | int(11) | 混剪资源总时长(秒) | |
| reply_comment_num | int(11) | 回复评论配额 | |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_team_bind_relation | uuid = parent_uuid | LEFT (1:N) |
| nr_helper_user | user_id = id | LEFT |

<!-- machine-generated end -->
