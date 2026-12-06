# nr_helper_auth_douyin_account_video

> 角色: fact | 行数: 317,060 | 时间字段: video_create_time, last_update_time, comment_last_update_time

## 业务含义
抖音授权视频数据表。存储已授权抖音账号的视频作品信息（标题/封面/播放/点赞/评论/下载/转发），以及视频状态（公开/私密/审核中/已删除）、数据拉取时间。通过 `item_id_md5` 唯一标识每条视频，通过 `open_id` 关联授权账号。

## 核心字段

| 字段 | 类型 | 业务名 | 值域 |
|---|---|---|---|
| item_id_md5 | varchar(32) | 视频ID(MD5) | 唯一索引 |
| video_id | varchar(32) | 视频video_id | |
| item_id | varchar(128) | 视频原始ID | 加密值 |
| open_id | varchar(40) | 抖音授权open_id | |
| title | varchar(1024) | 视频标题 | |
| cover | varchar(1024) | 视频封面 | |
| video_status | int(11) | 视频状态 | -1:私密/已删除 1:已发布 2:不适宜公开 4:审核中 5:公开 |
| is_reviewed | tinyint(4) | 审核是否结束 | 0:审核中 1:审核完毕 |
| share_url | varchar(512) | 播放页链接 | |
| media_type | tinyint(4) | 媒体类型 | 2:图集 4:视频 |
| is_top | tinyint(4) | 是否置顶 | 0/1 |
| play_count | int(11) | 播放数 | |
| share_count | int(11) | 分享数 | |
| comment_count | int(11) | 评论数 | |
| digg_count | int(11) | 点赞数 | |
| download_count | int(11) | 下载数 | |
| forward_count | int(11) | 转发数 | |
| video_create_time | datetime | 视频创建时间 | |
| last_update_time | datetime | 数据拉取最新时间 | |
| comment_last_update_time | datetime | 评论最新更新时间 | |

## 关联关系

| 目标表 | 关联字段 |
|---|---|
| nr_helper_auth_douyin_account | open_id = open_id |
| nr_helper_auth_douyin_account_video_comment | item_id_md5 = item_id_md5 |

<!-- machine-generated end -->
