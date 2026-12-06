# nr_helper_account_statistics

> 角色: fact | 行数: 1,725,951 (L级) | 时间字段: fans_num_update_time

<!-- machine-generated start -->

## 业务含义
账号统计数据聚合表。按账号维度汇总粉丝数、作品数、总播放/点赞/评论/收藏/转发量，存储账号画像JSON（粉丝画像/性别/年龄/地域分布）和趋势数据JSON（粉丝趋势/播放趋势/互动趋势）。是数据中心"账号分析"模块的核心数据源。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint(20) unsigned | 主键ID | — | — | 1 |
| account_id | varchar(32) | 账号ID(唯一) | — | ✗ | f9cc19a66d5c41ea... |
| fans_num | bigint(20) | 粉丝数 | 粉丝总量 | ✓ | 6 |
| fans_num_update_time | datetime | 粉丝数更新时间 | — | ✗ | 2026-03-24 15:57:01 |
| work_count | int(11) | 作品数 | 作品总量 | ✓ | 183 |
| work_update_time | datetime | 作品数据更新时间 | — | ✗ | 2026-03-24 15:57:02 |
| play_count | bigint(20) | 播放量 | 总播放数 | ✓ | 28441 |
| like_count | bigint(20) | 点赞数 | 总点赞 | ✓ | 413 |
| comment_count | bigint(20) | 评论数 | 总评论 | ✓ | 93 |
| fav_count | bigint(20) | 收藏数 | 总收藏 | ✓ | 29 |
| share_count | bigint(20) | 转发数 | 总转发 | ✓ | 916 |
| account_portrait | longtext | 账号画像JSON | 粉丝画像 | ✗ | {"fansPortraitNew":{...}} |
| portrait_update_time | datetime | 画像更新时间 | — | ✗ | 2026-03-24 15:57:01 |
| trend_data | longtext | 趋势数据JSON | 数据趋势 | ✗ | {"maxDate":"2026-03-23",...} |
| trend_update_time | datetime | 趋势更新时间 | — | ✗ | 2026-03-24 15:57:00 |
| real_work_count | int(11) | 实际作品数 | — | ✓ | 164 |
| create_time | datetime | 创建时间 | — | ✗ | 2023-11-04 10:31:28 |
| update_time | datetime | 更新时间 | — | ✗ | 2026-03-24 15:57:02 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_account | account_id = account_id | LEFT |
| nr_helper_account_new_works | account_id → author_id | LEFT |

## 常见查询场景
- 按 `account_id` 获取账号全维度互动数据快照
- 按 `fans_num` 降序排名高粉丝账号
- 按 `work_update_time` 扫描待刷新数据的账号
- 解析 `account_portrait` JSON 分析粉丝画像

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
