# nr_helper_account_works

> 角色: fact | 行数: 2,005,070 | 时间字段: publish_time

<!-- machine-generated start -->

## 业务含义
账号作品数据表，存储各平台账号发布的作品级数据，包括标题、封面、描述、分享链接、播放/点赞/评论/收藏/转发数、作品类型和权限标识。是数据中心-作品维度的核心事实表。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint unsigned | 主键ID | — | ✗ | 2019273 |
| work_id | varchar(64) | 作品平台唯一标识 | — | ✗ | work_dy_xxx |
| account_id | varchar(32) | 账号ID | — | ✗ | acc_xxx |
| user_id | int | 用户ID | — | ✗ | 12345 |
| platform | mediumint | 平台编号 | — | ✗ | 1(抖音) |
| title | varchar(2048) | 标题 | — | ✗ | 夏日新品推荐 |
| cover | varchar(1024) | 封面URL | — | ✗ | https://... |
| oss_cover | varchar(512) | OSS转存封面 | — | ✗ | https://oss... |
| describe | varchar(2048) | 描述 | — | ✗ | 今日推荐... |
| publish_time | datetime | 发布时间 | — | ✗ | 2025-07-16 10:00 |
| share_link | varchar(1024) | 分享链接 | — | ✗ | https://douyin... |
| play_count | int | 播放数 | — | ✓ | 50000 |
| like_count | int | 点赞数 | — | ✓ | 3500 |
| comment_count | int | 评论数 | — | ✓ | 120 |
| fav_count | int | 收藏数 | — | ✓ | 250 |
| share_count | int | 转发数 | — | ✓ | 180 |
| publish_type | varchar(12) | 发文类型 | Video/Picture | ✗ | Video |
| work_type | tinyint | 作品可见性 | 0公开/1私密/2好友 | ✗ | 0 |
| permission_code | varchar(12) | 权限标识 | — | ✗ | 公开 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-16 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_account | account_id = account_id | LEFT |
| nr_helper_user | user_id = id | LEFT |

## 常见查询场景
- 作品互动排行：`SELECT title, play_count, like_count FROM nr_helper_account_works WHERE account_id=? ORDER BY play_count DESC LIMIT 20`
- 账号发布作品趋势：`SELECT DATE(publish_time), COUNT(*) FROM nr_helper_account_works WHERE account_id=? GROUP BY 1`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
