# nr_helper_account_offline_record

> 角色: fact | 行数: 5,596,506 | 时间字段: offline_time

## 业务含义
账号掉线记录表。追踪每个账号的离线事件（检测登录 + 采集反馈），记录离线时间、上次登录时间、间隔小时数、最近发布任务时间、Token有效期等。用于分析账号稳定性、触发重新登录提醒。

## 核心字段

| 字段 | 类型 | 业务名 | 值域 |
|---|---|---|---|
| account_id | varchar(32) | 账号ID | |
| platform | int(11) | 平台ID | |
| user_id | int(11) | 反馈用户ID | |
| offline_time | datetime | 离线时间 | |
| last_login_time | datetime | 上次登录时间 | |
| interval_hour | int(11) | 间隔小时数 | |
| last_offer_token_date | date | 最近有效Token日期 | |
| last_publish_time | datetime | 最近发布时间 | |
| source | tinyint(4) | 掉线来源 | 1:检测登录 2:采集反馈 |

## 常见查询
- 频繁掉线账号：`SELECT account_id, COUNT(*) AS cnt GROUP BY account_id ORDER BY cnt DESC`
- 今日掉线：`WHERE offline_time >= CURDATE()`

<!-- machine-generated end -->
