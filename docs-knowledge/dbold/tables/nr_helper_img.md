# nr_helper_img

> 角色: dim | 行数: 131,647 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
图库表，存储用户/团队上传的图片资源，按图库分组管理，支持物理删除。与 material 表互补，聚焦纯图片素材的独立存储与管理。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint unsigned | 主键ID | — | ✗ | 131646 |
| uuid | varchar(32) | 图片UUID | — | ✗ | img_xxx |
| user_id | int | 上传用户ID | — | ✗ | 12345 |
| parent_uuid | char(32) | 团队ID | — | ✗ | team_xxx |
| img_url | varchar(256) | 图片地址 | — | ✗ | https://oss... |
| group_uuid | varchar(32) | 图库分组ID | — | ✗ | grp_xxx |
| delete_flag | tinyint | 物理删除标记 | — | ✗ | 0 |
| delete_time | datetime | 删除时间 | — | ✗ | NULL |
| delete_user_id | int | 删除用户ID | — | ✗ | NULL |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-15 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user | user_id = id | LEFT |
| nr_helper_team_info | parent_uuid = uuid | LEFT |

## 常见查询场景
- 团队图库用量：`SELECT parent_uuid, COUNT(*) FROM nr_helper_img WHERE delete_flag=0 GROUP BY parent_uuid`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
