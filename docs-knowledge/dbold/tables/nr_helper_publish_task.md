# nr_helper_publish_task

> 角色: fact | 行数: 5,176,759 | 时间字段: publish_time

<!-- machine-generated start -->

## 业务含义
发布子任务表，记录每次发布操作中每个账号的发布明细。与 nr_helper_publish_record（主任务）通过 publish_id 关联，记录发布状态、失败原因、发布URL、定时发布时间等。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint unsigned | 主键ID | — | ✗ | 5176757 |
| publish_id | varchar(32) | 发布主任务ID | — | ✗ | pub_xxx |
| task_id | varchar(32) | 子任务ID | — | ✗ | task_xxx |
| account_id | varchar(32) | 发布账号ID | — | ✗ | acc_xxx |
| publish_input_json | longtext | 发布参数JSON | — | ✗ | {...} |
| action | varchar(32) | 发布状态 | — | ✗ | 发布成功 |
| title | varchar(64) | 发布标题 | — | ✗ | 今日新品推荐 |
| covers | varchar(255) | 发布封面图 | — | ✗ | https://... |
| failure_reason | varchar(512) | 发布失败原因 | — | ✗ | 网络超时 |
| publish_url | varchar(2048) | 发布URL | — | ✗ | https://douyin... |
| create_id | varchar(64) | 作品ID | — | ✗ | work_xxx |
| publish_way | varchar(8) | 发布方式 | 0客户端/1RPA | ✗ | 0 |
| publish_time | datetime | 发布时间 | — | ✗ | 2025-07-16 10:00 |
| scheduled_publish_time | datetime | 定时发布时间 | — | ✗ | 2025-07-16 18:00 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-16 09:00 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 10:05 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_publish_record | publish_id = publish_id | LEFT |
| nr_helper_account | account_id = account_id | LEFT |

## 常见查询场景
- 发布成功率：`SELECT action, COUNT(*) FROM nr_helper_publish_task WHERE DATE(create_time)=CURDATE() GROUP BY action`
- 某主任务下所有子任务状态：`SELECT * FROM nr_helper_publish_task WHERE publish_id=?`
- 失败任务详情：`SELECT account_id, failure_reason FROM nr_helper_publish_task WHERE action='发布失败'`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
