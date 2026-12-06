# 数据库知识库索引

> 数据库: nr_helper (新榜小助手/小豆芽) | 有效表数: 128 | 构建时间: 2026-03-28

<!-- machine-generated start -->

## 数据库概要

新榜小助手（小豆芽）是一个多平台社交媒体管理SaaS工具。核心实体链路：用户→团队→账号→作品；辅助：素材、发布任务、会员订单。

## 业务域分组

### 用户与会员 (16表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_user | dim | 用户主表（会员/配额/积分） | uuid, nr_id, vip_level, vip_end_time | create_time | L |
| nr_helper_user_statistics | dim | 用户IP地理/版本统计 | id, last_thirty_days_province, last_version | last_use_time | L |
| nr_helper_user_link_track | fact | 转化漏斗(下载→安装→注册) | link_uuid, source, down_time | review_time | L |
| nr_helper_user_ai_customer | fact | AI客服对话记录 | uuid, user_id, question, evaluate | create_time | M |
| nr_helper_user_vip_indent | fact | 会员购买订单 | uuid, helper_user_id, vip_uuid, price | pay_time | M |
| nr_helper_user_activity_task | config | 活动任务定义 | task_uuid, task_name, task_score | create_time | S |
| nr_helper_user_activity_task_log | fact | 活动任务完成日志 | - | - | - |
| nr_helper_user_script | dim | 用户脚本 | - | - | - |
| nr_helper_user_feedback_info | fact | 用户反馈 | - | - | - |
| nr_helper_user_resource_package_indent | fact | 资源包订单 | - | - | - |
| nr_helper_user_xhs_edit | dim | 小红书编辑器草稿 | uuid, user_id, title, body_text | create_time | M |
| nr_helper_user_xhs_edit_catalog | dim | 小红书目录 | - | - | - |
| nr_helper_user_wait_online_platform_vote | config | 平台投票 | - | - | - |
| nr_helper_user_wait_online_platform_intention | config | 平台意向 | - | - | - |
| nr_helper_user_share_account_log | fact | 分享日志 | - | - | - |
| nr_helper_user_share_account_account_relation | relation | 分享绑定 | share_code, account_id, bind_user_id | create_time | M |

### 团队 (6表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_team_info | dim | 团队空间(会员/配额) | uuid, team_name, vip_level, creation_points | create_time | L |
| nr_helper_team_bind_relation | relation | 成员绑定(角色/状态) | parent_uuid, user_id, status, team_role | audit_time | L |
| nr_helper_active_team_daily_statistics | fact | 团队日活跃统计 | statistical_time, team_code, team_active_num | statistical_time | L |
| nr_helper_expand_user_relation | relation | 推广关系 | - | - | - |
| nr_helper_expand_user_info | dim | 推广用户信息 | - | - | - |
| nr_helper_expand_vip_indent_commission | fact | 推广佣金 | - | - | - |

### 账号绑定 (12表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_account | dim | 核心账号主表 | account_id, name, platform, login_status | create_time | L |
| nr_helper_account_bind_relation | relation | 用户-账号绑定 | user_id, account_id, bind_status | bind_time | L |
| nr_helper_account_list | dim | 账号列表 | list_uuid, list_name, user_id | create_time | L |
| nr_helper_account_group | dim | 账号分组 | group_id, group_name, user_id | create_time | M |
| nr_helper_account_group_relation | relation | 账号-分组关联 | group_id, account_id | create_time | M |
| nr_helper_account_offline_record | fact | 掉线监测 | account_id, offline_time, interval_hour | offline_time | L |
| nr_helper_account_web_login_record | fact | 网页登录记录 | - | - | - |
| nr_helper_account_pull_record | fact | 数据拉取记录 | - | - | - |
| nr_helper_account_event_task | fact | 事件任务 | - | - | - |
| nr_helper_account_message_monitor | config | 消息监控 | - | - | - |
| nr_helper_account_extra_token | dim | 额外Token | - | - | - |
| nr_helper_message_monitor_account | dim | 私信监控 | - | - | - |

### 游客 (3表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_guest_user | dim | 游客用户 | device_id, guest_id | create_time | L |
| nr_helper_guest_account | dim | 游客绑定账号 | guest_id, account_id, author_id | create_time | M |
| nr_helper_guest_user_relation | relation | 游客-用户绑定 | guest_id, user_id | create_time | M |

### 账号与平台 (4表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_account_platform | dim | 平台字典 | id, name, platform_type | create_time | S |
| nr_helper_account_platform_tmp | dim | 平台临时表 | - | - | - |
| nr_helper_wait_online_platform | dim | 待上线平台 | - | - | - |
| nr_helper_wx_account | dim | 微信账号 | - | - | - |

### 内容发布 (5表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_publish_record | fact | 发布主任务 | publish_id, author_id, publish_status | create_time | L |
| nr_helper_publish_task | fact | 发布子任务(每账号) | publish_id, account_id, action | publish_time | L |
| nr_helper_rpa_publish_record | fact | RPA发布主任务 | publish_id, author_id, publish_status | create_time | M |
| nr_helper_rpa_publish_task | fact | RPA发布子任务 | task_id, account_id, publish_status | publish_time | M |
| nr_helper_mini_program_publish_args | config | 小程序发布参数 | - | - | - |

### 作品数据 (9表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_account_works | fact | 按账号作品数据 | work_id, account_id, play_count, like_count | publish_time | L |
| nr_helper_account_new_works | fact | 作品全量数据(最大表) | work_id, author_id, play_count, like_count | publish_time | XL |
| nr_helper_account_statistics | dim | 账号聚合统计 | account_id, fans_num, work_count, trend_data | fans_num_update_time | L |
| nr_helper_account_works_export_task | fact | 数据导出任务 | - | - | - |
| nr_helper_account_works_export_task_account_relation | fact | 导出-账号明细 | task_id, account_id, task_status | export_start_time | M |
| nr_helper_mini_program_opus_data_analysis | config | 小程序作品分析 | - | - | - |
| nr_helper_mini_program_account_data_analysis | config | 小程序账号分析 | - | - | - |
| nr_helper_mini_program_account_data_share | config | 数据分享 | - | - | - |
| nr_helper_mini_program_account_data_share_log | fact | 分享日志 | - | - | - |

### VIP与定价 (7表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_vip_info | config | 会员套餐定义(8行) | uuid, name, level, month_price | create_time | S |
| nr_helper_vip_daily_statistics | fact | 会员每日统计 | statistical_time, vip_uuid, team_num | statistical_time | S |
| nr_helper_agent_vip_code | dim | 代理商兑换码 | uuid, code, code_status | expire_time | M |
| nr_helper_agent_vip_version | config | 代理商版本 | - | - | - |
| nr_helper_agent_ai_create_video_price | config | AI视频定价 | - | - | - |
| nr_helper_create_free_vip_code_log | fact | 免费VIP码日志 | - | - | - |
| nr_helper_resource_package_info | config | 资源包定义 | - | - | - |

### 素材 (13表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_material | dim | 素材库(图片/视频/音乐/文件夹) | uuid, url, type, user_id, use_count | create_time | L |
| nr_helper_material_tag | dim | 标签字典 | tag_id, tag_name, tag_type | create_time | M |
| nr_helper_material_tag_relation | relation | 素材-标签关联 | uuid, tag_id | create_time | L |
| nr_helper_material_use_record | fact | 素材使用记录 | material_uuid, business_type, business_uuid | create_time | M |
| nr_helper_material_finished | dim | 成品素材 | - | - | - |
| nr_helper_material_piece | dim | 素材片段 | - | - | - |
| nr_helper_img | dim | 图库 | uuid, img_url, user_id | create_time | L |
| nr_helper_img_group | dim | 图库分组 | - | - | - |
| nr_helper_media_resources | dim | 媒体资源 | - | - | - |
| nr_helper_font_library | dim | 字体库 | - | - | - |
| nr_helper_voice_library | dim | 语音库 | - | - | - |
| nr_helper_template | dim | 模板库 | - | - | - |
| nr_helper_fancy_text | dim | 花字/特效文字 | - | - | - |

### 环境与代理 (3表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_environment | dim | 指纹浏览器环境 | environment_uuid, user_id, proxy_config | create_time | M |
| nr_helper_proxy | dim | 代理IP配置 | uuid, proxy_name, proxy_host, proxy_port | create_time | M |
| nr_helper_ip_data | dim | IP地理信息缓存 | ip, country, province, city | create_time | L |

### 剪辑任务 (5表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_clip_task | fact | 批量混剪任务 | task_id, user_id, status, output_count, job_id | create_time, end_time | M |
| nr_helper_clip_subtask | fact | 混剪子任务 | job_id, sub_job_id, status, media_url | create_time | L |
| nr_helper_cloud_edit_task | fact | 云剪辑任务 | - | - | - |
| nr_helper_agent_ai_create_video_task | fact | Agent AI视频创作 | - | - | - |
| nr_helper_agent_ai_create_video_template | config | AI视频模板 | - | - | - |

### 小红书编辑器 (9表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_xhs_edit_ai_session | fact | AI灵感对话 | user_id, session_id, ai_theme | create_time | M |
| nr_helper_xhs_edit_text_to_img_log | fact | 文生图记录 | user_id, keyword, ret_img | create_time | M |
| nr_helper_xhs_edit_model_info | config | AI模型配置 | - | - | - |
| nr_helper_xhs_edit_model | config | AI模型定义 | - | - | - |
| nr_helper_xhs_edit_config_update_audit | config | 配置变更审核 | - | - | - |
| nr_helper_xhs_comment_analyze | fact | 评论分析任务 | uuid, comment_id, task_uuid, task_status | comment_time | M |
| nr_helper_xhs_comment_report | fact | 评论分析报告 | - | - | - |
| nr_helper_xhs_content_analyze | fact | 内容分析 | - | - | - |
| nr_helper_xhs_task_order_relation | relation | 任务-订单关联 | publish_id, task_id, order_id | create_time | L |

### 收入 (4表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_weixin_account_income_log | fact | 微信流量主收益 | account_id, income, income_time | income_time | L |
| nr_helper_external_supplement_indent | fact | 外部项目补充订单 | - | - | - |
| nr_helper_external_case | dim | 外部项目定义 | - | - | - |
| nr_helper_external_case_account_sign_up | fact | 项目报名(奖励/佣金) | fake_id, account_id, price | create_time | L |

### 每日统计 (3表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_daily_statistics | fact | 平台每日运营指标 | statistical_time, user_active_num, down_num, publish_num, pay_intent_money | statistical_time | S |
| nr_helper_active_team_daily_statistics | fact | 团队每日活跃 | statistical_time, team_code, team_active_num | statistical_time | L |
| nr_helper_vip_daily_statistics | fact | 会员每日统计 | statistical_time, vip_uuid, team_num | statistical_time | S |

### 评论与互动 (4表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_comment_reply_record | fact | 评论回复记录 | uuid, comment_id, content, status | comment_time | M |
| nr_helper_comment_smart_reply_strategy | config | 智能回复策略 | - | - | - |
| nr_helper_push_message_record | fact | 推送消息记录 | receive_user_id, message_body, is_read | create_time | L |
| nr_helper_message_monitor_account | dim | 私信监控 | - | - | - |

### AI与分析 (5表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_agent_task | fact | AI Agent任务 | task_id, user_id, task_type, model, status | create_time, end_time | M |
| nr_helper_agent_skill_version | config | Agent技能版本 | - | - | - |
| nr_helper_analyze_report | fact | 分析报告任务 | uuid, report_type, task_status | create_time, finish_time | M |
| nr_helper_content_analyze_material | fact | 内容分析素材 | uuid, task_uuid, type, url | create_time | M |
| nr_helper_user_ai_customer | fact | AI客服 | uuid, user_id, question | create_time | M |

### 抖音授权 (4表)
| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_auth_douyin_account | dim | OAuth授权账号 | open_id, access_token, refresh_token | create_time, access_token_expire | M |
| nr_helper_auth_douyin_account_video | fact | 授权视频列表 | item_id_md5, open_id, play_count, digg_count | video_create_time | L |
| nr_helper_auth_douyin_account_video_comment | fact | 授权作品评论 | item_id_md5, comment_id, content, digg_count | comment_time | L |
| nr_helper_auth_douyin_refresh_token_log | fact | Token刷新记录 | open_id, status, type, expire_time | gmt_create | M |
| nr_helper_auth_doudian_account | dim | 抖店授权 | - | - | - |
| nr


系统中共收录了 70 个平台，其对应的平台编号（ID）如下：

1. 综合/全平台类 (All)
支持图文、视频等多种内容形式的主流平台。

ID	平台名称	状态
2	小红书	✅ 启用
3	抖音	✅ 启用
4	企鹅号	✅ 启用
5	头条号	✅ 启用
6	哔哩哔哩	✅ 启用
10	百家号	✅ 启用
12	知乎	✅ 启用
16	搜狐号	✅ 启用
19	易车号	✅ 启用
20	网易号	✅ 启用
2. 视频类 (Video)
以短视频或长视频为主的平台。

ID	平台名称	状态
7	快手	✅ 启用
8	微信视频号	✅ 启用
11	西瓜视频	✅ 启用
13	AcFun (A站)	✅ 启用
14	腾讯微视	✅ 启用
15	爱奇艺号	✅ 启用
17	搜狐视频	✅ 启用
55	腾讯视频	✅ 启用
3. 图文/文章类 (Article)
以文章发布为主的平台。

ID	平台名称	状态
1	微信公众号	✅ 启用
9	微博	✅ 启用
18	简书号	✅ 启用
21	大鱼号	✅ 启用
22	一点号	✅ 启用
41	懂车号	✅ 启用
4. 其他/垂直类 (Other)
包含电商、社区、音频、AI 工具及海外平台等。

ID	平台名称	状态	备注
23	雪球号	✅	财经
24	皮皮虾	✅	社区
25	豆瓣号	✅	社区
28	美柚号	✅	女性健康
30	住小帮	✅	家居
31	喜马拉雅	✅	音频
33	支付宝	✅	生活号
35	淘宝逛逛	✅	电商内容
36	拼多多	✅	电商
38	什么值得买	✅	导购
40	DOU+	✅	抖音推广
43	CSDN	✅	技术社区
44	闲鱼	✅	二手电商
45	美团	✅	本地生活
49	得物	✅	潮流电商
52	斗鱼	✅	直播
101	巨量星图	✅	抖音商单
103	小红书专业号	✅	商业后台
150	豆包	✅	AI 平台
153	DeepSeek	✅	AI 平台
154	Kimi	✅	AI 平台
201	TikTok	✅	海外短视频
202	自定义	✅	通用

说明：
platform_type 字段用于区分平台的内容属性（All=综合, Video=视频, Article=图文）。
数据来源于 nr_helper_account_platform 表