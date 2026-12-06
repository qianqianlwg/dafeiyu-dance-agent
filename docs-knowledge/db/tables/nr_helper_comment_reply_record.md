# nr_helper_comment_reply_record

> 角色: fact | 行数: 65,907 (M级) | 时间字段: reply_time

<!-- machine-generated start -->

## 业务含义
评论回复记录表。记录用户对抖音视频评论的回复行为，支持三种回复模式：主动回复(1)、策略自动回复(2)、平台版回复(3)。追踪回复的发送状态（待发送/成功/失败）和失败原因，支持定时发送（来自策略配置的延迟/定时规则）。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint(20) unsigned | 主键ID | — | — | — |
| uuid | varchar(32) | 记录UUID | 唯一标识 | ✗ | — |
| open_id | varchar(40) | 用户OpenID | 抖音授权标识 | ✗ | — |
| item_id_md5 | varchar(32) | 作品ID(MD5) | 视频标识 | ✗ | — |
| reply_comment_id | varchar(128) | 被回复评论ID | 原评论 | ✗ | — |
| user_id | int(11) | 用户ID | — | ✗ | — |
| comment_id | varchar(128) | 回复评论ID | 回复标识 | ✗ | — |
| content | varchar(1024) | 回复内容 | — | ✗ | — |
| comment_time | datetime | 评论时间 | 官方时间 | ✗ | — |
| comment_type | tinyint(4) | 回复方式 | 1:主动 2:策略 3:平台版 | ✗ | — |
| status | tinyint(4) | 发送状态 | 0:待发送 1:成功 2:失败 | ✗ | — |
| fake_id | varchar(32) | 策略ID | 智能策略关联 | ✗ | — |
| reply_time | datetime | 发送时间 | 指定发送时间 | ✗ | — |
| fail_reason | varchar(255) | 失败原因 | — | ✗ | — |
| create_time | datetime | 创建时间 | — | ✗ | — |
| update_time | datetime | 更新时间 | — | ✗ | — |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_auth_douyin_account_video_comment | reply_comment_id = comment_id | LEFT |
| nr_helper_comment_smart_reply_strategy | fake_id = fake_id | LEFT |
| nr_helper_user | user_id = id | LEFT |

## 常见查询场景
- 按 `user_id` 查询用户的所有回复历史
- 按 `status + reply_time` 扫描待发送的回复任务
- 按 `open_id + item_id_md5` 查询某视频下的回复记录
- 按 `comment_type` 统计不同回复方式的占比

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
