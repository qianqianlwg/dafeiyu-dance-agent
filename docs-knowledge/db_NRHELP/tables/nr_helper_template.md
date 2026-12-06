# nr_helper_template

> **角色**: dim | **行数**: 0 (S) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

批量智能剪辑模板表。存储用户创建的混剪模板配置（输入/编辑参数、封面、比例），支持公共模板、个人模板和团队模板。当前为空表。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 |
|--------|------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ |
| template_id | VARCHAR(64) | 模板ID | ✗ |
| user_id | INT(11) | 用户ID | ✓ |
| name | VARCHAR(64) | 模板名称 | ✗ |
| type | VARCHAR(32) | 模板类型 | ✗ |
| config | TEXT | 模板配置参数 | ✗ |
| cover_url | VARCHAR(255) | 封面URL | ✗ |
| template_category | TINYINT(1) | 模板大类(-1公共/2个人/3团队) | ✓ |
| use_count | INT(11) | 使用次数 | ✓ |
| ratio_type | TINYINT(2) | 视频比例(1-9:16/2-16:9/3-1:1) | ✓ |
| parent_uuid | CHAR(32) | 团队UUID | ✗ |
| create_time | DATETIME | 创建时间 | ✗ |

> ⚠️ 当前为空表（0行），暂无示例数据。

<!-- machine-generated end -->

## 人工备注

（无）
