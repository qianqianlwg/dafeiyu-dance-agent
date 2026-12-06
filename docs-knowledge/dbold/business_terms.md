# 业务术语词典

> 数据库: newrank_helper | nr_helper 模块 | 构建时间: 2025-07-17

<!-- machine-generated start -->

## 用户与会员

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 用户UUID | nr_helper_user.uuid | 全局唯一无意义标识 |
| 新榜用户ID | nr_helper_user.nr_id | 新榜体系内唯一标识 |
| 主站用户ID | nr_helper_user.main_user_id | 主站库用户ID |
| 主账号 | nr_helper_user.is_main | 0子账号/1主账号 |
| 注册来源 | nr_helper_user.source | app/web |
| VIP等级 | nr_helper_user.vip_level | 0免费/1试用/2商务/3豪华 |
| VIP名称 | nr_helper_user.vip_name | 会员套餐名称 |
| VIP开始/结束时间 | nr_helper_user.vip_start/end_time | 会员有效期 |
| 会员UUID | nr_helper_vip_info.uuid | 套餐全局唯一标识 |
| 会员类型 | nr_helper_vip_info.vip_type | 0个人版/1团队版 |
| 支付状态 | nr_helper_user_vip_indent.pay_status | 0支付中/1成功/2失败 |
| 购买时长类型 | nr_helper_user_vip_indent.vip_pay_type | 0月/1半年/2年 |
| 订单号 | nr_helper_user_vip_indent.indent_num | 支付系统订单号 |
| 退款金额 | nr_helper_user_vip_indent.refund_money | 退款金额(元) |
| 积分抵扣 | nr_helper_user_vip_indent.consume_points | 订单消耗积分 |
| 月费/半年/年费价格 | nr_helper_vip_info.*_price | 各周期定价 |

## 团队与协作

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 团队UUID | nr_helper_team_info.uuid | 团队全局唯一标识 |
| 团队邀请码 | nr_helper_team_info.code | 对外邀请加入 |
| 团队状态 | nr_helper_team_info.team_status | 1正常/-1解散 |
| 团队VIP等级 | nr_helper_team_info.vip_level | 0免费/1运营个人/2专业个人/3店主 |
| 团队人数限制 | nr_helper_team_info.team_user_num | 最大成员数 |
| 团队账号限制 | nr_helper_team_info.team_account_num | 最大绑定账号数 |
| 团队角色 | nr_helper_team_bind_relation.team_role | 1创建者/2管理员/3成员 |
| 绑定状态 | nr_helper_team_bind_relation.status | -4解散/-3退出/-2解除/-1拒绝/0申请/1成功 |
| 团队昵称 | nr_helper_team_bind_relation.team_nick_name | 团队内显示名 |

## 账号绑定与平台

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 账号唯一标识 | nr_helper_account.account_id | 对外账号ID |
| 平台编号 | nr_helper_account.platform | 内容平台编号 |
| 平台唯一标识 | nr_helper_account.author_id | 账号在平台原始ID |
| 账号别名 | nr_helper_account.alias | 用户自定义备注 |
| 登录状态 | nr_helper_account.login_status | Success/Never |
| 置顶标记 | nr_helper_account.is_top | 1置顶/0未置顶 |
| 环境UUID | nr_helper_account.environment_uuid | 多开环境标识 |
| 列表UUID | nr_helper_account.list_uuid | 账号分组列表 |
| 运营人 | nr_helper_account.operator_name | 负责运营人员 |

## 账号数据统计

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 粉丝数 | nr_helper_account_statistics.fans_num | 账号粉丝总数 |
| 作品数 | nr_helper_account_statistics.work_count | 账号作品总数 |
| 播放/点赞/评论/收藏/转发数 | nr_helper_account_statistics.*_count | 账号互动指标 |
| 账号画像 | nr_helper_account_statistics.account_portrait | 受众画像JSON |
| 趋势数据 | nr_helper_account_statistics.trend_data | 数据变化趋势JSON |

## 作品

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 作品ID | nr_helper_account_works.work_id | 平台唯一标识 |
| 发文类型 | nr_helper_account_works.publish_type | Video/Picture |
| 作品可见性 | nr_helper_account_works.work_type | 0公开/1私密/2好友 |

## 内容发布

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 发布主任务ID | nr_helper_publish_record.publish_id | 一次发布操作标识 |
| 发布状态 | nr_helper_publish_record.publish_status | 进行中/成功/失败/部分成功 |
| 内容类型 | nr_helper_publish_record.content_type | Article/Video/MiniVideo |
| 发布方式 | nr_helper_publish_record.publish_type | Publish/Save |
| 发布账号数 | nr_helper_publish_record.publish_account_num | 单次发布账号量 |
| 子任务状态 | nr_helper_publish_task.action | 发布进行中/成功/失败 |
| 失败原因 | nr_helper_publish_task.failure_reason | 发布失败详细原因 |
| 定时发布 | nr_helper_publish_task.scheduled_publish_time | 预约发布时间 |
| RPA发布 | nr_helper_publish_task.publish_way | 0客户端/1RPA |

## VIP与定价

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 创作点数 | nr_helper_vip_info.creation_points | 会员版本对应点数 |
| 剩余创作点数 | nr_helper_team_info.remaining_creation_points | 团队当前可用 |
| 资源包创作点数 | nr_helper_team_info.creation_points_resource | 充值获得的点数 |
| 绑定账号配额 | nr_helper_vip_info.bind_account_num | 会员可绑定上限 |
| 素材空间容量 | nr_helper_*.material_space_size | 素材存储上限(字节) |
| 环境数量限制 | nr_helper_vip_info.environment_num | 多开环境上限 |

## 素材与资源

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 素材UUID | nr_helper_material.uuid | 全局唯一标识 |
| 素材MD5 | nr_helper_material.material_md5 | 文件去重标识 |
| 资源类型 | nr_helper_material.type | img/video/music/folder |
| 素材来源 | nr_helper_material.source | 1手动上传/2混剪/3扫码 |
| 文件大小 | nr_helper_material.file_size | KB |
| 文件时长 | nr_helper_material.file_time | 音视频时长(秒) |
| 素材锁 | nr_helper_material.lock_flag | 0未锁定/1已锁定 |
| 素材使用次数 | nr_helper_material.use_count | 被引用次数 |
| 标签名称/类型 | nr_helper_material_tag.tag_name/type | 0自定义/1系统 |
| 阿里混剪时长 | nr_helper_user.aliyun_video_resource_time | 混剪配额/已用(秒) |
| 混剪消耗阿里云时长 | nr_helper_clip_task.consume_aliyun_all_time | 单任务时长消耗 |

## AI Agent

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 任务类型 | nr_helper_agent_task.task_type | 1-AI搜索/2-新媒体/3-搜索引擎 |
| 使用模型 | nr_helper_agent_task.model | AI模型名称 |
| 输入/输出Token | nr_helper_agent_task.total_*_tokens | Token消耗统计 |
| 预估金额 | nr_helper_agent_task.estimated_price | 费用(人民币) |
| 消耗点数 | nr_helper_agent_task.points | 任务积分消耗 |

## RPA

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 能力ID | nr_helper_rpa_task.ability_id | RPA能力标识 |
| 执行设备ID | nr_helper_rpa_task.device_id | 执行设备标识 |
| 投递时间 | nr_helper_rpa_task.assign_time | 任务投递客户端时间 |
| 任务状态 | nr_helper_rpa_task.status | -10失败/0初始化/1已投递/2进行中/10成功 |

## 团长/电商

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 团长用户ID | nr_helper_colonel.userid | 关联用户 |
| 达人数 | nr_helper_colonel.talent_count | 目标/当前达人 |
| 团长状态 | nr_helper_colonel.state | -1拒绝/0待通过/1已通过 |
| 商品ID/推广ID | nr_helper_product.product_id/promotion_id | 电商标识 |
| 佣金比例 | nr_helper_product.commission_rate | 委托佣金(%) |
| 近30天销售额 | nr_helper_product.sales_amount30d | 商品销售额(分) |
| 好评率 | nr_helper_product.comment_good_ratio | 商品好评率(%) |

## 积分

| 术语 | 对应字段 | 说明 |
|------|----------|------|
| 变动类型 | nr_helper_points_log.change_type | 1增加/2减少 |
| 变动积分 | nr_helper_points_log.change_points | 变动数量 |
| 积分来源 | nr_helper_points_log.source | 1每日活动/2限定活动/3兑换 |
| 任务类型 | nr_helper_points_log.task_type | 绑定账号/数据中心等 |

<!-- machine-generated end -->
