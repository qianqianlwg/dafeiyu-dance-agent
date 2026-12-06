# nr_helper_material_tag_relation

> 角色: relation | 行数: 104,098 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
素材标签多对多关联表，桥接素材(uuid)和标签(tag_id)，同时支持内容分析素材(content_analysis_uuid)的标签关联。是素材分类体系和内容分析标签体系的纽带。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint unsigned | 主键ID | — | ✗ | 104138 |
| uuid | varchar(32) | 素材UUID | — | ✗ | mat_xxx |
| content_analysis_uuid | varchar(32) | 内容分析UUID | — | ✗ | ca_xxx |
| tag_id | varchar(32) | 标签ID | — | ✗ | tag_xxx |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-15 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_material | uuid = uuid | LEFT |
| nr_helper_material_tag | tag_id = tag_id | LEFT |

## 常见查询场景
- 某素材的所有标签：`SELECT t.tag_name FROM nr_helper_material_tag_relation r JOIN nr_helper_material_tag t ON r.tag_id=t.tag_id WHERE r.uuid=?`
- 某标签下的素材数：`SELECT tag_id, COUNT(DISTINCT uuid) FROM nr_helper_material_tag_relation GROUP BY tag_id`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
