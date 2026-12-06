# nr_helper_user

> **角色**: dim | **行数**: 142 (S) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

新榜小助手客户端用户主表。存储每个注册用户的基本信息、VIP会员状态、素材空间配额、积分余额等。通过 `parent_uuid` 区分主账号与子账号，`main_user_id` 关联主站用户体系。

## 字段

| 字段名 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|--------|------|--------|------|--------|--------|
| id | INT(11) | 主键ID | — | ✓ | 1 |
| main_user_id | BIGINT(20) | 主站用户ID | — | ✓ | 42377 |
| uuid | CHAR(32) | 用户UUID | — | ✗ | 5db909e2c0d… |
| nr_id | VARCHAR(30) | 新榜用户ID | nr编号 | ✗ | nr_nbam2t962 |
| nick_name | VARCHAR(64) | 用户昵称 | — | ✗ | 李海龙 |
| wx_name | VARCHAR(64) | 微信昵称 | — | ✗ | 李海龙 |
| status | TINYINT(4) | 是否可用 | 状态 | ✓ | 0(可用) |
| phone | VARCHAR(16) | 手机号 | — | ✗ | 18030403981 |
| email | VARCHAR(64) | 邮箱 | — | ✗ | lihailong@newrank.cn |
| sex | TINYINT(4) | 性别 | — | ✓ | 0(女) |
| head_img_url | VARCHAR(255) | 用户头像 | 头像 | ✗ | http://thirdwx.qlogo.cn/… |
| dept_id | INT(11) | 部门编号 | — | ✓ | 99 |
| parent_uuid | CHAR(32) | 团队UUID | 团队标识 | ✗ | 5db909e2c0d… |
| join_enterprise_time | DATETIME | 加入企业时间 | — | ✗ | 2023-06-16 09:31:47 |
| vip_level | TINYINT(4) | VIP等级 | 会员等级 | ✓ | 0(免费)/1(试用)/2(专业) |
| vip_name | VARCHAR(16) | 会员名称 | — | ✗ | 专业版 |
| vip_uuid | CHAR(32) | 会员UUID | — | ✗ | 46f047e529d5… |
| vip_start_time | DATETIME | 会员开始时间 | — | ✗ | 2025-07-04 00:00:00 |
| vip_end_time | DATETIME | 会员结束时间 | — | ✗ | 2099-12-31 00:00:00 |
| reply_comment_num | INT(11) | 回复评论条数 | 评论配额 | ✓ | 300 |
| resource_comment_num | INT(11) | 资源回复总数 | — | ✓ | 10000 |
| resource_bind_num | INT(11) | 额外绑定额度 | 绑定额度 | ✓ | 200 |
| is_main | TINYINT(2) | 是否主账号 | — | ✓ | 1(是) |
| is_company | TINYINT(2) | 是否公司成员 | — | ✓ | 0(否) |
| person_company | VARCHAR(255) | 用户公司 | — | ✗ | — |
| source | VARCHAR(8) | 注册来源 | — | ✗ | app/web |
| first_app_time | DATETIME | 首次使用客户端时间 | — | ✗ | 2023-12-12 17:14:54 |
| material_space_size | BIGINT(20) | 素材空间容量(字节) | 素材配额 | ✓ | 5368709120 |
| material_space_use_size | BIGINT(20) | 素材空间已用(字节) | 素材用量 | ✓ | 0 |
| total_points | INT(11) | 积分总数 | — | ✓ | 25 |
| used_points | INT(11) | 已用积分 | — | ✓ | 0 |
| remaining_points | INT(11) | 剩余积分 | — | ✓ | 25 |
| aliyun_video_resource_time | INT(11) | 阿里混剪资源总数(秒) | 混剪配额 | ✓ | 24000 |
| aliyun_video_resource_use_time | INT(11) | 阿里混剪已用(秒) | 混剪用量 | ✓ | 184 |
| create_time | DATETIME | 创建时间 | — | ✗ | 2023-06-16 09:31:47 |
| update_time | DATETIME | 更新时间 | — | ✗ | 2024-03-31 00:04:06 |

## 主键与索引

| 类型 | 字段 | 说明 |
|------|------|------|
| PRIMARY | id | 自增主键 |
| UNIQUE | uuid | 用户UUID唯一 |
| UNIQUE | nr_id | 新榜用户ID唯一 |
| UNIQUE | (parent_uuid, dept_id, uuid) | 团队+部门+用户联合唯一 |
| INDEX | is_main | 主账号索引 |
| INDEX | is_company | 公司成员索引 |
| INDEX | vip_uuid, vip_end_time, vip_level | VIP相关索引 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_user_vip_indent | id | helper_user_id | LEFT | 用户→VIP订单 1:N |
| nr_helper_team_bind_relation | id | user_id | LEFT | 用户→团队绑定 1:N |
| nr_helper_account | id | user_id | LEFT | 用户→账号 1:N |
| nr_helper_material | id | user_id | LEFT | 用户→素材 1:N |
| nr_helper_points_log | id | user_id | LEFT | 用户→积分流水 1:N |
| nr_helper_user_statistics | id | id | LEFT | 用户→扩展统计 1:1 |

## 常见查询场景

1. **按VIP等级统计用户数**:
   ```sql
   SELECT vip_level, COUNT(*) AS cnt
   FROM nr_helper_user
   WHERE status = 0
   GROUP BY vip_level;
   ```

2. **查询到期VIP用户**:
   ```sql
   SELECT nick_name, vip_end_time
   FROM nr_helper_user
   WHERE vip_end_time BETWEEN CURDATE() AND DATE_ADD(CURDATE(), INTERVAL 7 DAY);
   ```

3. **用户素材空间使用率**:
   ```sql
   SELECT nick_name,
          ROUND(material_space_use_size / material_space_size * 100, 2) AS usage_pct
   FROM nr_helper_user
   WHERE material_space_size > 0;
   ```

<!-- machine-generated end -->

## 人工备注

（无）
