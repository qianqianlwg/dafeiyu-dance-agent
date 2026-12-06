# nr_helper_account

> **角色**: dim | **行数**: 3,419 (M) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

小助手绑定平台账号主表。存储用户在各平台（微信、抖音、快手等）绑定的账号信息，包括登录凭证（Token/Cookie）、在线状态、分组归属等。每行代表一个已绑定的平台账号实例。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 3 |
| account_id | VARCHAR(32) | 账号唯一标识 | ✗ | 61977485ba28… |
| name | VARCHAR(32) | 账号昵称 | ✗ | ScienceMonster |
| alias | VARCHAR(32) | 账号别名(备注) | ✗ | — |
| avatar | VARCHAR(255) | 头像地址 | ✗ | http://wx.qlogo.cn/… |
| author_id | VARCHAR(255) | 平台唯一标识 | ✗ | 3880610827 |
| index_id | VARCHAR(255) | 账号主页ID | ✗ | 3880610827 |
| platform | MEDIUMINT(8) | 平台编号 | ✓ | 1(微信) |
| login_name | VARCHAR(64) | 登录账号 | ✗ | — |
| login_status | VARCHAR(16) | 登录状态 | ✗ | Never/Succesed |
| login_expire_time | DATETIME | 登录过期时间 | ✗ | 2023-10-20 |
| token | TEXT | 登录Token | ✗ | — |
| cookie | TEXT | 登录Cookie | ✗ | [{…}] |
| is_top | SMALLINT(6) | 是否置顶 | ✓ | 0/1 |
| parent_uuid | CHAR(32) | 团队UUID | ✗ | 5db909e2c0d… |
| user_id | INT(11) | 所属用户ID | ✓ | 1 |
| delete_flag | TINYINT(4) | 删除标记 | ✓ | 0(未删)/1(已删) |
| delete_time | DATETIME | 删除时间 | ✗ | — |
| delete_user_id | INT(11) | 删除人ID | ✓ | — |
| environment_uuid | VARCHAR(32) | 环境UUID | ✗ | — |
| list_uuid | VARCHAR(32) | 列表UUID | ✗ | — |
| create_time | DATETIME | 创建时间 | ✗ | 2023-12-07 |
| update_time | DATETIME | 更新时间 | ✗ | 2024-08-23 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_user | user_id | id | LEFT | 账号→用户 N:1 |
| nr_helper_account_statistics | account_id | account_id | LEFT | 账号→统计 1:1 |
| nr_helper_account_works | account_id | account_id | LEFT | 账号→作品 1:N |
| nr_helper_publish_task | account_id | account_id | LEFT | 账号→发布任务 1:N |
| nr_helper_team_info | parent_uuid | uuid | LEFT | 账号→团队 N:1 |

## 常见查询场景

1. **某用户所有绑定账号**: `SELECT * FROM nr_helper_account WHERE user_id=? AND delete_flag=0;`
2. **按平台统计绑定数**: `SELECT platform, COUNT(*) FROM nr_helper_account WHERE delete_flag=0 GROUP BY platform;`
3. **登录过期账号**: `SELECT account_id, name FROM nr_helper_account WHERE login_expire_time < NOW() AND delete_flag=0;`

<!-- machine-generated end -->

## 人工备注

### platform 字段枚举值

| platform 值 | 平台名称 | 别名 |
|-------------|----------|------|
| 1 | 微信视频号 | 微信 |
| 2 | 小红书 | 小红薯 |
| 3 | 抖音 | TikTok（国内版） |
| 6 | 快手 | — |
| 7 | B站（哔哔） | bilibili |
| 8 | 微信公众号 | — |

> **使用说明**：分析时直接用以上数字编号进行过滤，无需再来查询确认。
> 例：查小红书数据用 `filters: [{"field": "platform", "op": "=", "value": 2}]`
