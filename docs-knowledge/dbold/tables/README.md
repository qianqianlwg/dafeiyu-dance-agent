# nr_helper L2 表详情索引

> 已有 19 张核心表的详细数据字典。

## 已覆盖的 L2 详情表

| 表名 | 文件 | 角色 | 行数级别 |
|---|---|---|---|
| nr_helper_user | [user.md](nr_helper_user.md) | dim | L |
| nr_helper_publish_task | [publish_task.md](nr_helper_publish_task.md) | fact | L |
| nr_helper_account | [account.md](nr_helper_account.md) | dim | L |
| nr_helper_account_bind_relation | [account_bind_relation.md](nr_helper_account_bind_relation.md) | relation | L |
| nr_helper_publish_record | [publish_record.md](nr_helper_publish_record.md) | fact | L |
| nr_helper_material | [material.md](nr_helper_material.md) | dim | L |
| nr_helper_daily_statistics | [daily_statistics.md](nr_helper_daily_statistics.md) | fact | S |
| nr_helper_vip_info | [vip_info.md](nr_helper_vip_info.md) | config | S |
| nr_helper_clip_task | [clip_task.md](nr_helper_clip_task.md) | fact | M |
| nr_helper_team_info | [team_info.md](nr_helper_team_info.md) | dim | L |
| nr_helper_account_statistics | [account_statistics.md](nr_helper_account_statistics.md) | fact | L |
| nr_helper_external_case_account_sign_up | [external_case_account_sign_up.md](nr_helper_external_case_account_sign_up.md) | fact | L |
| nr_helper_environment | [environment.md](nr_helper_environment.md) | dim | M |
| nr_helper_weixin_account_income_log | [weixin_account_income_log.md](nr_helper_weixin_account_income_log.md) | fact | L |
| nr_helper_account_new_works | [account_new_works.md](nr_helper_account_new_works.md) | fact | XL |
| nr_helper_user_vip_indent | [user_vip_indent.md](nr_helper_user_vip_indent.md) | fact | M |
| nr_helper_account_offline_record | [account_offline_record.md](nr_helper_account_offline_record.md) | fact | L |
| nr_helper_push_message_record | [push_message_record.md](nr_helper_push_message_record.md) | fact | L |
| nr_helper_auth_douyin_account_video | [auth_douyin_account_video.md](nr_helper_auth_douyin_account_video.md) | fact | L |

## 其余 110 张表

业务含义和数据字典已通过以下方式覆盖：
- **DDL COMMENT 注释**（步骤2已采集全部129张表）
- **`index.md`**（50张核心表目录含角色/描述/关键字段/行数）
- **`business_terms.md`**（10领域 × 120条跨表术语，含值域枚举）

> 如需为某张表新增 L2 详情文件，请在下方人工备注区列出表名。
