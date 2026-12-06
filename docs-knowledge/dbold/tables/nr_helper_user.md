# nr_helper_user

> 角色: dim | 行数: 615,050 | 时间字段: create_time, vip_end_time

<!-- machine-generated start -->

## 业务含义
新榜小豆芽客户端用户主表，存储用户基本信息、新榜统一身份(nr_id)、会员等级与有效期、创作配额（评论回复数、账号绑定数、素材空间、阿里云混剪时长、积分）等核心用户画像数据。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | int(11) unsigned | 主键ID | 用户ID | ✓ | 1 |
| main_user_id | bigint(20) | 主站库用户ID | 主站用户标识 | ✓ | 1622688 |
| uuid | char(32) | 用户UUID | 用户唯一标识 | ✗ | 59f9f1e3fbbd471cbe1fd0d6f500040e |
| nr_id | varchar(30) | 新榜用户体系ID | nr_id, 新榜统一标识 | ✗ | nr_4321uu7i7 |
| nick_name | varchar(64) | 用户昵称 | 昵称 | ✗ | 杨靖宇 |
| wx_name | varchar(64) | 微信昵称 | 微信名 | ✗ | 杨靖宇 |
| status | tinyint(4) | 用户状态 | 可用状态 | ✗ | 0(可用) |
| phone | varchar(16) | 手机号 | 联系电话 | ✗ | 15680489038 |
| email | varchar(64) | 邮箱 | 联系邮箱 | ✗ | yangjingyu@newrank.cn |
| sex | tinyint(4) | 性别 | | ✗ | 0(女)/1(男) |
| head_img_url | varchar(255) | 头像URL | 头像地址 | ✗ | http://... |
| dept_id | int(11) | 部门编号 | 部门ID | ✓ | 99 |
| parent_uuid | char(32) | 父级UUID | 团队/父账号标识 | ✗ | 59f9f1e3... |
| join_enterprise_time | datetime | 加入企业时间 | 入企时间 | ✗ | 2023-11-04 09:56:43 |
| vip_level | tinyint(4) | 会员等级 | VIP等级 | ✓ | 0免费/1试用/2商务版/3豪华版 |
| vip_name | varchar(16) | 会员名称 | VIP名称 | ✗ | 专业版 |
| vip_uuid | char(32) | 会员UUID | VIP标识 | ✗ | 46f047e5... |
| vip_start_time | datetime | 会员开始时间 | VIP起始 | ✗ | 2024-09-26 |
| vip_end_time | datetime | 会员结束时间 | VIP到期 | ✗ | 2099-12-31 |
| reply_comment_num | int(11) unsigned | 会员回复评论条数配额 | 评论回复配额 | ✓ | 300 |
| resource_comment_num | int(11) | 资源回复总数配额 | 评论资源配额 | ✓ | 50 |
| resource_bind_num | int(11) | 账号绑定数配额 | 绑定额度 | ✓ | 100 |
| is_main | tinyint(2) | 是否主账号 | | ✗ | 0/1 |
| is_company | tinyint(2) | 是否公司成员 | | ✗ | 0/1 |
| material_space_size | bigint(20) | 素材空间容量 | 素材配额(byte) | ✓ | 536870912000 |
| material_space_use_size | bigint(20) | 素材空间已使用 | 已用空间(byte) | ✓ | 126920173 |
| total_points | int(11) | 积分总数 | | ✓ | 0 |
| used_points | int(11) | 已消耗积分 | | ✓ | 0 |
| remaining_points | int(11) | 剩余积分 | | ✓ | 0 |
| create_time | datetime | 创建时间 | 注册时间 | ✗ | 2023-11-04 09:56:43 |
| update_time | datetime | 更新时间 | 修改时间 | ✗ | 2025-07-09 09:37:54 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_account_bind_relation | user_id = user_id | LEFT |
| nr_helper_user_vip_indent | helper_user_id = id | LEFT |
| nr_helper_team_bind_relation | user_id = user_id | LEFT |
| nr_helper_user_statistics | id = id | LEFT (1:1) |
| nr_helper_daily_statistics | user_id IN (active_users) | LEFT (反查) |

## 常见查询场景
- 查询活跃会员用户及其到期时间：`WHERE vip_level > 0 AND vip_end_time > NOW()`
- 按会员等级统计用户数：`SELECT vip_level, COUNT(*) FROM nr_helper_user GROUP BY vip_level`
- 素材空间使用率：`SELECT material_space_use_size / material_space_size * 100 AS usage_pct`
- 查询指定nr_id的用户：`WHERE nr_id = 'nr_xxx'`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
