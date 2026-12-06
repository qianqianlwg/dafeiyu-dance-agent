# 业务术语词典

> DataAnalysisAgent 查找业务术语的主要入口 | 构建时间: 2026-03-28

<!-- machine-generated start -->

## 使用说明
- 每个术语包含：术语名、中文名、别名、所属领域、来源表、默认聚合方式、默认时间窗口
- 别名用于模糊匹配（如用户问"日活"→匹配DAU）
- 聚合方式：SUM=求和, AVG=平均, COUNT=计数, MAX=最大值

---

## 用户与会员
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| DAU | 日活跃用户数 | 日活, daily_active_users | nr_helper_daily_statistics | user_active_num | SUM | 按天 |
| 游客DAU | 游客日活 | guest_active | nr_helper_daily_statistics | guest_active_num | SUM | 按天 |
| 注册用户 | 注册数 | register, 注册量 | nr_helper_daily_statistics | web_register_num, app_register_num | SUM | 按天 |
| VIP会员 | 付费会员 | 会员, vip | nr_helper_user | vip_level | COUNT | - |
| 会员到期 | VIP到期时间 | vip_end | nr_helper_user | vip_end_time | - | - |
| 积分 | 用户积分 | points | nr_helper_user | remaining_points | SUM | - |
| 素材空间 | 云存储空间 | material_space | nr_helper_user | material_space_size | SUM | - |
| 用户IP | 常用IP | - | nr_helper_user_statistics | last_thirty_days_ip | - | 近30天 |
| 下载量 | 客户端下载数 | down_num | nr_helper_daily_statistics | down_num | SUM | 按天 |
| 首次App使用 | 首次使用客户端 | first_app | nr_helper_user | first_app_time | - | - |

## 团队
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 团队 | 团队空间 | team, 工作空间 | nr_helper_team_info | uuid, team_name | COUNT | - |
| 团队人数 | 团队成员数 | team_user_count | nr_helper_team_info | team_user_num | SUM | - |
| 团队日活 | 团队活跃人数 | team_active | nr_helper_active_team_daily_statistics | team_active_num | SUM | 按天 |
| 发布成功率 | 一键发布成功率 | publish_success_rate | nr_helper_active_team_daily_statistics | publish_success_rate | AVG | 按天 |
| 创作点数 | 创作点 | creation_points | nr_helper_team_info | remaining_creation_points | SUM | - |
| 团队角色 | 成员角色 | team_role | nr_helper_team_bind_relation | team_role | - | - |

## 账号绑定
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 账号 | 平台账号 | account, 自媒体账号 | nr_helper_account | account_id, name | COUNT | - |
| 绑定账号 | 已绑定账号 | bind_account | nr_helper_account_bind_relation | account_id | DISTINCT_COUNT | - |
| 账号在线 | 账号登录态 | account_online | nr_helper_account | login_status | COUNT | - |
| 账号掉线 | 离线账号 | offline_account | nr_helper_account_offline_record | account_id | DISTINCT_COUNT | 按天 |
| 今日绑定 | 当天绑定数 | daily_bind | nr_helper_daily_statistics | bind_account_num | SUM | 按天 |
| 账号分组 | 分组管理 | account_group | nr_helper_account_group | group_id | COUNT | - |
| 账号分享 | 共享账号 | share_account | nr_helper_user_share_account_account_relation | share_code | COUNT | - |

## 账号与平台
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 平台名称 | 自媒体平台 | platform_name | nr_helper_account_platform | name | - | - |
| 图文发布 | 图文支持 | article_flag | nr_helper_account_platform | article_flag | - | - |
| 百应登录 | 百应二维码 | baiying_qr | nr_helper_baiying_qr | uuid, status | COUNT | - |

## 内容发布
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 发布数量 | 发布条数 | publish_num | nr_helper_daily_statistics | publish_num | SUM | 按天 |
| 发布账号数 | 发布覆盖账号 | publish_account | nr_helper_daily_statistics | publish_account_num | DISTINCT_COUNT | 按天 |
| 发布成功 | 发布成功数 | publish_success | nr_helper_publish_task | action | COUNT | 按天 |
| 定时发布 | 预约发布 | scheduled_publish | nr_helper_publish_task | scheduled_publish_time | COUNT | - |
| RPA发布 | 自动化发布 | rpa_publish | nr_helper_rpa_publish_task | task_id | COUNT | 按天 |
| 发布人 | 发布用户 | author | nr_helper_publish_record | author_id, author_name | - | - |
| 内容类型 | 发布类型 | content_type | nr_helper_publish_record | content_type | - | - |

## 作品数据
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 播放量 | 播放数 | play_count, 阅读量 | nr_helper_account_works | play_count | SUM | 按天 |
| 点赞数 | 点赞量 | like_count, digg_count | nr_helper_account_works | like_count | SUM | 按天 |
| 评论数 | 评论量 | comment_count | nr_helper_account_works | comment_count | SUM | 按天 |
| 收藏数 | 收藏量 | fav_count | nr_helper_account_works | fav_count | SUM | 按天 |
| 转发数 | 分享数 | share_count | nr_helper_account_works | share_count | SUM | 按天 |
| 粉丝数 | 粉丝量 | fans_num, followers | nr_helper_account_statistics | fans_num | MAX | - |
| 作品数 | 作品总量 | work_count | nr_helper_account_statistics | work_count | MAX | - |
| 账号画像 | 粉丝画像 | account_portrait | nr_helper_account_statistics | account_portrait | - | - |

## VIP与定价
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 会员价格 | 月价格 | month_price | nr_helper_vip_info | month_price | - | - |
| 支付金额 | 订单金额 | price | nr_helper_user_vip_indent | price | SUM | 按天 |
| 支付订单数 | 订单量 | pay_intent_num | nr_helper_daily_statistics | pay_intent_num | SUM | 按天 |
| 支付总额 | 收入总额 | pay_intent_money, GMV | nr_helper_daily_statistics | pay_intent_money | SUM | 按天 |
| 退款金额 | 退款 | refund_money | nr_helper_user_vip_indent | refund_money | SUM | 按天 |
| 兑换码 | 激活码 | vip_code | nr_helper_agent_vip_code | code | COUNT | - |

## 素材
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 素材 | 媒体素材 | material | nr_helper_material | uuid, url | COUNT | - |
| 素材类型 | 资源类型 | type | nr_helper_material | type | - | - |
| 素材使用次数 | 素材引用次数 | use_count | nr_helper_material | use_count | SUM | - |
| 素材标签 | 资源标签 | tag | nr_helper_material_tag | tag_name | - | - |
| 图库图片 | 图片 | img | nr_helper_img | img_url | COUNT | - |

## 剪辑任务
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 混剪任务 | 批量剪辑 | clip_task | nr_helper_clip_task | task_id | COUNT | 按天 |
| 混剪产出 | 生成视频数 | clip_output | nr_helper_clip_task | output_count, suc_count | SUM | 按天 |
| 混剪耗时 | 任务总时间(秒) | clip_duration | nr_helper_clip_task | all_time | AVG | - |

## 评论与互动
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 评论回复 | 回复记录 | comment_reply | nr_helper_comment_reply_record | uuid | COUNT | 按天 |
| 回复状态 | 发送状态 | reply_status | nr_helper_comment_reply_record | status | - | - |
| 评论分析 | 评论AI分析 | comment_analyze | nr_helper_xhs_comment_analyze | task_uuid | COUNT | - |
| 推送消息 | 用户通知 | push_message | nr_helper_push_message_record | uuid | COUNT | 按天 |
| 消息已读 | 已读消息 | is_read | nr_helper_push_message_record | is_read | SUM | - |

## 抖音授权
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 抖音授权 | OAuth授权 | douyin_auth | nr_helper_auth_douyin_account | open_id | COUNT | - |
| Token刷新 | Token续期 | refresh_token | nr_helper_auth_douyin_refresh_token_log | status | COUNT | 按天 |
| 抖音视频 | 抖音作品 | dy_video | nr_helper_auth_douyin_account_video | item_id_md5 | COUNT | - |
| 抖音评论 | 作品评论 | dy_comment | nr_helper_auth_douyin_account_video_comment | comment_id | COUNT | 按天 |

## 收入
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 微信收益 | 流量主收入 | weixin_income | nr_helper_weixin_account_income_log | income | SUM | 按天 |
| 报名价格 | 项目报酬 | price | nr_helper_external_case_account_sign_up | price | SUM | - |
| 发布奖励 | 发布激励金 | publish_reward_money | nr_helper_external_case_account_sign_up | publish_reward_money | SUM | - |
| 商品佣金 | 佣金比例 | commission_rate | nr_helper_product | commission_rate | AVG | - |

## AI与分析
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| AI客服 | 智能客服 | ai_customer | nr_helper_user_ai_customer | uuid | COUNT | 按天 |
| AI评价 | 用户评价 | evaluate | nr_helper_user_ai_customer | evaluate | - | - |
| 分析报告 | AI分析报告 | analyze_report | nr_helper_analyze_report | uuid | COUNT | 按天 |
| Agent任务 | AI任务 | agent_task | nr_helper_agent_task | task_id | COUNT | 按天 |
| 文生图 | AI图片生成 | text_to_img | nr_helper_xhs_edit_text_to_img_log | keyword | COUNT | 按天 |
| 创作点数消耗 | AI工具点数 | creation_consume | nr_helper_creation_points_log | points | SUM | 按天 |

## 时间
| 术语 | 中文名 | 别名 | 来源表 | 字段 | 聚合 | 时间窗口 |
|---|---|---|---|---|---|---|
| 统计日期 | 统计时间 | statistical_time | nr_helper_daily_statistics | statistical_time | - | 按天 |
| 创建时间 | 记录创建时间 | create_time, gmt_create | 多表 | create_time | - | - |
| 更新时间 | 记录更新时间 | update_time, gmt_modified | 多表 | update_time | - | - |
| 发布时间 | 内容发布时间 | publish_time | nr_helper_publish_task, nr_helper_account_works | publish_time | - | - |
| 微信收益时间 | 收益日期 | income_time | nr_helper_weixin_account_income_log | income_time | - | 按天 |

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
