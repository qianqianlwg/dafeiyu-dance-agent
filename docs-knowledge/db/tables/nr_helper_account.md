# nr_helper_account

> 角色: dim | 行数: 1,821,719 | 时间字段: create_time, last_login_time

<!-- machine-generated start -->

## 业务含义
核心账号主表，存储各平台自媒体账号的登录凭证（Cookie/Token）、平台标识、登录状态、所属用户/团队/环境等。是多平台账号管理的中心枢纽。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 主键ID | - | ✗ | 1 |
| account_id | varchar(32) | 账号对外唯一ID | account_uuid | ✗ | 0de31bb9... |
| name | varchar(32) | 账号昵称 | 账号名 | ✗ | Thomas |
| alias | varchar(32) | 账号别名 | 备注名 | ✗ | - |
| avatar | varchar(255) | 头像URL | - | ✗ | https://... |
| author_id | varchar(255) | 平台唯一标识 | 作者ID | ✗ | 56c430ec... |
| index_id | varchar(255) | 账号主页ID | - | ✗ | gh_66fdd7... |
| group_name | varchar(255) | 分组信息 | - | ✗ | - |
| operator_name | varchar(255) | 运营人信息 | - | ✗ | - |
| platform | mediumint | 平台编号 | 平台ID | ✓ | 12 |
| login_name | varchar(64) | 登录账号 | - | ✗ | - |
| password | varchar(64) | 登录密码 | - | ✗ | - |
| phone_num | varchar(32) | 联系手机号 | - | ✗ | - |
| last_login_time | datetime | 最近登录时间 | - | ✗ | 2023-12-04 |
| login_status | varchar(16) | 登录状态 | Succesed/Never | ✗ | Succesed |
| login_expire_time | datetime | 登录过期时间 | - | ✗ | 2023-12-04 |
| login_fail_reason | varchar(255) | 登录失败原因 | - | ✗ | - |
| token | text | 登录Token | - | ✗ | - |
| cookie | text | 登录Cookie | - | ✗ | [{...}] |
| is_top | smallint | 是否置顶 | 1置顶/0未置顶 | ✓ | 0 |
| parent_uuid | char(32) | 团队UUID | - | ✗ | 59f9f1e3... |
| user_id | int | 创建用户ID | - | ✗ | 1 |
| delete_flag | tinyint | 删除标记 | 0未删/1已删 | ✓ | 0 |
| business_uuid | varchar(32) | 平台业务UUID | 微信公众号app_id | ✗ | - |
| list_uuid | varchar(32) | 列表UUID | - | ✗ | - |
| environment_uuid | varchar(32) | 环境UUID | 指纹环境 | ✗ | - |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_account_bind_relation | account_id = account_id | LEFT |
| nr_helper_account_statistics | account_id = account_id | LEFT |
| nr_helper_account_works | account_id = account_id | LEFT |
| nr_helper_user | user_id = id | LEFT |
| nr_helper_team_info | parent_uuid = uuid | LEFT |
| nr_helper_environment | environment_uuid = environment_uuid | LEFT |

## 常见查询场景
- 按平台统计账号数: `SELECT platform, COUNT(*) FROM nr_helper_account WHERE delete_flag=0 GROUP BY platform`
- 在线账号数: `SELECT COUNT(*) FROM nr_helper_account WHERE login_status='Succesed' AND delete_flag=0`
- 用户绑定账号列表: `SELECT a.* FROM nr_helper_account a JOIN nr_helper_account_bind_relation r ON a.account_id=r.account_id WHERE r.user_id=? AND r.bind_status=0`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
