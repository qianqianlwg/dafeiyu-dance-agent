# nr_helper_publish_record

> **角色**: fact | **行数**: 9,763 (M) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

发布主任务表。记录每次"一键发布"操作的主任务信息，包含发布类型、内容类型、发布状态、涉及账号数等。一个主任务(publish_id)可对应多个子任务(nr_helper_publish_task)。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| publish_id | VARCHAR(32) | 发布主任务ID | ✗ | ff60a58a3ba4… |
| title | VARCHAR(128) | 发布标题 | ✗ | 测试文章发布 |
| cover | VARCHAR(255) | 封面图 | ✗ | https://mmbiz.qpic.cn/… |
| publish_input_json | LONGTEXT | 发布内容JSON | ✗ | — |
| parent_uuid | CHAR(32) | 团队UUID | ✗ | 5db909e2c0d… |
| author_id | INT(11) | 发布用户ID | ✓ | 1 |
| author_name | VARCHAR(32) | 发布用户名 | ✗ | 李海龙 |
| content_type | VARCHAR(16) | 发布类型 | ✗ | Article/Video/MiniVideo |
| publish_type | VARCHAR(16) | 发布方式 | ✗ | Publish(发布)/Save(草稿) |
| publish_status | VARCHAR(32) | 发布状态 | ✗ | 发布进行中/全部成功/部分成功/全部失败 |
| app_version | VARCHAR(32) | 客户端版本 | ✗ | 1.0 |
| publish_account_num | INT(11) | 发布账号数 | ✓ | 2 |
| publish_start_time | DATETIME | 发布开始时间 | ✗ | — |
| publish_end_time | DATETIME | 发布结束时间 | ✗ | 2023-11-13 |
| create_time | DATETIME | 创建时间 | ✗ | 2023-06-16 |
| update_time | DATETIME | 更新时间 | ✗ | 2023-06-20 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_publish_task | publish_id | publish_id | LEFT | 主任务→子任务 1:N |
| nr_helper_user | author_id | id | LEFT | 发布→用户 N:1 |
| nr_helper_team_info | parent_uuid | uuid | LEFT | 发布→团队 N:1 |

## 常见查询场景

1. **发布成功率**: `SELECT publish_status, COUNT(*) FROM nr_helper_publish_record GROUP BY publish_status;`
2. **用户发布历史**: `SELECT * FROM nr_helper_publish_record WHERE author_id=? ORDER BY create_time DESC LIMIT 20;`

<!-- machine-generated end -->

## 人工备注

（无）
