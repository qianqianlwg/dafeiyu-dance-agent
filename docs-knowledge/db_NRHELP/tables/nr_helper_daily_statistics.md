# nr_helper_daily_statistics

> **角色**: fact | **行数**: 901 (S) | **时间字段**: statistical_time

<!-- machine-generated start -->

## 业务含义

小助手客户端每日核心运营指标汇总表。以天为粒度，统计日活用户、注册、绑定账号、发布、支付、下载等全链路指标。每行代表一个自然日的全平台运营数据快照。

## 字段

| 字段名 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|--------|------|--------|------|--------|--------|
| id | BIGINT(20) | 主键ID | — | ✓ | 1 |
| statistical_time | DATE | 统计日期 | 日期 | ✗ | 2023-11-01 |
| user_active_num | INT(11) | 客户端日活用户数 | 日活 | ✓ | 0 |
| new_active_num | INT(11) | 新日活数量 | 新日活 | ✓ | — |
| guest_active_num | INT(11) | 游客日活数量 | 游客日活 | ✓ | — |
| web_register_num | INT(11) | 网页端注册数 | web注册 | ✓ | 0 |
| app_register_num | INT(11) | 客户端注册数 | app注册 | ✓ | 0 |
| bind_account_num | INT(11) | 今日绑定账号数 | 绑定数 | ✓ | 1 |
| guest_bind_account_num | INT(11) | 游客绑定账号数 | 游客绑定 | ✓ | — |
| total_bind_account_num | INT(11) | 总绑定账号数(去重) | 总绑定 | ✓ | — |
| first_bind_account_num | INT(11) | 首登用户绑定账号数 | 首登绑定 | ✓ | — |
| publish_num | INT(11) | 今日发布数量 | 发布数 | ✓ | 0 |
| publish_user_num | INT(11) | 今日发布用户数 | 发布用户 | ✓ | — |
| publish_account_num | INT(11) | 今日发布账号数 | 发布账号 | ✓ | — |
| first_publish_num | INT(11) | 首登用户发布数 | 首登发布 | ✓ | — |
| index_review_num | INT(11) | 落地页访问数量 | 落地页 | ✓ | — |
| down_num | INT(11) | 客户端下载量 | 下载量 | ✓ | 0 |
| first_app_nums | INT(11) | 首次使用App用户数 | 首用App | ✓ | — |
| pay_intent_num | INT(11) | 支付订单数 | 支付数 | ✓ | 1 |
| pay_intent_money | DECIMAL(10,2) | 支付总额 | 支付金额 | ✓ | 119.00 |
| account_open_num | INT(11) | 账号打开窗口次数 | 开窗次数 | ✓ | — |
| account_open_user_num | INT(11) | 账号打开窗口用户数 | 开窗用户 | ✓ | — |
| account_online_num | INT(11) | 账号有效在线数 | 在线数 | ✓ | — |
| pull_dy_resource_num | INT(11) | 抖音可拉取资源数 | 抖音资源 | ✓ | — |
| valid_dy_resource_num | INT(11) | 抖音反馈有效账号数 | 有效账号 | ✓ | — |
| invalid_dy_resource_num | INT(11) | 抖音反馈无效账号数 | 无效账号 | ✓ | — |
| account_alias_modify_account_num | INT(11) | 修改备注账号数 | 备注修改 | ✓ | 0 |
| account_alias_modify_user_num | INT(11) | 修改备注用户数 | 备注修改用户 | ✓ | 0 |
| account_list_modify_account_num | INT(11) | 修改列表账号数 | 列表修改 | ✓ | 0 |
| account_group_modify_account_num | INT(11) | 修改分组账号数 | 分组修改 | ✓ | 0 |
| create_time | DATETIME | 创建时间 | — | ✗ | 2023-11-28 11:19:09 |
| update_time | DATETIME | 更新时间 | — | ✗ | 2023-11-28 11:19:09 |

…（共 47 字段，此处折叠 15 个明细/列表字段）

## 主键与索引

| 类型 | 字段 | 说明 |
|------|------|------|
| PRIMARY | id | 自增主键 |
| UNIQUE | statistical_time | 统计日期唯一索引 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_vip_daily_statistics | statistical_time | statistical_time | LEFT | 同日VIP维度统计 |

## 常见查询场景

1. **最近N天日活趋势**: 监控客户端DAU变化
   ```sql
   SELECT statistical_time, user_active_num, new_active_num
   FROM nr_helper_daily_statistics
   WHERE statistical_time >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)
   ORDER BY statistical_time;
   ```

2. **支付转化分析**: 日活→支付漏斗
   ```sql
   SELECT statistical_time, user_active_num, pay_intent_num,
          ROUND(pay_intent_num / user_active_num * 100, 2) AS pay_rate
   FROM nr_helper_daily_statistics
   WHERE user_active_num > 0;
   ```

3. **注册来源对比**: 网页端 vs 客户端
   ```sql
   SELECT statistical_time, web_register_num, app_register_num
   FROM nr_helper_daily_statistics
   ORDER BY statistical_time DESC LIMIT 30;
   ```

<!-- machine-generated end -->

## 人工备注

（无）
