# nr_helper_account_statistics

> 角色: fact | 行数: 1,723,778 | 时间字段: fans_num_update_time, work_update_time

## 业务含义
账号数据统计汇总表。与 nr_helper_account 一一对应（account_id 唯一），存储账号的粉丝数、作品数、总互动量（播放/点赞/评论/收藏/转发）、账号画像JSON、数据趋势JSON。数据通过定时采集更新。

## 核心字段

| 字段 | 类型 | 业务名 | 可聚合 |
|---|---|---|---|
| account_id | varchar(32) | 账号ID(唯一) | ✗ |
| fans_num | bigint(20) | 粉丝数 | ✓ |
| fans_num_update_time | datetime | 粉丝数更新时间 | ✗ |
| work_count | int(11) | 作品数 | ✓ |
| real_work_count | int(11) | 实际作品数 | ✓ |
| play_count | bigint(20) | 总播放数 | ✓ |
| like_count | bigint(20) | 总点赞数 | ✓ |
| comment_count | bigint(20) | 总评论数 | ✓ |
| fav_count | bigint(20) | 总收藏数 | ✓ |
| share_count | bigint(20) | 总转发数 | ✓ |
| account_portrait | longtext | 账号画像JSON | ✗ |
| trend_data | longtext | 数据趋势JSON | ✗ |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_account | account_id = account_id | 1:1 |

<!-- machine-generated end -->
