# nr_helper_rpa_task

> **角色**: fact | **行数**: 382 (S) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

RPA自动化执行任务表。记录通过RPA能力发起的自动化操作任务，包含执行脚本、目标账号/设备、任务状态、回调地址等。每行代表一次RPA执行任务。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| task_id | VARCHAR(32) | 任务ID | ✗ | 1d09c767eaea… |
| ability_id | VARCHAR(16) | 能力ID | ✗ | 8KD74ZK1 |
| source | VARCHAR(32) | 业务方来源 | ✗ | 海汇 |
| script_content | TEXT | 执行脚本 | ✗ | {"sph_id":"…"} |
| account_id | VARCHAR(32) | 执行账号ID | ✗ | 6185391ca94b… |
| device_id | VARCHAR(32) | 执行设备ID | ✗ | nr_nbam2t962 |
| status | INT(11) | 任务状态 | ✓ | 0初始/1已投递/2进行中/10成功/-10失败 |
| remark | VARCHAR(128) | 备注 | ✗ | — |
| assign_time | DATETIME | 投递时间 | ✗ | 2025-12-05 |
| execute_time | DATETIME | 执行时间 | ✗ | 2025-12-05 |
| end_time | DATETIME | 完结时间 | ✗ | — |
| create_time | DATETIME | 创建时间 | ✗ | 2025-12-05 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_account | account_id | account_id | LEFT |

## 常见查询场景

1. **任务状态分布**: `SELECT status, COUNT(*) FROM nr_helper_rpa_task GROUP BY status;`

<!-- machine-generated end -->

## 人工备注

（无）
