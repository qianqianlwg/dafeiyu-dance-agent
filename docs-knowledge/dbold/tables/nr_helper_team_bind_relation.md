# nr_helper_team_bind_relation

> 角色: relation | 行数: 124,338 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
团队用户绑定关系表，记录用户与团队的加入/退出/审批生命周期。包含绑定状态（申请中/绑定成功/拒绝/退出/解散）、团队角色（创建者/管理员/成员），是实现多用户协作空间的核心关系表。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 主键ID | — | ✗ | 124408 |
| uuid | varchar(32) | 关系UUID | — | ✗ | rel_xxx |
| parent_uuid | char(32) | 团队UUID | — | ✗ | team_xxx |
| user_id | int | 用户ID | — | ✗ | 12345 |
| nr_id | varchar(32) | 成员NR ID | — | ✗ | NR20230715ABC |
| team_nick_name | varchar(32) | 团队内昵称 | — | ✗ | 张三 |
| status | int | 绑定状态 | -4解散/-3退出/-2解除/-1拒绝/0申请中/1成功 | ✗ | 1 |
| team_role | int | 团队角色 | 1创建者/2管理员/3成员 | ✗ | 2 |
| audit_time | datetime | 审核时间 | — | ✗ | 2025-07-15 |
| last_use_time | datetime | 上次使用时间 | — | ✗ | 2025-07-16 |
| create_time | datetime | 创建时间 | 申请时间 | ✗ | 2025-07-15 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_team_info | parent_uuid = uuid | LEFT |
| nr_helper_user | user_id = id | LEFT |

## 常见查询场景
- 团队当前成员数：`SELECT parent_uuid, COUNT(*) FROM nr_helper_team_bind_relation WHERE status=1 GROUP BY parent_uuid`
- 某用户所属团队：`SELECT parent_uuid, team_role FROM nr_helper_team_bind_relation WHERE user_id=? AND status=1`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
