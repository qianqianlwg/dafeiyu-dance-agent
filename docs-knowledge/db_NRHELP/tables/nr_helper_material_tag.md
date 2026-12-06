# nr_helper_material_tag

> **角色**: dim | **行数**: 5,146 (M) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

素材标签字典表。存储用户自定义和系统预置的素材标签。每行代表一个标签，通过tag_id与素材关联。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| tag_id | VARCHAR(32) | 标签ID | ✗ | — |
| tag_name | VARCHAR(64) | 标签名称 | ✗ | Python学习 |
| tag_type | TINYINT(4) | 标签类型 | ✓ | 0(自定义)/1(系统) |
| parent_uuid | VARCHAR(32) | 团队UUID | ✗ | — |
| user_id | BIGINT(20) | 创建用户ID | ✓ | — |
| create_time | DATETIME | 创建时间 | ✗ | — |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_material_tag_relation | tag_id | tag_id | LEFT |

## 常见查询场景

1. **团队标签列表**: `SELECT tag_name FROM nr_helper_material_tag WHERE parent_uuid=?;`
2. **热门标签**: `SELECT t.tag_name, COUNT(r.id) AS cnt FROM nr_helper_material_tag t LEFT JOIN nr_helper_material_tag_relation r USING(tag_id) GROUP BY t.tag_id ORDER BY cnt DESC LIMIT 20;`

<!-- machine-generated end -->

## 人工备注

（无）
