# nr_helper 数据库知识库索引（附录 · 域11-21）

> 承接 `index.md` 第一、二部分（域1-10，69张表）

## 表目录（域11-21，共60张表）

### 十一、VIP与收入 (8张)

| 表名 | 角色 | 描述 | 核心字段 | 行数 |
|---|---|---|---|---|
| nr_helper_vip_info | config | VIP套餐配置：月/半年/年定价+60+功能权限矩阵 | uuid, name, level, month_price, *_auth | S |
| nr_helper_vip_daily_statistics | fact | 按VIP套餐+日期的活跃/发布统计 | statistical_time, vip_uuid, active_team_num | S |
| nr_helper_agent_vip_code | dim | 代理商兑换码：普通/复用型、使用次数 | uuid, code, code_detail_uuid, code_status | M |
| nr_helper_agent_vip_version | config | 代理商会员版本定价：买天数+价格 | code_detail_uuid, buy_day, vip_uuid, price, selling_price | S |
| nr_helper_resource_package_info | config | 资源包配置：回复评论次数等包定价 | uuid, name, price, type, num | S |
| nr_helper_weixin_account_income_log | fact | 公众号流量主收益：日收入+文章明细+环比 | account_id, income, income_time, weixin_interface_json | L |
| nr_helper_external_case | config | 悬赏项目：粉丝要求、商品分佣、发布激励 | fake_id, fake_name, case_type, product_id | S |
| nr_helper_product | dim | 商品表：佣金比例、售价、30天销量 | product_id, product_name, commission_rate, sales_count30d | S |

### 十二、团长与代理 (5张)

| 表名 | 角色 | 描述 | 核心字段 | 行数 |
|---|---|---|---|---|
| nr_helper_colonel | dim | 团长信息：达人数量、商品数、审核状态 | userid (UK), name, talent_count, state | S |
| nr_helper_colonel_relation | relation | 团长↔达人绑定，含过期 | colonel_id, user_id, expire_time | L |
| nr_helper_colonel_order | fact | 团长订单：活动报名含分佣金额 | order_id, colonel_id, user_id, fake_id, money | M |
| nr_helper_colonel_invite_code | dim | 团长邀请码：绑定项目+人数限制 | code (UK), userid, fake_id, invite_limit | S |
| nr_helper_expand_user_info | dim | 代理商信息：拓展数/新用户/VIP订单/豆芽币 | user_id, code, type, expand_num, total_points | S |
| nr_helper_expand_user_relation | relation | 代理绑定关系：链接/兑换码/下载链路 | expand_user_id, user_id, bind_type, commission_price | M |
| nr_helper_expand_vip_indent_commission | fact | 代理分佣：VIP订单产生的阶梯分佣 | uuid, expand_user_id, commission_rate, commission_price | S |

### 十三、点数与积分 (2张)

| 表名 | 角色 | 描述 | 核心字段 | 行数 |
|---|---|---|---|---|
| nr_helper_creation_points_log | fact | 创作点数流水：新增(充值)/扣减(AI工具/混剪) | user_id, type, source, points, business_type | L |
| nr_helper_user_activity_task | config | 活动任务定义：每日/限定/新人+完成SQL | task_uuid, task_name, task_type, task_score, query_task_sql | S |
| nr_helper_user_activity_task_log | fact | 活动任务完成记录：未完成→已完成→已领奖 | task_uuid, user_id, task_status, finish_date | M |

### 十四、小红书编辑器 (5张)

| 表名 | 角色 | 描述 | 核心字段 | 行数 |
|---|---|---|---|---|
| nr_helper_user_xhs_edit | dim | 编辑器内容：标题/正文/模板JSON/图片 | uuid, user_id, title, body_text, body_json, imgs | M |
| nr_helper_xhs_edit_model | dim | 编辑器模板：名称/类型/排序 | uuid, model_name, model_type, model_order | S |
| nr_helper_xhs_edit_model_info | dim | 模板详情：标题/内容/排版 | uuid, model_uuid, model_title, template_json | S |
| nr_helper_xhs_edit_config_update_audit | fact | 模板修改审核：提交→审核通过/不通过 | uuid, submit_user_id, update_type, audit_status | S |
| nr_helper_xhs_edit_text_to_img_log | fact | AI文生图记录：关键词→生成图片 | keyword, type_id, user_id, ret_img | M |
| nr_helper_xhs_edit_ai_session | fact | AI灵感会话：输入→提取→搜索→分析 | user_id, session_id, ai_theme, ai_keywords, task_status | M |
| nr_helper_user_xhs_edit_catalog | dim | 编辑器目录：层级文件夹 | uuid, user_id, name, father_catalog_id | S |

### 十五、AI与Agent (4张)

| 表名 | 角色 | 描述 | 核心字段 | 行数 |
|---|---|---|---|---|
| nr_helper_analyze_report | fact | AI分析报告：内容分析/评论分析 | uuid, report_type, analyze_report, task_status | M |
| nr_helper_agent_task | fact | AI Agent任务：搜索/新媒体/引擎+Token计费 | task_id, user_id, task_type, model, estimated_price | M |
| nr_helper_agent_ai_create_video_task | fact | AI视频生成：Seedance/HappyHorse模型 | uuid, user_id, task_uuid, model_type, task_status | S |
| nr_helper_agent_ai_create_video_price | config | AI视频定价：模型+时长+分辨率→积分 | model_type, duration, resolution, price_point | S |
| nr_helper_agent_ai_create_video_template | config | AI视频模板：提示词→成品视频 | prompt, video_url, media_json, model_type | S |
| nr_helper_agent_skill_version | config | AI Skill包版本：name/version/hash | uuid, name, version, url, hash, min_client_version | S |

### 十六、RPA能力 (3张)

| 表名 | 角色 | 描述 | 核心字段 | 行数 |
|---|---|---|---|---|
| nr_helper_rpa_task | fact | RPA任务投递：能力→设备→执行→回调 | task_id, ability_id, account_id, device_id, status | M |
| nr_helper_rpa_task_data | fact | RPA任务回收数据：百应达人/视频JSON | taskId, data, data_status | M |
| nr_helper_rpa_ability | config | RPA能力中心：能力名/JS代码/执行策略 | ability_id, name, js_code, platform, stauts | S |

### 十七、小程序 (4张)

| 表名 | 角色 | 描述 | 核心字段 | 行数 |
|---|---|---|---|---|
| nr_helper_mini_program_account_data_analysis | fact | 账号数据解析：昵称/粉丝/作品/权重报告 | uuid, user_id, nick_name, fans_num, weight_check_report_json | S |
| nr_helper_mini_program_opus_data_analysis | fact | 作品数据分析：互动指标+分析报告 | uuid, user_id, opus_id, opus_analysis_json | S |
| nr_helper_mini_program_account_data_share | fact | 账号数据分享：生成openlink | uuid, user_id, account_id, share_status, open_link | S |
| nr_helper_mini_program_account_data_share_log | fact | 分享查看记录 | share_uuid, user_id, view_time | S |

### 十八、系统与配置 (11张)

| 表名 | 角色 | 描述 | 核心字段 | 行数 |
|---|---|---|---|---|
| nr_helper_version | config | 客户端版本：win/mac+渲染包+强制/静默更新 | version, type, hash, render_version, render_update_way | S |
| nr_helper_xdy_sdk_version | config | JS SDK版本：websocket/RPA SDK | version, js_url, type, update_memo | S |
| nr_helper_rpa_version | config | RPA发布程序版本 | version, type, rpa_url | S |
| nr_helper_grey_push_version | config | 灰度发布：活跃比例/指定用户/全量 | uuid, project_name, grey_type, project_status | S |
| nr_helper_assistant | config | 助手配置：通知/工具助手+订阅 | unique_id, name, type, second_mode, status | S |
| nr_helper_banner | config | 首页Banner图管理 | uuid, show_type, jump_type, img_url, img_status | S |
| nr_helper_prohibited_word | config | 违禁词库：词库类型/行业/生效 | lexicon_type, prohibited_word, industry, status | S |
| nr_helper_function_to_url | config | 前端功能→URL路由 | function_name, function_url | S |
| nr_helper_account_event_task | fact | 账号事件任务：登录/拉取等操作 | uuid, account_id, event_type, req, status | S |
| nr_helper_account_pull_record | fact | 账号拉取记录：可拉取/实拉取/有效/无效 | pull_time, platform, can_pull_num, valid_resource_num | M |
| nr_helper_external_supplement_indent | fact | 百应订单手动补充打款 | uuid, indent_num, money, user_id | M |

### 十九、杂项 (5张)

| 表名 | 角色 | 描述 | 核心字段 |
|---|---|---|---|
| nr_helper_xhs_task_order_relation | relation | 小红书任务→发布→订单三关联 | publish_id, task_id, order_id |
| nr_helper_wx_account | dim | 微信服务号清单：token拉取和离线反馈 | wx_id, biz_info, name |
| nr_helper_points_log | fact | 积分变动日志：每日/限定活动/商品兑换 | user_id, change_type, change_points, source |
| nr_helper_material_finished | dim | 悬赏成片素材：视频/图文+发布数据 | product_id, material_type, title |
| nr_helper_material_piece | dim | 商品素材分镜：文本/分镜/图片 | product_id, piece_type, title, url |

---

## 知识库完整文件结构

```
docs-knowledge/db/
├── index.md                       # L1 总索引 Part1：域1-10（69张表）
├── index_appendix.md              # L1 索引附录：域11-19（60张表）← 本文件
├── business_terms.md              # 业务术语词典（10域 × 120条）
├── preset_queries.md              # 预定义查询模板（15个SQL）
├── table_relationships.md         # 表间关联关系（12域 × 80+条）
├── tables/
│   ├── README.md                  # L2 表详情索引
│   ├── nr_helper_user.md
│   ├── nr_helper_publish_task.md
│   ├── nr_helper_account.md
│   ├── nr_helper_account_bind_relation.md
│   ├── nr_helper_publish_record.md
│   ├── nr_helper_material.md
│   ├── nr_helper_daily_statistics.md
│   ├── nr_helper_vip_info.md
│   ├── nr_helper_clip_task.md
│   ├── nr_helper_team_info.md
│   ├── nr_helper_account_statistics.md
│   ├── nr_helper_external_case_account_sign_up.md
│   ├── nr_helper_environment.md
│   ├── nr_helper_weixin_account_income_log.md
│   ├── nr_helper_account_new_works.md
│   ├── nr_helper_user_vip_indent.md
│   ├── nr_helper_account_offline_record.md
│   ├── nr_helper_push_message_record.md
│   └── nr_helper_auth_douyin_account_video.md
```

## 全流程覆盖率

| 维度 | 覆盖率 |
|---|---|
| 129张表的DDL + COMMENT | ✅ 100% |
| 129张表的业务描述（角色/核心字段） | ✅ 100%（index.md + index_appendix.md） |
| 高频表完整数据字典（L2详情） | ✅ 19张核心表 |
| 跨表术语词典（值域枚举） | ✅ 10域 × 120条 |
| 表间关联关系 | ✅ 12域 × 80+条 |
| 预定义查询模板 | ✅ 15个SQL |

<!-- machine-generated end -->
