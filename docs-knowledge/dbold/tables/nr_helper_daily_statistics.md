# nr_helper_daily_statistics

> 角色: fact | 行数: 921 | 时间字段: statistical_time

<!-- machine-generated start -->

## 业务含义
小助手客户端每日核心运营指标汇总表，按天记录客户端日活、注册、下载、账号绑定、发布、支付等全链路业务指标，是运营日报的核心数据源。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint unsigned | 主键ID | — | ✗ | 925 |
| statistical_time | date | 统计日期 | 统计时间 | ✗ | 2025-07-15 |
| index_review_num | int | 落地页访问数量 | — | ✓ | 1523 |
| down_num | int | 客户端下载数量 | 下载量 | ✓ | 89 |
| user_active_num | int | 日活用户数量 | DAU | ✓ | 12450 |
| active_users | longtext | 日活用户ID列表 | — | ✗ | 1001,1002,1003 |
| guest_active_num | int | 游客日活数量 | — | ✓ | 320 |
| new_active_num | int | 新日活数量 | 新增日活 | ✓ | 156 |
| filtered_user_ids | longtext | 过滤的主账号用户ID | — | ✗ | 2001,2002 |
| web_register_num | int | 网页端注册数 | — | ✓ | 45 |
| app_register_num | int | 客户端注册数 | — | ✓ | 67 |
| bind_account_num | int | 当日绑定账号数 | — | ✓ | 234 |
| guest_bind_account_num | int | 游客绑定账号数 | — | ✓ | 12 |
| total_bind_account_num | int | 总绑定账号数(去重) | — | ✓ | 246 |
| publish_num | int | 当日发布数量 | — | ✓ | 890 |
| publish_account_num | int | 当日发布账号数 | — | ✓ | 156 |
| account_open_num | int | 账号打开窗口次数 | — | ✓ | 3456 |
| account_open_platform | varchar(1024) | 账号打开窗口平台统计 | — | ✗ | 抖音:120,快手:80 |
| account_open_user_num | int | 账号打开窗口用户数 | — | ✓ | 567 |
| account_online_num | int | 账号有效在线数 | — | ✓ | 234 |
| account_online_platform | varchar(1024) | 账号有效在线平台统计 | — | ✗ | 抖音:100,小红书:50 |
| pay_intent_num | int | 支付订单数 | — | ✓ | 23 |
| pay_intent_money | decimal(10,2) | 支付总额 | 收入金额 | ✓ | 15800.00 |
| pull_dy_resource_num | int | 抖音可拉取资源数 | — | ✓ | 456 |
| pull_dy_un_resource_num | int | 抖音可拉取资源数(去重) | — | ✓ | 389 |
| valid_dy_resource_num | int | 抖音反馈有效账号数 | — | ✓ | 378 |
| invalid_dy_resource_num | int | 抖音反馈无效账号数 | — | ✓ | 11 |
| index_review_detail | varchar(1024) | 落地页访问来源明细 | — | ✗ | 百度:500,抖音:300 |
| down_detail | varchar(1024) | 下载来源明细 | — | ✗ | 官网:45,应用宝:30 |
| first_app_users | text | 首次使用App用户ID | — | ✗ | 5001,5002 |
| first_app_nums | int | 首次使用App用户数 | 新用户数 | ✓ | 89 |
| first_bind_account_num | int | 手动绑定账号数 | — | ✓ | 67 |
| first_publish_num | int | 首登用户发布数 | — | ✓ | 12 |
| publish_user_num | int | 发布使用用户数 | — | ✓ | 145 |
| message_open_users | text | 私信打开用户ID | — | ✗ | 3001,3002 |
| data_refresh_users | text | 数据中心刷新用户ID | — | ✗ | 4001,4002 |
| account_open_users | text | 多开面板打开用户ID | — | ✗ | 6001,6002 |
| function_users | longtext | 功能使用用户ID | — | ✗ | 7001,7002 |
| buyin_login_num | varchar(128) | 百应登录数量 | — | ✗ | 120|20|100 |
| account_alias_modify_account_num | int | 修改备注账号数 | — | ✓ | 34 |
| account_alias_modify_user_num | int | 修改备注用户数 | — | ✓ | 28 |
| account_list_modify_account_num | int | 修改列表账号数 | — | ✓ | 15 |
| account_list_modify_user_num | int | 修改列表用户数 | — | ✓ | 12 |
| account_group_modify_account_num | int | 修改分组账号数 | — | ✓ | 8 |
| account_group_modify_user_num | int | 修改分组用户数 | — | ✓ | 6 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-16 00:00:01 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 12:30:00 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| — | — | 独立汇总表，无直接外键关联 |

## 常见查询场景
- 最近 N 天 DAU 趋势：`SELECT statistical_time, user_active_num FROM nr_helper_daily_statistics WHERE statistical_time >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)`
- 每日收入汇总：`SELECT statistical_time, pay_intent_num, pay_intent_money ORDER BY statistical_time DESC`
- 下载转化漏斗：`index_review_num → down_num → app_register_num → user_active_num`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
