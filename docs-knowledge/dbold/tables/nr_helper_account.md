# nr_helper_account

> 角色: dim | 行数: 1,818,095 | 时间字段: create_time, update_time, last_login_time

<!-- machine-generated start -->

## 业务含义
多平台账号主表。存储账号昵称、头像、平台归属、登录凭证(token/cookie)、登录状态、分组信息、运营人等。支持微信公众号、抖音、小红书、B站、知乎等20+平台。通过 account_id 对外暴露唯一标识，通过 author_id 关联平台原生ID。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint(20) | 主键ID | | ✓ | 1 |
| account_id | varchar(32) | 账号对外唯一ID | 账号标识 | ✗ | 0de31bb918a8434ab9e63a171e52d3c9 |
| name | varchar(32) | 账号昵称 | 昵称 | ✗ | Thomas |
| alias | varchar(32) | 账号别名 | 备注名 | ✗ | |
| avatar | varchar(255) | 头像URL | 头像地址 | ✗ | https://picx.zhimg.com/... |
| author_id | varchar(255) | 平台唯一标识 | 平台原生ID | ✗ | 56c430ec5e397bddcd662c075f609055 |
| index_id | varchar(255) | 主页ID | 获取主页信息用 | ✗ | |
| group_name | varchar(255) | 分组信息 | 多分组逗号分隔 | ✗ | |
| operator_name | varchar(255) | 运营人信息 | 运营人昵称 | ✗ | |
| platform | mediumint(8) | 平台编号 | | ✓ | 12(知乎), 1(公众号), 3(抖音) |
| login_name | varchar(64) | 登录账号 | | ✗ | |
| password | varchar(64) | 登录密码 | | ✗ | |
| phone_num | varchar(32) | 联系手机号 | | ✗ | |
| login_status | varchar(16) | 登录状态 | | ✗ | Succesed / Never / Failed |
| login_expire_time | datetime | 登录过期时间 | | ✗ | 2023-12-04 10:07:12 |
| login_fail_reason | varchar(255) | 登录失败原因 | | ✗ | |
| token | text | 登录Token | | ✗ | |
| cookie | text | 登录Cookie | JSON格式 | ✗ | |
| is_top | smallint(6) | 是否置顶 | | ✗ | 0/1 |
| parent_uuid | char(32) | 团队UUID | 归属团队 | ✗ | 59f9f1e3fbbd471cbe1fd0d6f500040e |
| user_id | int(11) | 创建用户ID | 关联nr_helper_user | ✓ | 1 |
| delete_flag | tinyint(4) | 删除标记 | 逻辑删除 | ✗ | 0:未删除 1:已删除 |
| business_uuid | varchar(32) | 平台业务UUID | 如公众号account_id | ✗ | |
| list_uuid | varchar(32) | 列表UUID | 分组列表 | ✗ | |
| environment_uuid | varchar(32) | 环境UUID | 指纹环境关联 | ✗ | |
| create_time | datetime | 创建时间 | 添加时间 | ✗ | 2023-11-04 10:07:33 |
| update_time | datetime | 更新时间 | | ✗ | |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_account_bind_relation | account_id = account_id | LEFT |
| nr_helper_user | user_id = id | LEFT |
| nr_helper_account_statistics | account_id = account_id | LEFT (1:1) |
| nr_helper_environment | environment_uuid = environment_uuid | LEFT |
| nr_helper_account_list | list_uuid = list_uuid | LEFT |

## 常见查询场景
- 查询某用户所有账号：`WHERE user_id = ? AND delete_flag = 0`
- 查询在线账号数：`WHERE login_status = 'Succesed' AND login_expire_time > NOW()`
- 按平台统计账号数：`SELECT platform, COUNT(*) FROM nr_helper_account WHERE delete_flag = 0 GROUP BY platform`
- 查登录失败的账号：`WHERE login_status = 'Failed' OR login_status = 'Never'`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
