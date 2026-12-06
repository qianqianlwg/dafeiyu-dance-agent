# nr_helper_publish_task

> **角色**: fact | **行数**: 12,316 (M) | **时间字段**: publish_time

<!-- machine-generated start -->

## 业务含义

发布子任务表。记录"一键发布"主任务下每个账号维度的发布执行情况，包含各平台发布参数、发布状态、失败原因、定时发布时间。一个主任务(publish_id)对应多个子任务(task_id)。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| publish_id | VARCHAR(32) | 发布主任务ID | ✗ | ff60a58a3ba4… |
| task_id | VARCHAR(32) | 子任务ID | ✗ | 7166b4e12739… |
| account_id | VARCHAR(32) | 发布账号ID | ✗ | 7633e0556a8d… |
| publish_input_json | LONGTEXT | 发布参数JSON | ✗ | {"rightFormValues":{…}} |
| action | VARCHAR(32) | 发布状态 | ✗ | 发布成功/失败/审核中 |
| title | VARCHAR(64) | 发布标题 | ✗ | 123 |
| covers | VARCHAR(255) | 封面图 | ✗ | — |
| failure_reason | VARCHAR(512) | 失败原因 | ✗ | 任务超时 |
| publish_url | VARCHAR(2048) | 发布URL | ✗ | — |
| create_id | VARCHAR(64) | 作品ID | ✗ | — |
| publish_way | VARCHAR(8) | 发布方式 | ✗ | 0(客户端)/1(RPA) |
| publish_time | DATETIME | 发布时间 | ✗ | 2023-11-13 |
| scheduled_publish_time | DATETIME | 定时发布时间 | ✗ | — |
| create_time | DATETIME | 创建时间 | ✗ | 2023-06-16 |
| update_time | DATETIME | 更新时间 | ✗ | 2023-06-28 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_publish_record | publish_id | publish_id | LEFT |
| nr_helper_account | account_id | account_id | LEFT |

## 常见查询场景

1. **发布成功率**: `SELECT action, COUNT(*) FROM nr_helper_publish_task GROUP BY action;`
2. **某主任务下所有子任务**: `SELECT * FROM nr_helper_publish_task WHERE publish_id=?;`

<!-- machine-generated end -->

## 人工备注

（无）
