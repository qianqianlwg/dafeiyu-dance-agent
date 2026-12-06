# nr_helper_account_works

> **角色**: fact | **行数**: 8,275 (M) | **时间字段**: publish_time

<!-- machine-generated start -->

## 业务含义

账号作品数据表。存储各平台绑定账号发布的作品信息及其互动数据（播放、点赞、评论、收藏、转发）。每行代表一个作品实例。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 4 |
| work_id | VARCHAR(64) | 作品平台唯一标识 | ✗ | 1f40e9fcf91c… |
| account_id | VARCHAR(32) | 账号ID | ✗ | 95939ea456ed… |
| user_id | INT(11) | 用户ID | ✓ | 4 |
| platform | MEDIUMINT(8) | 平台编号 | ✓ | 8(视频号) |
| title | VARCHAR(2048) | 标题 | ✗ | 【超燃回顾…】 |
| cover | VARCHAR(1024) | 封面 | ✗ | https://finder.video.qq.com/… |
| describe | VARCHAR(1024) | 描述 | ✗ | — |
| share_link | VARCHAR(1024) | 发文链接 | ✗ | https://finder.video.qq.com/… |
| publish_time | DATETIME | 发布时间 | ✗ | 2023-12-07 |
| publish_type | VARCHAR(12) | 发文类型 | ✗ | Video/Picture |
| work_type | TINYINT(1) | 作品类型 | ✓ | 0(公开)/1(私密)/2(好友可见) |
| play_count | INT(11) | 播放数 | ✓ | 1152 |
| like_count | INT(11) | 点赞数 | ✓ | 1 |
| comment_count | INT(11) | 评论数 | ✓ | 0 |
| fav_count | INT(11) | 收藏数 | ✓ | 1 |
| share_count | INT(11) | 转发数 | ✓ | 0 |
| create_time | DATETIME | 创建时间 | ✗ | 2023-12-14 |
| update_time | DATETIME | 更新时间 | ✗ | 2024-01-10 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_account | account_id | account_id | LEFT | 作品→账号 N:1 |
| nr_helper_account_statistics | account_id | account_id | LEFT | 作品→账号统计 N:1 |

## 常见查询场景

1. **热门作品TopN**: `SELECT title, play_count FROM nr_helper_account_works ORDER BY play_count DESC LIMIT 10;`
2. **某账号作品列表**: `SELECT * FROM nr_helper_account_works WHERE account_id=? ORDER BY publish_time DESC;`

<!-- machine-generated end -->

## 人工备注

（无）
