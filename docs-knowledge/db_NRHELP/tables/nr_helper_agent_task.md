# nr_helper_agent_task

> **角色**: fact | **行数**: 1,113 (M) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

AI Agent 任务表。记录用户发起的 AI 搜索/新媒体/搜索引擎任务，包含使用的模型、提示词、Token 消耗、预估价格及响应内容。每行代表一次 AI 对话任务。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | INT(11) | 主键ID | ✓ | 1 |
| task_id | VARCHAR(32) | 任务唯一标识 | ✗ | 0c87824850fc… |
| user_id | INT(11) | 用户ID | ✓ | 999999 |
| parent_uuid | VARCHAR(64) | 团队UUID | ✗ | test-parent-uuid-999 |
| task_type | INT(2) | 任务类型 | ✓ | 1(AI搜索)/2(新媒体)/3(搜索引擎) |
| model | VARCHAR(64) | 模型 | ✗ | claude-3-opus |
| content | TEXT | 提示词/搜索内容 | ✗ | 完整参数测试 |
| status | INT(2) | 状态 | ✓ | 0进行中/1完成/2失败/3取消 |
| end_time | DATETIME | 完结时间 | ✗ | 2026-04-02 |
| response_content | LONGTEXT | 响应内容 | ✗ | AI返回的响应内容 |
| total_input_tokens | INT(11) | 输入Token | ✓ | 100 |
| total_output_tokens | INT(11) | 输出Token | ✓ | 200 |
| estimated_price | DECIMAL(10,8) | 预估金额 | ✓ | — |
| points | INT(11) | 消耗点数 | ✓ | — |
| create_time | DATETIME | 创建时间 | ✗ | 2026-04-02 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_user | user_id | id | LEFT |
| nr_helper_team_info | parent_uuid | uuid | LEFT |

## 常见查询场景

1. **Token消耗统计**: `SELECT user_id, SUM(total_input_tokens), SUM(total_output_tokens) FROM nr_helper_agent_task WHERE status=1 GROUP BY user_id;`
2. **任务类型分布**: `SELECT task_type, COUNT(*) FROM nr_helper_agent_task GROUP BY task_type;`

<!-- machine-generated end -->

## 人工备注

（无）
