# nr_helper_template

> 角色: dim | 行数: 0 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
批量智能剪辑模板表（当前为空表），用于存储阿里云智能成片模板配置，支持公共模板和自定义模板，按 template_category 区分公共/个人/团队模板。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 主键ID | — | ✗ | — |
| template_id | varchar(64) | 模板ID | — | ✗ | — |
| user_id | int | 用户ID | — | ✗ | — |
| name | varchar(64) | 模板名称 | — | ✗ | — |
| type | varchar(32) | 模板类型 | BatchEditing | ✗ | — |
| config | text | 模板配置参数 | — | ✗ | — |
| cover_url | varchar(255) | 模板封面URL | — | ✗ | — |
| preview_media | varchar(64) | 预览视频MediaId | — | ✗ | — |
| status | varchar(32) | 模板状态 | Available | ✗ | — |
| sub_category | tinyint | 子类 | 1餐饮/2运动/3教育/4旅游 | ✗ | — |
| template_category | tinyint | 模板大类 | -1公共/2个人/3团队 | ✗ | 2 |
| use_count | int | 使用次数 | — | ✓ | — |
| create_time | datetime | 创建时间 | — | ✗ | — |
| update_time | datetime | 更新时间 | — | ✗ | — |
| ratio_type | tinyint | 视频比例 | 1竖屏/2横屏/3方形 | ✗ | — |
| parent_uuid | char(32) | 团队UUID | — | ✗ | — |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user | user_id = id | LEFT |
| nr_helper_team_info | parent_uuid = uuid | LEFT |

## 常见查询场景
- （空表，暂无）

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
