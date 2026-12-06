# nr_helper_material_tag

> 角色: dim | 行数: 18,635 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
素材标签字典表，存储用户/团队自定义的素材标签名称和类型。标签分为系统标签（tag_type=1）和用户自定义标签（tag_type=0），通过 material_tag_relation 与素材建立多对多关联。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint unsigned | 主键ID | — | ✗ | 18636 |
| tag_id | varchar(32) | 标签ID | — | ✗ | tag_xxx |
| tag_name | varchar(64) | 标签名称 | — | ✗ | 美妆教程 |
| tag_type | tinyint | 标签类型 | 0自定义/1系统标签 | ✗ | 0 |
| parent_uuid | varchar(32) | 团队UUID | — | ✗ | team_xxx |
| user_id | bigint | 创建用户ID | — | ✗ | 12345 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-15 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_material_tag_relation | tag_id = tag_id | LEFT |
| nr_helper_user | user_id = id | LEFT |
| nr_helper_team_info | parent_uuid = uuid | LEFT |

## 常见查询场景
- 团队标签列表：`SELECT tag_name, tag_type FROM nr_helper_material_tag WHERE parent_uuid=? ORDER BY tag_type`
- 标签使用频次：`SELECT t.tag_name, COUNT(*) FROM nr_helper_material_tag t JOIN nr_helper_material_tag_relation r ON t.tag_id=r.tag_id GROUP BY t.tag_id`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
