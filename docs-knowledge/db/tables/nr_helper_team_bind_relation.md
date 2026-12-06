# nr_helper_team_bind_relation

> **角色**: relation | **行数**: 220 (S) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

团队与用户的绑定关系表。记录用户加入/退出团队的申请、审核状态及角色身份。每行代表一个用户与团队的绑定关系，支持申请中/已绑定/已拒绝/已退出等多种状态流转。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| uuid | VARCHAR(32) | 绑定关系UUID | ✗ | f988172b4978… |
| parent_uuid | CHAR(32) | 团队UUID | ✗ | 5db909e2c0d… |
| user_id | INT(11) | 用户ID | ✓ | 1 |
| nr_id | VARCHAR(32) | 成员nr_id | ✗ | nr_nbam2t962 |
| team_nick_name | VARCHAR(32) | 团队内昵称 | ✗ | 李海龙 |
| status | INT(11) | 绑定状态 | ✓ | 1(绑定成功) |
| team_role | INT(11) | 团队角色 | ✓ | 1(创建者)/2(管理员)/3(成员) |
| audit_time | DATETIME | 审核时间 | ✗ | 2023-06-16 |
| last_use_time | DATETIME | 上次使用时间 | ✗ | 2026-05-08 |
| create_time | DATETIME | 创建时间 | ✗ | 2023-06-16 |
| update_time | DATETIME | 更新时间 | ✗ | 2026-05-08 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_team_info | parent_uuid | uuid | LEFT | 绑定→团队 N:1 |
| nr_helper_user | user_id | id | LEFT | 绑定→用户 N:1 |

## 常见查询场景

1. **团队成员列表**: `SELECT u.nick_name, r.team_role FROM nr_helper_team_bind_relation r LEFT JOIN nr_helper_user u ON r.user_id=u.id WHERE r.parent_uuid=? AND r.status=1;`
2. **待审核申请**: `SELECT * FROM nr_helper_team_bind_relation WHERE parent_uuid=? AND status=0;`
3. **用户所属团队**: `SELECT t.team_name FROM nr_helper_team_bind_relation r LEFT JOIN nr_helper_team_info t ON r.parent_uuid=t.uuid WHERE r.user_id=? AND r.status=1;`

<!-- machine-generated end -->

## 人工备注

（无）
