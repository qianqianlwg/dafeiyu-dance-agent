# nr_helper_publish_task

> 角色: fact | 行数: 5,186,691 | 时间字段: publish_time, scheduled_publish_time, create_time

<!-- machine-generated start -->

## 业务含义
多平台内容发布子任务表，每条记录对应一个账号的一次发布尝试。记录发布状态（进行中/审核中/成功/失败）、发布URL、失败原因、定时发布时间等。是发布执行追踪的核心表。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 主键ID | - | ✗ | 1 |
| publish_id | varchar(32) | 发布主任务ID | - | ✗ | 14599db4... |
| task_id | varchar(32) | 子任务ID | - | ✗ | cac15550... |
| account_id | varchar(32) | 发布账号ID | - | ✗ | 772c5faf... |
| publish_input_json | longtext | 发布参数JSON | - | ✗ | {} |
| action | varchar(32) | 发布状态 | 状态 | ✗ | 发布成功 |
| title | varchar(64) | 发布标题 | - | ✗ | 测试 |
| covers | varchar(255) | 封面图URL | - | ✗ | https://... |
| failure_reason | varchar(512) | 失败原因 | - | ✗ | - |
| publish_url | varchar(2048) | 发布后URL | 作品链接 | ✗ | https://... |
| create_id | varchar(64) | 作品ID | - | ✗ | 7297486... |
| publish_way | varchar(8) | 发布方式 | 0客户端/1RPA | ✗ | 0 |
| publish_time | datetime | 发布时间 | - | ✗ | 2023-11-04 10:47:09 |
| scheduled_publish_time | datetime | 定时发布时间 | 预约发布 | ✗ | - |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_publish_record | publish_id = publish_id | LEFT |
| nr_helper_account | account_id = account_id | LEFT |

## 常见查询场景
- 每日发布量: `SELECT DATE(create_time), COUNT(*) FROM nr_helper_publish_task GROUP BY DATE(create_time)`
- 发布成功率: `SELECT action, COUNT(*) FROM nr_helper_publish_task GROUP BY action`
- 定时发布统计: `SELECT COUNT(*) FROM nr_helper_publish_task WHERE scheduled_publish_time IS NOT NULL`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
