# 表间关联关系 (ER)

> 数据库: nr_helper | 构建时间: 2025-07-11

<!-- machine-generated start -->

## 说明

所有关系基于字段名倒排索引 + 数据库索引定义推断，均为应用层逻辑关联（非数据库外键约束）。JOIN 类型标注为推荐方向。

---

## 一、用户与团队域

### 核心关系链

```
nr_helper_user (用户主表)
  │ id ← user_statistics.id (1:1)
  │ id → account_bind_relation.user_id (1:N)
  │ id → team_bind_relation.user_id (1:N)
  │ id → user_vip_indent.helper_user_id (1:N)
  │ id → points_log.user_id (1:N)
  │ id → creation_points_log.user_id (1:N)
  │ uuid → team_info.uuid (通过 parent_uuid)
  │ parent_uuid → team_info.uuid (归属团队)
  │ vip_uuid → vip_info.uuid (会员套餐)
  │ nr_id → team_bind_relation.nr_id
  └ main_user_id → 主站库用户ID (外部系统)

nr_helper_team_info (团队主表)
  │ uuid → team_bind_relation.parent_uuid (1:N)
  │ uuid → 各业务表.parent_uuid (1:N，几乎所有表)
  │ code → active_team_daily_statistics.team_code
  │ user_id → user.id (创建者)
  └ vip_uuid → vip_info.uuid

nr_helper_team_bind_relation (团队成员关系)
  │ parent_uuid → team_info.uuid
  │ user_id → user.id
  └ nr_id → user.nr_id

nr_helper_guest_user (游客)
  │ guest_id → guest_account.guest_id (1:N)
  └ guest_id → guest_user_relation.guest_id (1:N)

nr_helper_guest_user_relation (游客↔用户绑定)
  │ guest_id → guest_user.guest_id
  └ user_id → user.id

nr_helper_guest_account (游客账号)
  │ guest_id → guest_user.guest_id
  └ account_id → account.account_id
```

### 关联速查表

| 源表 | 源字段 | 目标表 | 目标字段 | 关系 |
|---|---|---|---|---|
| user_statistics | id | user | id | 1:1 |
| account_bind_relation | user_id | user | id | N:1 |
| account_bind_relation | account_id | account | account_id | N:1 |
| team_bind_relation | parent_uuid | team_info | uuid | N:1 |
| team_bind_relation | user_id | user | id | N:1 |
| guest_user_relation | guest_id | guest_user | guest_id | N:1 |
| guest_user_relation | user_id | user | id | N:1 |
| guest_account | guest_id | guest_user | guest_id | N:1 |
| guest_account | account_id | account | account_id | N:1 |

---

## 二、账号管理域

```
nr_helper_account (账号主表)
  │ account_id (UK) ← 多表外键
  │ user_id → user.id
  │ environment_uuid → environment.environment_uuid
  │ list_uuid → account_list.list_uuid
  │ parent_uuid → team_info.uuid
  └ author_id + platform 联合标识平台唯一账号

nr_helper_account_statistics (账号统计, 1:1)
  └ account_id = account.account_id

nr_helper_account_bind_relation (绑定关系, N:M)
  │ account_id → account.account_id
  │ user_id → user.id
  ├ authorize_user_id → user.id (授权人)
  └ environment_uuid → environment.environment_uuid

nr_helper_environment (指纹环境)
  │ environment_uuid → account.environment_uuid (1:N)
  │ environment_uuid → account_bind_relation.environment_uuid
  ├ proxy_config_id → proxy.uuid
  └ user_id → user.id

nr_helper_proxy (代理配置)
  │ uuid → environment.proxy_config_id
  └ user_id → user.id

nr_helper_account_list (账号列表)
  │ list_uuid → account.list_uuid (1:N)
  └ user_id → user.id

nr_helper_account_group + account_group_relation (账号分组)
  │ group_id → account_group_relation.group_id
  └ account_id → account.account_id

nr_helper_account_offline_record (掉线记录)
  └ account_id → account.account_id

nr_helper_account_extra_token (额外Cookie, 1:1)
  └ account_id = account.account_id

nr_helper_user_share_account_log + user_share_account_account_relation (账号分享)
  │ share_code → relation.share_code
  └ account_id → account.account_id
```

---

## 三、内容发布域

```
nr_helper_publish_record (发布主任务)
  │ publish_id (UK) → publish_task.publish_id (1:N)
  │ author_id → user.id
  └ parent_uuid → team_info.uuid

nr_helper_publish_task (发布子任务)
  │ publish_id → publish_record.publish_id (N:1)
  │ account_id → account.account_id
  └ create_id (作品ID)

nr_helper_rpa_publish_record (RPA发布主任务)
  │ publish_id (UK) → rpa_publish_task.publish_id (1:N)
  │ author_id → user.id
  └ parent_uuid → team_info.uuid

nr_helper_rpa_publish_task (RPA发布子任务)
  │ publish_id → rpa_publish_record.publish_id
  ├ task_id (UK)
  └ account_id → account.account_id

nr_helper_mini_program_publish_args (小程序发布参数)
  │ publish_nr_id → user.nr_id
  └ publish_bot_nr_id → 宿主机 nr_id

nr_helper_user_script (用户话术)
  └ user_id → user.id

nr_helper_xhs_task_order_relation (小红书任务订单)
  │ publish_id → publish_record.publish_id
  ├ task_id → publish_task.task_id
  └ order_id (订单号)
```

---

## 四、素材与资源域

```
nr_helper_material (素材主表)
  │ uuid → material_tag_relation.uuid (1:N)
  │ uuid → material_use_record.material_uuid (1:N)
  │ content_analyze_uuid → content_analyze_material.uuid
  ├ father_folder_id → 自关联 (文件夹层级)
  ├ user_id → user.id
  └ parent_uuid → team_info.uuid

nr_helper_material_tag (标签表)
  │ tag_id → material_tag_relation.tag_id (1:N)
  └ parent_uuid → team_info.uuid

nr_helper_material_tag_relation (素材↔标签, M:N)
  │ uuid → material.uuid
  └ tag_id → material_tag.tag_id

nr_helper_material_use_record (使用记录)
  │ material_uuid → material.uuid
  └ business_uuid → 各业务表 (混剪任务/发布任务等)

nr_helper_content_analyze_material (内容分析素材)
  │ uuid → material.content_analyze_uuid
  └ task_uuid → 分析任务

nr_helper_img (图库)
  │ group_uuid → img_group.uuid (N:1)
  └ parent_uuid → team_info.uuid

nr_helper_img_group (图库分组)
  └ parent_uuid → team_info.uuid

nr_helper_material_finished (成片素材)
  └ product_id → product.id

nr_helper_material_piece (素材分镜)
  └ product_id → product.id
```

---

## 五、剪辑任务域

```
nr_helper_clip_task (混剪主任务)
  │ job_id → clip_subtask.job_id (1:N)
  │ user_id → user.id
  └ parent_uuid → team_info.uuid

nr_helper_clip_subtask (混剪子任务)
  │ job_id → clip_task.job_id (N:1)
  ├ sub_job_id (UK)
  └ project_id (UK) → cloud_edit_task.project_id

nr_helper_cloud_edit_task (云剪辑任务)
  │ project_id → clip_subtask.project_id
  ├ template_id → template.template_id
  ├ user_id → user.id
  └ parent_uuid → team_info.uuid

nr_helper_template (剪辑模板)
  │ template_id → cloud_edit_task.template_id
  │ user_id → user.id
  └ parent_uuid → team_info.uuid
```

---

## 六、作品数据域

```
nr_helper_account_new_works (作品数据-新版, XL级)
  │ author_id + platform → account.author_id + platform
  └ work_id (平台唯一)

nr_helper_account_works (作品数据)
  │ account_id → account.account_id
  ├ user_id → user.id
  └ work_id + platform

nr_helper_account_works_export_task (导出任务)
  │ task_id → export_task_account_relation.task_id (1:N)
  └ user_id → user.id

nr_helper_account_works_export_task_account_relation (导出账号关系)
  │ task_id → export_task.task_id
  └ account_id → account.account_id
```

---

## 七、抖音生态域

```
nr_helper_auth_douyin_account (抖音授权)
  │ open_id (UK) → auth_douyin_account_video.open_id (1:N)
  └ open_id → auth_account_user_relation.open_id (1:N)

nr_helper_auth_douyin_account_video (抖音视频)
  │ open_id → auth_douyin_account.open_id
  │ item_id_md5 (UK) → auth_douyin_account_video_comment.item_id_md5 (1:N)
  └ 自含互动指标

nr_helper_auth_douyin_account_video_comment (抖音评论)
  │ item_id_md5 → auth_douyin_account_video.item_id_md5
  ├ comment_id (UK)
  └ parent_comment_id → 自关联 (评论层级)

nr_helper_auth_account_user_relation (授权用户关系)
  │ open_id → auth_douyin_account.open_id
  └ user_id → user.id

nr_helper_auth_douyin_refresh_token_log (Token刷新日志)
  └ open_id → auth_douyin_account.open_id

nr_helper_baiying_qr (百应/罗盘二维码)
  ├ userid → user.id (小豆芽uuid)
  └ account_id → account.account_id

nr_helper_auth_doudian_account (抖店授权)
  └ shop_id (UK)
```

---

## 八、消息与互动域

```
nr_helper_push_message_record (推送消息)
  ├ receive_user_id → user.id
  └ parent_uuid → team_info.uuid

nr_helper_comment_reply_record (评论回复)
  │ open_id → auth_douyin_account.open_id
  │ item_id_md5 → auth_douyin_account_video.item_id_md5
  ├ comment_id → auth_douyin_account_video_comment.comment_id
  └ reply_comment_id → auth_douyin_account_video_comment.comment_id

nr_helper_comment_smart_reply_strategy (智能回复策略)
  │ user_id → user.id
  └ open_id → auth_douyin_account.open_id

nr_helper_account_message_monitor (消息监控任务)
  │ task_id → message_monitor_account.task_id (1:N)
  └ user_id → user.id (UK with parent_uuid)

nr_helper_message_monitor_account (监控账号明细)
  │ task_id → account_message_monitor.task_id
  └ account_id → account.account_id
```

---

## 九、VIP与收入域

```
nr_helper_vip_info (VIP套餐配置)
  │ uuid → user.vip_uuid (1:N)
  │ uuid → team_info.vip_uuid (1:N)
  └ uuid → user_vip_indent.vip_uuid (1:N)

nr_helper_user_vip_indent (VIP订单)
  │ helper_user_id → user.id
  │ vip_uuid → vip_info.uuid
  └ activity_code → activity_code.activity_code

nr_helper_activity_code (优惠活动码)
  └ activity_code → user_vip_indent.activity_code

nr_helper_user_resource_package_indent (资源包订单)
  │ user_id → user.id
  └ resource_package_uuid → resource_package_info.uuid

nr_helper_resource_package_info (资源包配置)
  └ uuid → resource_package_indent.resource_package_uuid

nr_helper_weixin_account_income_log (公众号收益)
  │ account_id → account.account_id
  └ author_id → account.author_id

nr_helper_external_case (悬赏项目)
  │ fake_id (UK) → account_sign_up.fake_id (1:N)
  └ product_id → product.id

nr_helper_external_case_account_sign_up (悬赏报名)
  │ fake_id → external_case.fake_id
  │ account_id → account.account_id
  │ user_id → user.id
  ├ product_id → product.id
  └ material_id → material_finished.id

nr_helper_product (商品表)
  └ product_id + product_promotion_id (UK)

nr_helper_external_supplement_indent (百应补充订单)
  ├ uuid → account_sign_up.uuid
  └ user_id → user.id

nr_helper_colonel (团长)
  │ userid (UK) → user.id
  └ userid → colonel_relation.colonel_id (1:N)

nr_helper_colonel_relation (团长↔达人)
  │ colonel_id → colonel.userid
  └ user_id → user.id

nr_helper_colonel_order (团长订单)
  │ colonel_id → colonel.userid
  ├ user_id → user.id (达人)
  ├ fake_id → external_case.fake_id
  └ buyin_id → 百应ID

nr_helper_colonel_invite_code (团长邀请码)
  └ userid → colonel.userid

nr_helper_expand_user_info (代理商信息)
  └ user_id → user.id

nr_helper_expand_user_relation (代理商绑定关系)
  │ expand_user_id → expand_user_info.user_id
  └ user_id → user.id (被拓展用户)

nr_helper_expand_vip_indent_commission (代理分佣)
  │ expand_user_id → expand_user_info.user_id
  └ user_id → user.id
```

---

## 十、点数与积分域

```
nr_helper_creation_points_log (创作点数日志)
  │ user_id → user.id
  └ parent_uuid → team_info.uuid

nr_helper_points_log (积分日志)
  │ user_id → user.id
  └ parent_uuid → team_info.uuid

nr_helper_user_activity_task (活动任务定义)
  └ task_uuid (UK)

nr_helper_user_activity_task_log (活动任务完成记录)
  └ task_uuid → user_activity_task.task_uuid
```

---

## 十一、AI与分析域

```
nr_helper_xhs_edit_ai_session (小红书AI会话)
  └ user_id → user.id

nr_helper_xhs_comment_analyze (评论分析)
  ├ task_uuid → xhs_comment_report.uuid
  └ open_task_uuid → analyze_report.open_task_uuid

nr_helper_xhs_comment_report (评论分析报告)
  ├ work_id → account_new_works.work_id
  └ user_id → user.id

nr_helper_xhs_content_analyze (内容分析)
  ├ note_id → 小红书笔记ID
  └ user_id → user.id

nr_helper_analyze_report (分析报告任务)
  ├ user_id → user.id
  └ work_id → 作品ID

nr_helper_agent_task (Agent任务)
  │ user_id → user.id
  └ parent_uuid → team_info.uuid

nr_helper_agent_ai_create_video_task (AI视频生成)
  │ user_id → user.id
  └ parent_uuid → team_info.uuid

nr_helper_user_ai_customer (AI客服)
  └ user_id → user.id
```

---

## 十二、配置与系统域

```
nr_helper_account_platform + account_platform_tmp (平台配置)
  └ 独立配置表，通过 platform 字段关联

nr_helper_wait_online_platform (待上线平台)
  └ 独立配置表

nr_helper_user_wait_online_platform_vote (平台投票)
  ├ user_id → user.id
  └ wait_online_platform_id → wait_online_platform.id

nr_helper_user_wait_online_platform_intention (平台意向)
  └ user_id → user.id

nr_helper_version (客户端版本)
  └ version + type (UK