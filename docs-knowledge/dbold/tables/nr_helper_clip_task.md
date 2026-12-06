# nr_helper_clip_task

> 角色: fact | 行数: 28,798 | 时间字段: create_time, end_time

<!-- machine-generated start -->

## 业务含义
批量智能混剪任务表。记录用户通过阿里云智能剪辑服务发起的批量视频生成任务，包括输入素材配置、剪辑参数、输出规格、任务状态(初始化→进行中→成功/失败/完结)、生成数量、消耗阿里云时长等。

## 字段

| 字段 | 类型 | 业务名 | 可聚合 | 示例值 |
|---|---|---|---|---|
| task_id | varchar(32) | 业务方任务ID | ✗ | abb450effcf349868dd25a9c69e97d48 |
| task_name | varchar(64) | 任务名称 | ✗ | 混剪任务: 2024-05-16 |
| user_id | int(11) | 用户ID | ✓ | 2 |
| parent_uuid | char(32) | 团队UUID | ✗ | |
| input_config | text | 输入素材配置JSON | ✗ | {"MediaGroupArray":[...]} |
| editing_config | text | 剪辑配置JSON | ✗ | |
| output_config | text | 输出配置JSON | ✗ | {"Count":5, "Height":640, ...} |
| job_id | varchar(32) | 阿里云作业ID | ✗ | 3a1d124de923437783d387a7548290ca |
| status | int(11) | 任务状态 | ✓ | 0初始化 1进行中 2成功 3失败 4已完结 |
| output_count | int(4) | 生成数量上限 | ✓ | 5 |
| suc_count | int(11) | 成功生成数 | ✓ | 5 |
| end_time | datetime | 任务完结时间 | ✗ | |
| all_time | int(11) | 总耗时(秒) | ✓ | 30 |
| consume_aliyun_all_time | int(11) | 消耗阿里云时长(秒) | ✓ | |
| is_preview | tinyint(1) | 是否预览任务 | ✗ | 0成片/1预览 |
| task_type | tinyint(1) | 任务类型 | ✗ | 0预览/1正式 |
| cover_url | varchar(255) | 封面图URL | ✗ | |
| create_time | datetime | 创建时间 | ✗ | |
| update_time | datetime | 更新时间 | ✗ | |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_clip_subtask | job_id = job_id | LEFT (1:N) |
| nr_helper_user | user_id = id | LEFT |

## 常见查询场景
- 最近混剪任务：`ORDER BY create_time DESC LIMIT 20`
- 任务成功率：`SELECT status, COUNT(*) GROUP BY status`
- 用户混剪用量：`WHERE user_id = ? AND create_time > ?`

<!-- machine-generated end -->
