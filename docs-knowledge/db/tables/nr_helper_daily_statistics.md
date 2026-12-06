# nr_helper_daily_statistics

> 角色: fact | 行数: 922 | 时间字段: statistical_time

<!-- machine-generated start -->

## 业务含义
平台每日核心运营指标汇总表，由定时任务T+1生成。涵盖用户活跃、下载转化、账号绑定、发布行为、支付收入、抖音资源拉取等关键指标，是运营分析的「北极星」数据源。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 主键ID | - | ✗ | 1 |
| statistical_time | date | 统计日期 | 日期 | ✗ | 2024-06-01 |
| index_review_num | int | 落地页访问数 | 落地页PV | ✓ | 1523 |
| down_num | int | 客户端下载数 | 下载量 | ✓ | 89 |
| user_active_num | int | 日活跃用户数 | DAU, 日活 | ✓ | 12345 |
| guest_active_num | int | 游客日活数 | 游客DAU | ✓ | 234 |
| new_active_num | int | 新日活数 | 新用户日活 | ✓ | 56 |
| web_register_num | int | 网页端注册数 | Web注册 | ✓ | 12 |
| app_register_num | int | 客户端注册数 | App注册 | ✓ | 34 |
| bind_account_num | int | 绑定账号数 | 账号绑定量 | ✓ | 456 |
| total_bind_account_num | int | 总绑定账号数(去重) | - | ✓ | 389 |
| publish_num | int | 发布数量 | 发布量 | ✓ | 2345 |
| publish_account_num | int | 发布账号数量 | 发布覆盖账号 | ✓ | 567 |
| account_open_num | int | 账号打开窗口次数 | 多开次数 | ✓ | 890 |
| account_online_num | int | 账号有效在线数 | 在线账号 | ✓ | 3456 |
| pay_intent_num | int | 支付订单数 | 订单量 | ✓ | 23 |
| pay_intent_money | decimal | 支付总额 | 收入,GMV | ✓ | 15880.00 |
| pull_dy_resource_num | int | 抖音可拉取资源数 | - | ✓ | 120 |
| valid_dy_resource_num | int | 抖音有效资源数 | - | ✓ | 98 |
| first_app_nums | int | 首次使用App用户数 | 新增App用户 | ✓ | 45 |
| first_bind_account_num | int | 首绑账号数 | - | ✓ | 67 |
| first_publish_num | int | 首登用户发布数 | - | ✓ | 12 |
| publish_user_num | int | 发布使用用户数 | 发布用户 | ✓ | 345 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_vip_daily_statistics | statistical_time = statistical_time | LEFT |
| nr_helper_active_team_daily_statistics | statistical_time = statistical_time | LEFT |

## 常见查询场景
- 最近N天DAU趋势: `SELECT statistical_time, user_active_num FROM nr_helper_daily_statistics WHERE statistical_time >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)`
- 每日支付收入: `SELECT statistical_time, pay_intent_num, pay_intent_money FROM nr_helper_daily_statistics ORDER BY statistical_time DESC`
- 发布转化率: `SELECT statistical_time, publish_num, publish_user_num, ROUND(publish_num/publish_user_num,1) AS avg_publish_per_user`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
