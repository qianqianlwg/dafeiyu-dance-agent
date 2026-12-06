# nr_helper_push_message_record

> 角色: fact | 行数: 9,566,762 | 时间字段: create_time

## 业务含义
消息推送记录表。记录系统向用户推送的各类通知消息（如新任务提醒、系统通知等），存储消息体JSON、消息用途、接收用户、已读状态。用于客户端消息中心展示。

## 核心字段

| 字段 | 类型 | 业务名 | 值域 |
|---|---|---|---|
| uuid | varchar(32) | 消息UUID | |
| parent_uuid | char(32) | 团队UUID | |
| receive_user_id | bigint(20) | 接收用户ID | |
| message_body | text | 消息体JSON | {"content":"...", "insideUrl":"...", "title":"..."} |
| message_type | tinyint(4) | 消息类型 | 0:text |
| message_purpose | varchar(32) | 消息用途 | 如"小红书任务" |
| is_read | tinyint(4) | 是否已读 | 0:未读 1:已读 |
| create_time | datetime | 创建时间 | |
