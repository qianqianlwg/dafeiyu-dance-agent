# nr_helper_weixin_account_income_log

> 角色: fact | 行数: 1,007,976 | 时间字段: income_time

## 业务含义
微信公众号流量主收益记录表。每日采集授权公众号的广告收入数据，包含昨日收入、总收入、周环比、日环比、文章维度收益明细等。是公众号流量变现的核心数据源。

## 核心字段

| 字段 | 类型 | 业务名 | 值域 |
|---|---|---|---|
| account_id | varchar(32) | 账号ID | |
| author_id | varchar(255) | 公众号平台标识 | gh_xxx |
| user_id | int(11) | 用户ID | |
| income_time | datetime | 收益日期 | |
| income | decimal(10,2) | 收入金额 | 单位:元 |
| weixin_interface_json | text | 微信接口原始JSON | 含日环比/周环比/文章收益明细 |

## 常见查询场景
- 某公众号累计收益：`SELECT SUM(income) WHERE author_id = ?`
- 近30天收益趋势：`SELECT income_time, income WHERE income_time >= DATE_SUB(NOW(), INTERVAL 30 DAY)`

<!-- machine-generated end -->
