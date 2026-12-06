# nr_helper_clip_task

> **角色**: fact | **行数**: 3,587 (M) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

批量智能混剪任务表。记录用户发起的视频混剪任务，包含输入素材配置、剪辑参数、阿里云Job ID、任务状态及生成结果。每行代表一次混剪任务。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1 |
| task_id | VARCHAR(32) | 任务ID | ✗ | e95fa0e46b9b… |
| parent_uuid | CHAR(32) | 团队UUID | ✗ | 07848af7e458… |
| user_id | INT(11) | 用户ID | ✓ | 27 |
| task_name | VARCHAR(64) | 任务名 | ✗ | 测试 |
| title | VARCHAR(64) | 标题 | ✗ | — |
| input_config | TEXT | 输入配置(JSON) | ✗ | {MediaGroupArray:[…]} |
| editing_config | TEXT | 剪辑配置(JSON) | ✗ | {} |
| output_config | TEXT | 输出配置(JSON) | ✗ | {Count:2, Height:1920…} |
| job_id | VARCHAR(32) | 阿里云作业ID | ✗ | db196c6b86b1… |
| status | INT(11) | 任务状态 | ✓ | 0初始/1进行中/2成功/3失败/4完结 |
| output_count | INT(4) | 生成数量 | ✓ | 2 |
| suc_count | INT(11) | 成功数量 | ✓ | 2 |
| end_time | DATETIME | 完结时间 | ✗ | 2024-03-04 |
| all_time | INT(11) | 总耗时(秒) | ✓ | — |
| consume_aliyun_all_time | INT(11) | 消耗阿里云时长(秒) | ✓ | — |
| task_type | TINYINT(1) | 任务类型 | ✓ | 0(预览)/1(正式) |
| cover_url | VARCHAR(255) | 封面图URL | ✗ | — |
| create_time | DATETIME | 创建时间 | ✗ | 2024-03-04 |
| update_time | DATETIME | 更新时间 | ✗ | 2024-03-04 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_user | user_id | id | LEFT | 任务→用户 N:1 |
| nr_helper_team_info | parent_uuid | uuid | LEFT | 任务→团队 N:1 |

## 常见查询场景

1. **混剪任务统计**: `SELECT status, COUNT(*) FROM nr_helper_clip_task GROUP BY status;`
2. **用户混剪用量**: `SELECT user_id, SUM(consume_aliyun_all_time) FROM nr_helper_clip_task WHERE status=4 GROUP BY user_id;`

<!-- machine-generated end -->

## 人工备注

（无）
