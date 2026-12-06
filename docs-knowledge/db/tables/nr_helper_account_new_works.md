# nr_helper_account_new_works

> 角色: fact | 行数: 41,575,739 (XL) | 时间字段: publish_time, data_update_time

<!-- machine-generated start -->

## 业务含义
数据库最大表，存储各平台账号的全量作品数据。每条记录包含作品基本信息（标题/封面/链接）和互动指标（播放/点赞/评论/收藏/转发数）。数据通过定时拉取更新(data_update_time)。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 主键ID | - | ✗ | 1 |
| work_id | varchar(64) | 作品平台唯一ID | - | ✗ | 666ff8e1... |
| author_id | varchar(255) | 作者平台ID | - | ✗ | 5ecfcaa8... |
| platform | mediumint | 平台编号 | - | ✓ | 2 |
| title | varchar(2048) | 作品标题 | - | ✗ | 🐳对比🎶 |
| cover | varchar(1024) | 封面URL | - | ✗ | http://... |
| oss_cover | varchar(512) | OSS转存封面 | - | ✗ | https://nr-helper... |
| describe | text | 作品描述 | - | ✗ | - |
| publish_time | datetime | 发布时间 | - | ✗ | 2024-06-17 |
| share_link | varchar(1024) | 作品链接 | - | ✗ | https://www.xiaohongshu.com/... |
| play_count | int | 播放数 | 阅读量 | ✓ | 101 |
| like_count | int | 点赞数 | - | ✓ | 2 |
| comment_count | int | 评论数 | - | ✓ | 0 |
| fav_count | int | 收藏数 | - | ✓ | 1 |
| share_count | int | 转发数 | 分享数 | ✓ | 0 |
| publish_type | varchar(12) | 发文类型 | Video/Picture | ✗ | Picture |
| work_type | tinyint | 作品类型 | 0公开/1私密/2好友 | ✗ | 0 |
| data_update_time | datetime | 数据更新时间 | - | ✗ | 2024-08-06 |
| expand_field | longtext | 扩展字段JSON | - | ✗ | - |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_account_statistics | author_id = author_id | LEFT |
| nr_helper_account | author_id = author_id | LEFT |

## 常见查询场景
- Top N 播放量作品: `SELECT title, play_count, like_count FROM nr_helper_account_new_works ORDER BY play_count DESC LIMIT 10`
- 按平台