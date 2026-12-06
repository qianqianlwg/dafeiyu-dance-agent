# nr_helper_material_tag_relation

> **角色**: relation | **行数**: 40,376 (M) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

素材与标签的多对多关联表。每行表示一个素材(uuid)被打上了一个标签(tag_id)。是素材库标签体系的核心关联枢纽。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| uuid | VARCHAR(32) | 素材UUID | ✗ | 01917a7e74ff… |
| content_analysis_uuid | VARCHAR(32) | 内容分析UUID | ✗ | — |
| tag_id | VARCHAR(32) | 标签ID | ✗ | 1 |
| create_time | DATETIME | 创建时间 | ✗ | — |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_material | uuid | uuid | LEFT |
| nr_helper_material_tag | tag_id | tag_id | LEFT |

## 常见查询场景

1. **某素材的标签**: `SELECT t.tag_name FROM nr_helper_material_tag_relation r LEFT JOIN nr_helper_material_tag t USING(tag_id) WHERE r.uuid=?;`

<!-- machine-generated end -->

## 人工备注

（无）
