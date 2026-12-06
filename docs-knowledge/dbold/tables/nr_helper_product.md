# nr_helper_product

> 角色: dim | 行数: 300 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
电商选品商品表，存储来自电商平台（如抖音精选联盟）的可推广商品信息，包含商品价格、佣金比例、近30天销量/销售额、好评率、带货人数、销量趋势等。用于用户选品带货决策。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 主键ID | — | ✗ | 300 |
| product_promotion_id | varchar(32) | 推广ID | — | ✗ | prom_xxx |
| promotion_url | varchar(255) | 推广链接 | — | ✗ | https://... |
| is_off_the_shelf | tinyint | 是否下架 | — | ✗ | 0 |
| product_id | varchar(32) | 商品ID | — | ✗ | prod_xxx |
| product_name | varchar(255) | 商品名称 | — | ✗ | XX美白面膜 |
| product_img | varchar(255) | 商品图片 | — | ✗ | https://... |
| images | json | 轮播图 | — | ✗ | [...] |
| product_price | int | 商品价格(分) | 实际价÷100 | ✓ | 9900 |
| commission_rate | decimal(6,2) | 佣金比例(%) | 委托佣金 | ✓ | 20.00 |
| common_commission_rate | decimal(6,2) | 常规佣金比例(%) | — | ✓ | 15.00 |
| sales_count | int | 总销售量 | — | ✓ | 50000 |
| stock_num | int | 库存 | — | ✓ | 1000 |
| comment_good_ratio | decimal(5,2) | 好评率(%) | — | ✓ | 98.50 |
| bring_account_num | int | 带货人数 | — | ✓ | 200 |
| sales_amount30d | bigint | 近30天销售额(分) | ÷100 | ✓ | 50000000 |
| sales_count30d | int | 近30天销售量 | — | ✓ | 5000 |
| promotion_calculate30d_json | json | 近30天推广数据 | — | ✗ | {...} |
| sales_trend_json | json | 销量趋势 | — | ✗ | [...] |
| service_rate | decimal(6,2) | 服务费率(%) | — | ✓ | 5.00 |
| commission_effect_start_time | date | 推广开始时间 | — | ✗ | 2025-06-01 |
| commission_effect_end_time | date | 推广结束时间 | — | ✗ | 2025-12-31 |
| material_link | text | 素材链接 | — | ✗ | https://... |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-15 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| — | — | 独立维度表，无直接外键 |

## 常见查询场景
- 高佣金热销商品：`SELECT product_name, commission_rate, sales_count30d FROM nr_helper_product WHERE is_off_the_shelf=0 ORDER BY sales_count30d DESC LIMIT 100`
- 某商品趋势：`SELECT product_name, sales_trend_json FROM nr_helper_product WHERE product_id=?`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
