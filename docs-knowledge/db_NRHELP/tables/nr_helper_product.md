# nr_helper_product

> **角色**: dim | **行数**: 360 (S) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

电商选品商品表。存储从抖音精选联盟同步的商品信息，包括商品名称、价格（分）、佣金率、30天销量/销售额、好评率、带货达人等。每行代表一个推广商品。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| product_promotion_id | VARCHAR(32) | 推广ID | ✗ | 364889787655… |
| product_id | VARCHAR(32) | 商品ID | ✗ | 363038804493… |
| product_name | VARCHAR(255) | 商品名称 | ✗ | 美尔雅扫把… |
| product_img | VARCHAR(255) | 商品图片 | ✗ | https://lf26-cm… |
| product_price | INT(11) | 商品价格(分) | ✓ | 2990 |
| commission_rate | DECIMAL(6,2) | 委托佣金比例 | ✓ | 20.00 |
| common_commission_rate | DECIMAL(6,2) | 常规佣金比例 | ✓ | 19.00 |
| sales_count | INT(11) | 总销量 | ✓ | 6918 |
| sales_amount30d | BIGINT(20) | 近30天销售额(分) | ✓ | 1691473 |
| sales_count30d | INT(11) | 近30天销量 | ✓ | 690 |
| comment_good_ratio | DECIMAL(5,2) | 好评率 | ✓ | 88.93 |
| bring_account_num | INT(11) | 带货人数 | ✓ | 245 |
| service_rate | DECIMAL(6,2) | 服务费率 | ✓ | 2.00 |
| is_off_the_shelf | TINYINT(1) | 是否下架 | ✓ | 0 |
| create_time | DATETIME | 创建时间 | ✗ | 2024-10-16 |
| update_time | DATETIME | 更新时间 | ✗ | 2024-10-22 |

## 常见查询场景

1. **高佣金商品**: `SELECT product_name, commission_rate, sales_count30d FROM nr_helper_product ORDER BY commission_rate DESC LIMIT 20;`
2. **爆款商品**: `SELECT product_name, sales_amount30d/100 AS amount_yuan FROM nr_helper_product ORDER BY sales_amount30d DESC LIMIT 10;`

<!-- machine-generated end -->

## 人工备注

（无）
