# 数据库知识库索引

> **数据库**: newrank_helper | **已收录**: 25 表 (nr_helper 模块) | **构建时间**: 2025-07-17

<!-- machine-generated start -->

## 表目录

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数级别 |
|------|------|------|----------|----------|----------|
| nr_helper_daily_statistics | fact | 小助手客户端每日核心运营指标汇总 | user_active_num, pay_intent_money, bind_account_num | statistical_time | S |
| nr_helper_user | dim | 小助手客户端用户主表 | vip_level, material_space_size, remaining_points | create_time | S |
| nr_helper_account | dim | 绑定平台账号主表 | platform, login_status, token | create_time | M |
| nr_helper_team_info | dim | 团队工作空间主表 | team_name, vip_level, creation_points | create_time | S |
| nr_helper_vip_info | config | VIP会员套餐配置表 | month_price, bind_account_num, *_auth | create_time | S |
| nr_helper_material | dim | 素材库主表 | type, url, file_size | create_time | M |
| nr_helper_publish_task | fact | 发布子任务表 | action, account_id, failure_reason | publish_time | M |
| nr_helper_user_vip_indent | fact | 用户VIP会员订单表 | price, pay_status, vip_pay_type | pay_time | S |
| nr_helper_team_bind_relation | relation | 团队用户绑定关系表 | status, team_role | create_time | S |
| nr_helper_account_statistics | fact | 账号数据统计表 | fans_num, play_count, like_count | create_time | M |
| nr_helper_vip_daily_statistics | fact | VIP会员每日统计表 | active_team_num, publish_success_rate | statistical_time | S |
| nr_helper_template | dim | 批量智能剪辑模板表（空表） | template_category, use_count | create_time | S(0) |
| nr_helper_img | dim | 图库表 | img_url, group_uuid | create_time | S |
| nr_helper_product | dim | 电商选品商品表 | product_name, commission_rate, sales_count30d | create_time | S |
| nr_helper_active_team_daily_statistics | fact | 活跃团队每日统计表 | team_active_num, publish_success_rate | statistical_time | S |
| nr_helper_agent_task | fact | AI Agent任务表 | task_type, model, total_input_tokens | create_time | M |
| nr_helper_clip_task | fact | 批量智能混剪任务表 | status, output_count, consume_aliyun_all_time | create_time | M |
| nr_helper_rpa_task | fact | RPA自动化执行任务表 | ability_id, status, account_id | create_time | S |
| nr_helper_colonel | dim | 团长信息表 | name, talent_count, state | create_time | S |
| nr_helper_user_statistics | dim | 用户扩展统计表 | last_thirty_days_province, last_version | create_time | M |
| nr_helper_material_tag | dim | 素材标签字典表 | tag_name, tag_type | create_time | M |
| nr_helper_material_tag_relation | relation | 素材标签多对多关联表 | uuid, tag_id | create_time | M |
| nr_helper_account_works | fact | 账号作品数据表 | play_count, like_count, comment_count | publish_time | M |
| nr_helper_publish_record | fact | 发布主任务表 | publish_status, content_type, publish_account_num | create_time | M |
| nr_helper_points_log | fact | 积分变动日志表 | change_points, source, memo | create_time | S |

## 模块速览

| 模块 | 表数 | fact | dim | config | relation |
|------|------|------|-----|--------|----------|
| nr_helper | 25 | 11 | 10 | 1 | 2 |

## 关联拓扑（核心）

```
nr_helper_vip_info ──1:N──▶ nr_helper_user ──1:N──▶ nr_helper_user_vip_indent
                             │
                             │ 1:N (user_id)
                             ▼
                      nr_helper_account ──1:1──▶ nr_helper_account_statistics
                             │
                             │ 1:N (account_id)
                             ▼
                      nr_helper_account_works

nr_helper_team_info ──1:N──▶ nr_helper_team_bind_relation ──N:1──▶ nr_helper_user

nr_helper_material ──1:N──▶ nr_helper_material_tag_relation ──N:1──▶ nr_helper_material_tag

nr_helper_publish_record ──1:N──▶ nr_helper_publish_task
```

<!-- machine-generated end -->
