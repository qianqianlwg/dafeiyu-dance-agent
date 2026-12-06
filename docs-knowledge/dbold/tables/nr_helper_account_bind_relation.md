# nr_helper_account_bind_relation

> 角色: relation | 行数: 2,029,671 | 时间字段: create_time, bind_time

<!-- machine-generated start -->

## 业务含义
用户与账号的多对多绑定关系表。管理用户（user_id）通过扫码/口令等方式绑定平台账号（account_id）的完整生命周期：绑定→置顶→解绑。支持绑定来源区分（小豆芽/商桥小工具）、运营者标记、环境绑定等。

## 字段

| 字段 | 类型 | 业务名 | 可聚合 | 示例值 |
|---|---|---|---|---|
| id | bigint(20) | 主键ID | ✓ | 1 |
| uuid | varchar(32) | 绑定关系UUID | ✗ | 917a6cc73c03... |
| user_id | bigint(20) | 绑定用户ID | ✓ | 1 |
| account_id | varchar(32) | 账号ID | ✗ | 0de31bb918... |
| alias | varchar(32) | 账号别名 | ✗ | |
| type | tinyint(4) | 绑定类型 | ✗ | 1扫码/2口令/3企业授权 |
| is_top | tinyint(4) | 是否置顶 | ✗ | 0/1 |
| bind_status | tinyint(4) | 绑定状态 | ✓ | 0正常/1解除/2被解除/3过期 |
| bind_time | datetime | 绑定/解绑时间 | ✗ | 2023-11-04 10:07:33 |
| bind_code | varchar(32) | 口令绑定code | ✗ | |
| authorize_user_id | bigint(20) | 授权用户ID | ✓ | |
| remark | varchar(255) | 账号备注 | ✗ | |
| list_uuid | varchar(32) | 列表UUID | ✗ | |
| environment_uuid | varchar(32) | 绑定环境UUID | ✗ | |
| operator_mark | tinyint(4) | 运营者标记 | ✗ | 1:运营者 |
| bind_account_source | tinyint(4) | 绑定来源 | ✗ | 0:小豆芽 1:商桥 |
| create_time | datetime | 创建时间 | ✗ | |
| update_time | datetime | 更新时间 | ✗ | |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user | user_id = id | LEFT |
| nr_helper_account | account_id = account_id | LEFT |
| nr_helper_environment | environment_uuid = environment_uuid | LEFT |

## 常见查询场景
- 查询用户所有绑定账号：`WHERE user_id = ? AND bind_status = 0`
- 查询某账号被哪些用户绑定：`WHERE account_id = ? AND bind_status = 0`
- 按绑定来源统计：`SELECT bind_account_source, COUNT(*) GROUP BY bind_account_source`

<!-- machine-generated end -->
