# nr_helper_external_case_account_sign_up

> 角色: fact | 行数: 338,636 | 时间字段: create_time, publish_reward_time, add_window_time

## 业务含义
悬赏任务/外部项目报名表。管理达人报名参与品牌通告/直发任务的完整流程：报名→打款→发布→提交链接→加入橱窗→分佣收益。是"百应任务市场"的核心业务表，涉及报名费、发布激励、商品分佣等变现逻辑。

## 核心字段

| 字段 | 类型 | 业务名 | 值域 |
|---|---|---|---|
| uuid | varchar(32) | 报名记录UUID | |
| fake_id | varchar(32) | 项目ID | 关联 nr_helper_external_case |
| account_id | varchar(32) | 报名账号ID | |
| user_id | int(11) | 用户ID | |
| price | decimal(10,2) | 报名金额 | |
| sign_status | tinyint(1) | 报名状态 | 0:初始化 1:已打款 |
| publish_status | int(11) | 发布状态 | 0:未发布 1:已发布 2:一键发布失败 3:已结束 |
| publish_way | int(11) | 发布方式 | 0:初始化 1:一键发布(PC) 2:自主提交 3:扫码发布 |
| publish_url | varchar(512) | 发布链接 | |
| publish_reward_money | decimal(10,2) | 发布奖励(元) | |
| publish_reward_time | datetime | 奖励发放时间 | |
| product_id | int(11) | 商品ID | 关联 nr_helper_product |
| commission_income | mediumtext | 分佣收益JSON | 单位:分 |
| add_window_status | int(11) | 加入橱窗状态 | 0:待加入 1:已加入 2:失败 |
| settle_type | int(11) | 参与类型 | 0:普通 1:报名 2:挂车 |
| flow_reward | int(11) | 投流激励(元) | |
| material_id | int(11) | 成片素材ID | 关联 nr_helper_material_finished |

## 关联关系

| 目标表 | 关联字段 |
|---|---|
| nr_helper_external_case | fake_id = fake_id |
| nr_helper_account | account_id = account_id |
| nr_helper_user | user_id = id |
| nr_helper_product | product_id = id |

<!-- machine-generated end -->
