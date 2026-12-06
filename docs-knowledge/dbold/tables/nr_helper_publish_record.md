# nr_helper_publish_record

> 角色: fact | 行数: 1,583,418 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
发布主任务表，记录每次发布操作的聚合信息：发布内容（标题、封面、内容JSON）、发布方式、发布状态、涉及账号数量、起止时间等。通过 publish_id 关联到 nr_helper_publish_task（子任务表），形成"一次发布 → 多账号执行"的1:N关系。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint unsigned | 主键ID | — | ✗ | 1583424 |
| publish_id | varchar(32) | 发布主任务ID | — | ✗ | pub_xxx |
| title | varchar(255) | 发布标题 | — | ✗ | 今日新品推荐 |
| cover | varchar(255) | 发布封面图 | — | ✗ | https://... |
| publish_input_json | longtext | 发布内容JSON | — | ✗ | {...} |
| parent_uuid | char(32) | 团队UUID | — | ✗ | team_xxx |
| author_id | int | 发布用户ID | — | ✗ | 12345 |
| author_name | varchar(32) | 发布用户名 | — | ✗ | 张三 |
| content_type | varchar(16) | 内容类型 | Article/Video/MiniVideo | ✗ | Video |
| publish_type | varchar(16) | 发布方式 | Publish发布/Save草稿 | ✗ | Publish |
| publish_status | varchar(32) | 发布状态 | 进行中/全部失败/部分成功/全部成功 | ✗ | 全部发布成功 |
| app_version | varchar(32) | 客户端版本 | — | ✗ | 3.2.1 |
| publish_account_num | int | 发布账号数 | — | ✓ | 5 |
| publish_start_time | datetime | 发布开始时间 | — | ✗ | 2025-07-16 10:00 |
| publish_end_time | datetime | 发布结束时间 | — | ✗ | 2025-07-16 10:05 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-16 09:55 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 10:05 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_publish_task | publish_id = publish_id | LEFT |
| nr_helper_user | author_id = id | LEFT |
| nr_helper_team_info | parent_uuid = uuid | LEFT |

## 常见查询场景
- 每日发布量统计：`SELECT DATE(create_time), COUNT(*), SUM(publish_account_num) FROM nr_helper_publish_record GROUP BY 1`
- 发布成功率：`SELECT publish_status, COUNT(*) FROM nr_helper_publish_record WHERE DATE(create_time)=CURDATE() GROUP BY publish_status`
- 某用户发布历史：`SELECT * FROM nr_helper_publish_record WHERE author_id=? ORDER BY create_time DESC`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
