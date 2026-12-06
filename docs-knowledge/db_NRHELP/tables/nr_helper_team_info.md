# nr_helper_team_info

> **角色**: dim | **行数**: 156 (S) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

团队（工作空间）主表。每个注册用户默认创建个人团队，支持多人协作。存储团队基本信息、VIP等级、成员/账号配额、素材空间、创作点数等。通过邀请码(code)实现成员加入。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| uuid | CHAR(32) | 团队UUID | ✗ | 5db909e2c0d… |
| code | VARCHAR(16) | 邀请码 | ✗ | 5DB909 |
| team_name | VARCHAR(16) | 团队名 | ✗ | 超级无敌风火轮 |
| team_icon | VARCHAR(256) | 团队图标 | ✗ | http://thirdwx.qlogo.cn/… |
| user_id | INT(11) | 创建者用户ID | ✓ | 1 |
| team_status | INT(11) | 空间状态 | ✓ | 1(正常)/-1(解散) |
| vip_level | INT(11) | 团队VIP等级 | ✓ | 2(专业版) |
| vip_uuid | CHAR(32) | 会员UUID | ✗ | 46f047e529d5… |
| vip_start_time | DATETIME | 会员开始时间 | ✗ | 2025-02-10 |
| vip_end_time | DATETIME | 会员结束时间 | ✗ | 2099-12-31 |
| team_user_num | INT(11) | 团队人数限制 | ✓ | 5 |
| team_account_num | INT(11) | 团队账号绑定限制 | ✓ | 100 |
| creation_points | INT(11) | 创作点数 | ✓ | 200000 |
| remaining_creation_points | INT(11) | 剩余创作点数 | ✓ | 199792 |
| material_space_size | BIGINT(20) | 素材空间容量(字节) | ✓ | 536870912000 |
| material_space_use_size | BIGINT(20) | 素材已用(字节) | ✓ | 549409654 |
| create_time | DATETIME | 创建时间 | ✗ | 2023-06-16 |
| update_time | DATETIME | 更新时间 | ✗ | 2026-05-08 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_team_bind_relation | uuid | parent_uuid | LEFT | 团队→成员绑定 1:N |
| nr_helper_user | uuid | parent_uuid | LEFT | 团队→用户 1:N |
| nr_helper_vip_info | vip_uuid | uuid | LEFT | 团队→VIP套餐 N:1 |
| nr_helper_material | uuid | parent_uuid | LEFT | 团队→素材 1:N |
| nr_helper_account | uuid | parent_uuid | LEFT | 团队→账号 1:N |
| nr_helper_active_team_daily_statistics | code | team_code | LEFT | 团队→活跃日统计 1:N |

## 常见查询场景

1. **有效团队列表**: `SELECT team_name, vip_name, team_user_num FROM nr_helper_team_info WHERE team_status=1;`
2. **团队素材使用率**: `SELECT team_name, ROUND(material_space_use_size/material_space_size*100,2) AS pct FROM nr_helper_team_info WHERE material_space_size>0;`

<!-- machine-generated end -->

## 人工备注

（无）
