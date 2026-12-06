# nr_helper_user_vip_indent

> 角色: fact | 行数: 19,926 | 时间字段: pay_time, create_time

## 业务含义
会员订单表。记录用户购买VIP套餐的完整支付流程：选择套餐(vip_uuid)→生成订单(indent_num)→支付(type:支付宝扫码/微信JSAPI/线下等)→状态流转(支付中→成功/失败)→退款。支持优惠码(activity_code)和积分抵扣(consume_points)。是VIP收入分析的核心数据源。

## 核心字段

| 字段 | 类型 | 业务名 | 值域 |
|---|---|---|---|
| uuid | varchar(32) | 订单UUID | |
| helper_user_id | int(11) | 购买用户ID | |
| parent_uuid | char(32) | 团队UUID | |
| vip_uuid | varchar(32) | VIP套餐UUID | 关联 nr_helper_vip_info |
| activity_code | varchar(32) | 优惠码 | 关联 nr_helper_activity_code |
| consume_points | int(11) | 积分抵扣 | |
| name | varchar(16) | 会员名称 | |
| price | decimal(10,2) | 支付金额 | |
| type | tinyint(4) | 支付方式 | 0:支付宝扫码 2:微信JSAPI 4:线下支付宝 5:线下银行卡 6:微信Native |
| indent_num | char(32) | 订单号 | |
| pay_status | tinyint(4) | 支付状态 | 0:支付中 1:成功 2:失败 |
| pay_time | datetime | 支付时间 | |
| vip_pay_type | tinyint(4) | 购买时长类型 | 0:月 1:半年 2:年 |
| refund_money | decimal(10,2) | 退款金额 | |
| refund_time | datetime | 退款时间 | |
| source | tinyint(4) | 来源渠道 | |
| reply_comment_num | int(11) | 包含的评论回复条数 | |

## 关联关系

| 目标表 | 关联字段 |
|---|---|
| nr_helper_user | helper_user_id = id |
| nr_helper_vip_info | vip_uuid = uuid |
| nr_helper_activity_code | activity_code = activity_code |

<!-- machine-generated end -->
