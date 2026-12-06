# nr_helper_user

> 角色: dim | 行数: 616,110 | 时间字段: create_time, vip_start_time, vip_end_time

<!-- machine-generated start -->

## 业务含义
用户主表，记录每个注册用户的身份信息、会员等级、资源配额（账号绑定数、评论回复数、素材空间、云混剪时长、积分）。通过 parent_uuid 区分主账号和子账号。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | int | 主键ID | - | ✗ | 1 |
| main_user_id | bigint | 主站用户ID | 新榜主站ID | ✗ | 1622688 |
| uuid | char(32) | 用户UUID | 用户唯一标识 | ✗ | 59f9f1e3... |
| nr_id | varchar(30) | 新榜用户ID | nr_id | ✗ | nr_4321uu7i7 |
| nick_name | varchar(64) | 用户昵称 | 昵称 | ✗ | 杨靖宇 |
| wx_name | varchar(64) | 微信昵称 | - | ✗ | 杨靖宇 |
| status | tinyint | 用户状态 | 0可用/1不可用 | ✗ | 0 |
| phone | varchar(16) | 手机号 | - | ✗ | 15680489038 |
| sex | tinyint | 性别 | 0女/1男 | ✗ | 0 |
| head_img_url | varchar(255) | 头像URL | - | ✗ | http://... |
| parent_uuid | char(32) | 父级UUID | 团队UUID | ✗ | 59f9f1e3... |
| vip_level | tinyint | 会员等级 | 0免费/1试用/2商务/3豪华 | ✓ | 2 |
| vip_name | varchar(16) | 会员名称 | - | ✗ | 专业版 |
| vip_uuid | char(32) | 会员UUID | - | ✗ | 46f047e5... |
| vip_start_time | datetime | 会员开始时间 | - | ✗ | 2024-09-26 |
| vip_end_time | datetime | 会员结束时间 | - | ✗ | 2099-12-31 |
| reply_comment_num | int | 回复评论条数配额 | - | ✓ | 300 |
| resource_comment_num | int | 评论资源总数 | - | ✓ | 50 |
| resource_bind_num | int | 账号绑定额度 | - | ✓ | 100 |
| is_main | tinyint | 是否主账号 | 0否/1是 | ✗ | 0 |
| is_company | tinyint | 是否公司成员 | 0否/1是 | ✗ | 0 |
| material_space_size | bigint | 素材空间容量(B) | - | ✓ | 536870912000 |
| material_space_use_size | bigint | 素材空间已用(B) | - | ✓ | 126920173 |
| aliyun_video_resource_time | int | 云混剪资源总数(秒) | - | ✓ | 18000 |
| aliyun_video_resource_use_time | int | 云混剪已用(秒) | - | ✓ | 160 |
| total_points | int | 积分总数 | - | ✓ | 0 |
| remaining_points | int | 剩余积分 | - | ✓ | 0 |
| source | varchar(8) | 注册来源 | app/web | ✗ | web |
| first_app_time | datetime | 首次使用客户端时间 | - | ✗ | 2023-11-28 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user_vip_indent | uuid = vip_uuid | LEFT |
| nr_helper_account_bind_relation | id = user_id | LEFT |
| nr_helper_team_bind_relation | id = user_id | LEFT |
| nr_helper_user_statistics | id = id | LEFT |

## 常见查询场景
- 会员到期预警: `SELECT nick_name, vip_end_time FROM nr_helper_user WHERE vip_end_time BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 7 DAY)`
- 用户素材空间使用率: `SELECT nick_name, ROUND(material_space_use_size/material_space_size*100,1) AS usage_pct FROM nr_helper_user WHERE material_space_size > 0`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
