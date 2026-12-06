# nr_helper_user_vip_indent

> **角色**: fact | **行数**: 413 (S) | **时间字段**: pay_time

<!-- machine-generated start -->

## 业务含义

用户VIP会员订单表。记录每一笔VIP购买订单，包括购买类型（月/半年/年）、支付金额、支付状态、优惠码抵扣、退款信息等。每行代表一笔VIP购买订单。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | INT(11) | 主键ID | ✓ | 8 |
| uuid | VARCHAR(32) | 订单UUID | ✗ | 79c31d4357a4… |
| helper_user_id | INT(11) | 用户ID | ✓ | 1 |
| parent_uuid | CHAR(32) | 团队UUID | ✗ | 5db909e2c0d… |
| vip_uuid | VARCHAR(32) | 会员UUID | ✗ | 5fcc0216b988… |
| activity_code | VARCHAR(32) | 优惠活动码 | ✗ | — |
| consume_points | INT(11) | 消耗积分数 | ✓ | 0 |
| name | VARCHAR(16) | 会员名称 | ✗ | 标准版 |
| price | DECIMAL(10,2) | 支付价格 | ✓ | 199.00 |
| indent_num | CHAR(32) | 订单号 | ✗ | 733B180804FC… |
| type | TINYINT(4) | 支付类型 | ✓ | 0(支付宝扫码) |
| pay_status | TINYINT(4) | 支付状态 | ✓ | 0支付中/1成功/2失败/3退款 |
| pay_time | DATETIME | 支付时间 | ✗ | 2023-10-31 11:23:35 |
| vip_pay_type | TINYINT(4) | 购买类型 | ✓ | 0月/1半年/2年 |
| refund_money | DECIMAL(10,2) | 退款金额 | ✓ | 0.00 |
| refund_time | DATETIME | 退款时间 | ✗ | — |
| create_time | DATETIME | 创建时间 | ✗ | 2023-10-31 |
| update_time | DATETIME | 更新时间 | ✗ | 2023-10-31 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_user | helper_user_id | id | LEFT | 订单→用户 N:1 |
| nr_helper_vip_info | vip_uuid | uuid | LEFT | 订单→VIP套餐 N:1 |
| nr_helper_team_info | parent_uuid | uuid | LEFT | 订单→团队 N:1 |

## 常见查询场景

1. **收入统计**: `SELECT name, SUM(price) FROM nr_helper_user_vip_indent WHERE pay_status=1 GROUP BY name;`
2. **用户首购查询**: `SELECT helper_user_id, MIN(pay_time) FROM nr_helper_user_vip_indent WHERE pay_status=1 GROUP BY helper_user_id;`
3. **退款订单**: `SELECT * FROM nr_helper_user_vip_indent WHERE pay_status=3 AND refund_time >= DATE_SUB(CURDATE(), INTERVAL 30 DAY);`

<!-- machine-generated end -->

## 人工备注

（无）
