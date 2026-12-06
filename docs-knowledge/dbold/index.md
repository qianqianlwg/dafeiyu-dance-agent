# nr_helper 数据库知识库索引（完整版 · 上）

> 数据库: nr_helper（新榜小豆芽/小助手客户端） | 总表数: 129 | 构建时间: 2025-07-11

<!-- machine-generated start -->

## 表目录（全部129张 · 第1/2部分：用户→剪辑）

### 一、用户与会员 (12张)

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_user | dim | 用户主表：基本信息、会员等级、资源配额、积分 | uuid, nr_id, nick_name, vip_level, vip_end_time | create_time | L |
| nr_helper_user_statistics | dim | 用户IP地域、客户端版本、最近使用时间 | last_thirty_days_ip, last_version, last_use_time | last_thirty_days_update_time | L |
| nr_helper_user_vip_indent | fact | VIP订单：支付类型(支付宝/微信/线下)、状态流转、退款 | uuid, vip_uuid, price, pay_status, indent_num, vip_pay_type | pay_time, create_time | M |
| nr_helper_user_resource_package_indent | fact | 资源包订单：购买评论回复次数等资源包 | uuid, resource_package_uuid, price, pay_status | pay_time, create_time | S |
| nr_helper_user_share_account_log | fact | 账号分享记录：生成分享码供其他用户绑定账号 | share_code, user_id, share_status, share_end_time | create_time | M |
| nr_helper_user_share_account_account_relation | relation | 分享码→账号绑定关系 | share_code, bind_user_id, account_id, bind_status | create_time | M |
| nr_helper_user_link_track | fact | 用户链路追踪：落地页→下载→安装→注册登录 | link_uuid, source, down_time, install_time, register_login_time | review_time, create_time | L |
| nr_helper_user_feedback_info | dim | 用户反馈：支持管理员回复和查看状态 | user_id, feedback_info, reply_status, reply_text | create_time, reply_time | S |
| nr_helper_user_script | dim | 用户话术库：常用发布文案模板 | user_id, script | create_time | S |
| nr_helper_user_ai_customer | fact | AI客服对话：用户提问→AI回复→评价 | uuid, user_id, question, ai_reply, evaluate | create_time | M |
| nr_helper_activity_code | config | 优惠活动码：用于会员购买折扣 | activity_code, price, status, type | activity_start_time | S |
| nr_helper_create_free_vip_code_log | fact | 免费会员兑换码批量生成记录 | uuid, vip_uuid, count, codes, code_detail_uuid | create_time, expire_time | S |

### 二、团队 (3张)

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_team_info | dim | 团队/工作空间：创建解散、会员配额、资源限制 | uuid, code, team_name, vip_level, team_user_num | create_time, vip_end_time | L |
| nr_helper_team_bind_relation | relation | 团队成员关系：加入退出、角色(创建者/管理员/成员) | parent_uuid, user_id, status, team_role | create_time, audit_time | L |
| nr_helper_active_team_daily_statistics | fact | 团队日统计：日活人数、发布成功率、发布条数 | statistical_time, team_code, team_active_num | statistical_time | L |

### 三、账号绑定 (10张)

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_account | dim | 账号主表：多平台(20+)登录凭证、昵称、头像 | account_id, name, platform, login_status, token, cookie | create_time, last_login_time | L |
| nr_helper_account_bind_relation | relation | 用户↔账号绑定：扫码/口令/企业授权、置顶、解绑 | user_id, account_id, bind_status, type, bind_code | bind_time, create_time | L |
| nr_helper_account_list | dim | 账号列表分组：按列表组织账号的显示排序 | list_uuid, list_name, user_id, list_order | create_time | L |
| nr_helper_account_group | dim | 账号编组：自定义分组名和包含账号 | group_id, group_name, user_id | create_time | M |
| nr_helper_account_group_relation | relation | 账号↔分组多对多关联 | group_id, account_id | create_time | L |
| nr_helper_account_extra_token | dim | 账号额外Cookie：抖音/小红书等平台补充凭证 | account_id (UK), extra_cookie | create_time | S |
| nr_helper_account_web_login_record | fact | Web端扫码登录：二维码→扫码→验证→登录全流程 | uuid, user_id, platform, status, qr_code_img | create_time, qr_scan_time | S |
| nr_helper_guest_user | dim | 游客用户：设备标识→游客ID映射 | device_id, guest_id | create_time | L |
| nr_helper_guest_account | dim | 游客绑定账号：游客身份登录的平台账号 | guest_id, account_id, platform, login_status | create_time | M |
| nr_helper_guest_user_relation | relation | 游客↔登录用户绑定关系 | guest_id, user_id, type | create_time | M |

### 四、平台与环境 (8张)

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_account_platform | config | 发布平台配置：支持的内容类型、排序、状态 | name, platform_type, article_flag, video_flag, status | create_time | S |
| nr_helper_account_platform_tmp | config | 平台配置临时表 | name, platform_type, status, display_index | create_time | S |
| nr_helper_wait_online_platform | config | 待上线平台：含投票排序 | name, logo, platform_type, online_status, order_score | create_time | S |
| nr_helper_user_wait_online_platform_vote | fact | 用户平台投票 | user_id, wait_online_platform_id | create_time | M |
| nr_helper_user_wait_online_platform_intention | fact | 用户平台上线意向提交 | user_id, wait_online_platform_name | create_time | S |
| nr_helper_environment | dim | 指纹浏览器环境：代理配置、Canvas/WebGL指纹 | environment_uuid, proxy_config, base_fingerprint | create_time, last_start_time | M |
| nr_helper_proxy | dim | IP代理配置：http/https/socks5，自有/云端 | uuid, proxy_host, proxy_port, source | create_time | M |
| nr_helper_ip_data | dim | IP归属地数据库：国家/省/市/经纬度 | ip (UK), country, province, city, lng, lat | create_time | L |

### 五、内容发布 (5张)

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_publish_record | fact | 发布主任务：一次批量发布的汇总 | publish_id, author_id, content_type, publish_status | create_time, publish_start_time | L |
| nr_helper_publish_task | fact | 发布子任务：每账号每次发布一条明细 | publish_id, task_id, account_id, action, publish_way | publish_time, create_time | L |
| nr_helper_rpa_publish_record | fact | RPA发布主任务：成功/失败账号数统计 | publish_id, author_id, success_account_num, failed_account_num | create_time, start_time | M |
| nr_helper_rpa_publish_task | fact | RPA发布子任务：含参数填充和步骤追踪 | task_id, account_id, param_fill_status, final_step | publish_time, create_time | M |
| nr_helper_mini_program_publish_args | fact | 小程序发布参数传递 | uuid, publish_nr_id, publish_args, task_event | create_time | M |

### 六、作品数据 (5张)

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_account_new_works | fact | 作品数据新版：多平台作品+播放/点赞/评论/收藏/转发 | work_id, author_id, platform, play_count, like_count | publish_time, data_update_time | XL |
| nr_helper_account_works | fact | 作品数据：按账号维度，含OSS转存封面 | work_id, account_id, play_count, oss_cover | publish_time, create_time | L |
| nr_helper_account_statistics | fact | 账号统计汇总：粉丝数、作品数、总互动量、画像/趋势JSON | account_id, fans_num, play_count, account_portrait | fans_num_update_time | L |
| nr_helper_account_works_export_task | fact | 作品导出任务：按时间段导出CSV/Excel | task_id, export_type, task_status, data_url | create_time | M |
| nr_helper_account_works_export_task_account_relation | relation | 导出任务包含的账号列表 | task_id, account_id, export_type, task_status | create_time | M |

### 七、抖音生态 (6张)

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_auth_douyin_account | dim | 抖音OAuth授权：access_token/refresh_token及过期 | open_id (UK), access_token, refresh_token, scope | access_token_expire | M |
| nr_helper_auth_douyin_refresh_token_log | fact | Token刷新日志：成功/失败及抖音接口响应 | open_id, status, type, open_douyin_resp | gmt_create, expire_time | M |
| nr_helper_auth_douyin_account_video | fact | 抖音授权视频：视频状态(公开/私密/审核中)+互动指标 | item_id_md5 (UK), open_id, video_status, digg_count | video_create_time, last_update_time | L |
| nr_helper_auth_douyin_account_video_comment | fact | 抖音评论：1级/2级评论层级+点赞数+置顶 | item_id_md5, comment_id (UK), parent_comment_id, content | comment_time, create_time | L |
| nr_helper_auth_account_user_relation | relation | 抖音open_id↔用户关系 | open_id, user_id, type, video_update_time | create_time | M |
| nr_helper_baiying_qr | fact | 百应/罗盘二维码扫码登录 | userid, uuid, qr, status, account_id | create_time, timeout | L |
| nr_helper_auth_doudian_account | dim | 抖店（电商）平台授权 | shop_id (UK), shop_name, access_token, status | access_time | S |

### 八、评论与消息 (8张)

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_comment_reply_record | fact | 评论回复：主动/策略/平台版三种方式，待发送→成功/失败 | uuid, open_id, comment_id, content, status, comment_type | comment_time, reply_time | M |
| nr_helper_comment_smart_reply_strategy | config | 智能回复策略：匹配规则+回复内容+延迟/定时 | fake_id, user_id, match_rule, keywords, reply_content, reply_rule | create_time | S |
| nr_helper_push_message_record | fact | 消息推送：消息体JSON、用途、已读状态 | uuid, receive_user_id, message_body, message_purpose, is_read | create_time | L |
| nr_helper_account_message_monitor | config | 私信监控任务：监控频率、微信通知、时间段 | task_id, user_id, monitor_frequency, wechat_message | create_time, last_monitor_time | S |
| nr_helper_message_monitor_account | fact | 监控账号明细：最新消息内容MD5、角标数、通知标记 | task_id, account_id, last_monitor_md5, need_notice | create_time, last_monitor_time | M |
| nr_helper_xhs_comment_analyze | fact | 小红书评论AI分析：逐条分析结果 | uuid, comment_id, task_uuid, comment_analyze_report | comment_time, analyze_time | M |
| nr_helper_xhs_comment_report | fact | 小红书评论分析报告：按作品聚合 | uuid, work_id, analyze_report, task_status | create_time, analyze_time | S |
| nr_helper_xhs_content_analyze | fact | 小红书内容分析：笔记级别分析报告 | uuid, note_id, report_content, status | create_time, finish_time | S |

### 九、素材与图库 (9张)

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_material | dim | 素材库主表：图片/视频/音频/文件夹，支持层级和锁定 | uuid, url, type, father_folder_id, lock_flag | create_time | L |
| nr_helper_material_tag | dim | 素材标签：用户自定义+系统标签 | tag_id, tag_name, tag_type | create_time | M |
| nr_helper_material_tag_relation | relation | 素材↔标签多对多关联 | uuid, tag_id | create_time | L |
| nr_helper_material_use_record | fact | 素材使用追踪：混剪/视频发布/文章发布/图片发布 | material_uuid, business_type, business_uuid | create_time | M |
| nr_helper_material_finished | dim | 悬赏任务成片素材：视频/图文，含发布数据 | product_id, material_type, title, available | create_time | M |
| nr_helper_material_piece | dim | 商品素材分镜：文本/分镜/图片片段 | product_id, piece_type, title, url | create_time | S |
| nr_helper_content_analyze_material | dim | AI内容分析产生的素材 | uuid, task_uuid, type, url, material_md5 | create_time | M |
| nr_helper_img | dim | 图库主表：用户上传图片按分组管理 | uuid, img_url, group_uuid, user_id | create_time | L |
| nr_helper_img_group | dim | 图库分组：分组名/图片数量/删除标记 | uuid, group_name, count, user_id | create_time | M |

### 十、剪辑与媒体资源 (8张)

| 表名 | 角色 | 描述 | 核心字段 | 时间字段 | 行数 |
|---|---|---|---|---|---|
| nr_helper_clip_task | fact | 混剪主任务：阿里云智能剪辑，输入/剪辑/输出配置 | task_id, job_id, status, output_count, suc_count | create_time, end_time | M |
| nr_helper_clip_subtask | fact | 混剪子任务：每个成片一条，含文件大小/时长/分辨率 | job_id, sub_job_id, media_url, status, file_size | create_time | L |
| nr_helper_cloud_edit_task | fact | 云剪辑任务：时间线/Template模式，VOD媒体ID | task_id, project_id, timeline, template_id, media_url | create_time, end_time | S |
| nr_helper_template | dim | 剪辑模板：公共/个人/团队模板，含使用次数 | template_id, user_id, name, config, template_category | create_time | S |
| nr_helper_effect_config | config | 混剪效果：转场(1)/滤镜(2)/特效(3) | effect_type, name, group_name, cover | create_time | S |
| nr_helper_voice_library | config | 智能语音库：女声/男声/童声，各音色voice_code | voice_code, voice_name, voice_type, audio_url | create_time | S |
| nr_helper_font_library | config | 字体资源库：显示名→程序key→字体文件URL | name, key, url | create_time | S |
| nr_helper_fancy_text | config | 花式文字(花字)：CSS样式→阿里花字参数映射 | css_style, style_params | create_time | S |
| nr_helper_media_resources | config | 媒体资源：贴纸(1)/背景音乐(2) | type, category, name, resource_url | — | S |
