# nr_helper_rpa_task

> 角色: fact | 行数: 24,297 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
RPA自动化执行任务表，记录通过RPA能力投递到客户端的自动化任务生命周期：任务创建→投递→执行→完结。支持按账号和设备维度执行脚本，用于自动化发布、数据采集等场景。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint | 主键ID | — | ✗ | 24294 |
| task_id | varchar(32) | 任务ID | — | ✗ | task_xxx |
| ability_id | varchar(16) | 能力ID | — | ✗ | ab_001 |
| source | varchar(32) | 业务来源 | — | ✗ | publish |
| script_content | text | 执行脚本内容 | — | ✗ | {...} |
| account_id | varchar(32) | 执行账号ID | — | ✗ | acc_xxx |
| device_id | varchar(32) | 执行设备ID | — | ✗ | dev_xxx |
| status | int | 任务状态 | -10失败/0初始化/-2无账号/-1无设备/1已投递/2进行中/10成功 | ✗ | 10 |
| remark | varchar(128) | 任务备注 | 失败原因等 | ✗ | 网络超时 |
| callback_url | varchar(1024) | 回调地址 | — | ✗ | https://... |
| assign_time | datetime | 投递客户端时间 | — | ✗ | 2025-07-16 09:00 |
| execute_time | datetime | 执行时间 | — | ✗ | 2025-07-16 09:05 |
| end_time | datetime | 完结时间 | — | ✗ | 2025-07-16 09:30 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-16 08:55 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 09:30 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_account | account_id = account_id | LEFT |

## 常见查询场景
- RPA任务成功率：`SELECT DATE(create_time), SUM(CASE WHEN status=10 THEN 1 ELSE 0 END)/COUNT(*) FROM nr_helper_rpa_task GROUP BY 1`
- 某账号RPA任务历史：`SELECT * FROM nr_helper_rpa_task WHERE account_id=? ORDER BY create_time DESC`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
