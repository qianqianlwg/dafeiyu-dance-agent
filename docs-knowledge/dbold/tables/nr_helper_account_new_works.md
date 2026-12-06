# nr_helper_account_new_works

> 角色: fact | 行数: 41,515,641 (XL) | 时间字段: publish_time, data_update_time

## 业务含义
账号作品数据采集表（新版），是数据库中规模最大的表。从各平台（小红书、抖音、B站等）采集授权账号的作品数据，包括标题、封面、播放量、点赞/评论/收藏/转发等互动指标。通过 `author_id+platform+work_id` 唯一标识每篇作品。与 nr_helper_account_works 功能类似，此表数据更全面（含扩展字段、OSS封面等）。

## 核心字段

| 字段 | 类型 | 业务名 | 可聚合 |
|---|---|---|---|
| work_id | varchar(64) | 作品平台唯一标识 | ✗ |
| author_id | varchar(255) | 账号平台唯一标识 | ✗ |
| platform | mediumint(8) | 平台编号 | ✓ |
| title | varchar(2048) | 标题 | ✗ |
| cover | varchar(1024) | 封面URL | ✗ |
| oss_cover | varchar(512) | OSS转存封面 | ✗ |
| describe | text | 描述 | ✗ |
| publish_time | datetime | 发布时间 | ✗ |
| share_link | varchar(1024) | 发文链接 | ✗ |
| play_count | int(11) | 播放数 | ✓ |
| like_count | int(11) | 点赞数 | ✓ |
| comment_count | int(11) | 评论数 | ✓ |
| fav_count | int(11) | 收藏数 | ✓ |
| share_count | int(11) | 转发数 | ✓ |
| publish_type | varchar(12) | 发文类型 | Video / Picture |
| work_type | tinyint(1) | 作品类型 | 0:公开 1:私密 2:好友可见 |
| data_update_time | datetime | 数据更新时间 | ✗ |
| expand_field | longtext | 扩展字段JSON | ✗ |

## 关联关系

| 目标表 | 关联字段 |
|---|---|
| nr_helper_account | author_id = author_id AND platform = platform |

<!-- machine-generated end -->
