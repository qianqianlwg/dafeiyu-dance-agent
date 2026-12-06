# nr_helper_agent_task

> 角色: fact | 行数: 1,573 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
AI Agent任务表，记录用户发起的AI搜索/新媒体/搜索引擎任务的执行详情，包括使用的模型、提示词内容、Token消耗（输入/输出/缓存）、预估费用、积分消耗等。是AI Agent功能的审计和成本追踪核心表。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | int unsigned | 主键ID | — | ✗ | 1574 |
| task_id | varchar(32) | 任务唯一标识 | — | ✗ | task_xxx |
| user_id | int | 用户ID | — | ✗ | 12345 |
| parent_uuid | varchar(64) | 团队UUID | — | ✗ | team_xxx |
| task_type | int | 任务类型 | 1搜索/2新媒体/3搜索引擎 | ✗ | 1 |
| model | varchar(64) | 使用的模型 | — | ✗ | gpt-4 |
| content | text | 提示词/搜索内容 | — | ✗ | 分析抖音美妆趋势 |
| platform_ids | varchar(512) | 平台ID列表 | — | ✗ | 1,2,3 |
| search_engines | varchar(512) | 搜索引擎列表 | — | ✗ | google,bing |
| status | int | 任务状态 | 0进行中/1完成/2失败/3取消 | ✗ | 1 |
| end_time | datetime | 任务完结时间 | — | ✗ | 2025-07-16 10:30 |
| response_content | longtext | 完整响应内容 | — | ✗ | {...} |
| total_input_tokens | int | 输入Token数 | — | ✓ | 1500 |
| total_output_tokens | int | 输出Token数 | — | ✓ | 800 |
| total_cache_creation_tokens | int | 缓存创建Token数 | — | ✓ | 200 |
| total_cache_read_tokens | int | 缓存读取Token数 | — | ✓ | 100 |
| estimated_price | decimal(10,8) | 预估金额(元) | — | ✓ | 0.01500000 |
| points | int | 消耗点数 | — | ✓ | 5 |
| api_call_count | int | API调用次数 | — | ✓ | 3 |
| error_message | text | 错误信息 | — | ✗ | NULL |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-16 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user | user_id = id | LEFT |
| nr_helper_team_info | parent_uuid = uuid | LEFT |

## 常见查询场景
- Token消耗统计：`SELECT DATE(create_time), SUM(total_input_tokens), SUM(total_output_tokens), SUM(estimated_price) FROM nr_helper_agent_task GROUP BY 1`
- 用户任务历史：`SELECT task_type, status, estimated_price FROM nr_helper_agent_task WHERE user_id=? ORDER BY create_time DESC`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
