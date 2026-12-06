# nr_helper_account_statistics

> **角色**: fact | **行数**: 2,021 (M) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

账号数据统计表。存储各平台绑定账号的粉丝数、作品数及互动指标（播放/点赞/评论/收藏/转发），包含账号画像和趋势数据。每行对应一个账号的聚合统计数据。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| account_id | VARCHAR(32) | 账号ID(唯一) | ✗ | e471cdd1bfb0… |
| fans_num | BIGINT(20) | 粉丝数 | ✓ | 70 |
| fans_num_update_time | DATETIME | 粉丝数更新时间 | ✗ | 2024-01-24 |
| work_count | INT(11) | 作品数 | ✓ | — |
| real_work_count | INT(11) | 实际作品数 | ✓ | 0 |
| play_count | BIGINT(20) | 播放数 | ✓ | — |
| like_count | BIGINT(20) | 点赞数 | ✓ | — |
| comment_count | BIGINT(20) | 评论数 | ✓ | — |
| fav_count | BIGINT(20) | 收藏数 | ✓ | — |
| share_count | BIGINT(20) | 转发数 | ✓ | — |
| account_portrait | LONGTEXT | 账号画像(JSON) | ✗ | — |
| trend_data | LONGTEXT | 趋势数据 | ✗ | — |
| create_time | DATETIME | 创建时间 | ✗ | 2023-11-02 |
| update_time | DATETIME | 更新时间 | ✗ | 2024-01-24 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_account | account_id | account_id | LEFT |
| nr_helper_account_works | account_id | account_id | LEFT |

## 常见查询场景

1. **高粉丝账号**: `SELECT a.name, s.fans_num FROM nr_helper_account_statistics s LEFT JOIN nr_helper_account a USING(account_id) ORDER BY s.fans_num DESC LIMIT 10;`

<!-- machine-generated end -->

## 人工备注

（无）
