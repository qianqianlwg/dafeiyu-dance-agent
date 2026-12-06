# 业务术语词典

> 自动提取自 nr_helper 模块 25 张表字段 COMMENT。按领域分类，同义词合并。

<!-- machine-generated start -->

## 用户与会员

| 规范术语 | 对应字段 | 出现表数 | 说明 |
|----------|----------|----------|------|
| 用户ID | user_id, helper_user_id | 15 | 用户唯一标识 |
| 用户昵称 | nick_name, wx_name, team_nick_name | 4 | 用户显示名称 |
| 手机号 | phone, person_phone, contact_phone | 4 | 用户绑定手机号码 |
| 邮箱 | email, person_email | 3 | 用户绑定邮箱 |
| 性别 | sex | 1 | 0-女 1-男 |
| 用户头像 | head_img_url | 1 | 头像图片URL |
| 注册来源 | source | 1 | app(客户端)/web(网页端) |
| 用户状态 | status | 2 | 0-可用 1-不可用 |
| 部门编号 | dept_id | 1 | 用户所属部门 |

## 团队

| 规范术语 | 对应字段 | 出现表数 | 说明 |
|----------|----------|----------|------|
| 团队UUID | parent_uuid, uuid(team) | 12 | 团队/工作空间唯一标识 |
| 团队名 | team_name | 1 | 团队显示名称 |
| 邀请码 | code, team_code | 2 | 团队对外邀请码 |
| 团队状态 | team_status | 1 | 1-正常/-1-解散 |
| 团队角色 | team_role | 1 | 1-创建者/2-管理员/3-成员 |
| 绑定状态 | status(bind) | 1 | -4~1 多种状态流转 |
| 团队人数限制 | team_user_num, team_people_num | 2 | 成员上限 |

## 账号绑定

| 规范术语 | 对应字段 | 出现表数 | 说明 |
|----------|----------|----------|------|
| 账号ID | account_id | 6 | 绑定平台账号唯一标识 |
| 平台编号 | platform | 3 | 1-微信/8-视频号等 |
| 登录状态 | login_status | 1 | Succesed/Never |
| 登录Token | token | 1 | 平台授权Token |
| 登录Cookie | cookie | 1 | 平台登录Cookie |
| 登录过期时间 | login_expire_time | 1 | Token过期时间 |

## 账号与平台

| 规范术语 | 对应字段 | 出现表数 | 说明 |
|----------|----------|----------|------|
| 粉丝数 | fans_num | 1 | 账号粉丝数 |
| 作品数 | work_count, real_work_count | 2 | 账号作品数 |
| 播放数 | play_count | 2 | 作品播放次数 |
| 点赞数 | like_count | 2 | 作品点赞次数 |
| 评论数 | comment_count | 2 | 作品评论次数 |
| 收藏数 | fav_count | 2 | 作品收藏次数 |
| 转发数 | share_count | 2 | 作品转发次数 |
| 账号画像 | account_portrait | 1 | 账号画像JSON |

## 内容发布

| 规范术语 | 对应字段 | 出现表数 | 说明 |
|----------|----------|----------|------|
| 发布ID | publish_id | 2 | 发布主任务标识 |
| 发布标题 | title | 3 | 发布内容标题 |
| 封面图 | cover, covers | 3 | 封面图片URL |
| 发布状态 | action, publish_status | 3 | 成功/失败/审核中 |
| 定时发布 | scheduled_publish_time | 1 | 定时发布时间 |
| 发布账号数 | publish_account_num | 2 | 单次发布涉及账号数 |
| 发布方式 | publish_way | 1 | 0-客户端/1-RPA |

## VIP与定价

| 规范术语 | 对应字段 | 出现表数 | 说明 |
|----------|----------|----------|------|
| VIP等级 | vip_level | 3 | 0-免费/1-试用/2-专业 |
| VIP UUID | vip_uuid | 6 | 会员套餐唯一标识 |
| 月价 | month_price | 1 | 月度订阅价格 |
| 年价 | year_price | 1 | 年度订阅价格 |
| 订单金额 | price | 1 | 实际支付金额 |
| 支付状态 | pay_status | 1 | 0支付中/1成功/2失败/3退款 |
| 购买类型 | vip_pay_type | 1 | 0月/1半年/2年 |
| 优惠码 | activity_code | 1 | 优惠活动码 |
| 退款金额 | refund_money | 1 | 退款金额 |

## 素材

| 规范术语 | 对应字段 | 出现表数 | 说明 |
|----------|----------|----------|------|
| 素材UUID | uuid(material) | 3 | 素材文件唯一标识 |
| 素材类型 | type | 1 | img/video/music/folder |
| 素材URL | url, img_url | 2 | OSS资源地址 |
| 文件大小 | file_size | 1 | 文件大小(KB) |
| 文件时长 | file_time | 1 | 音视频时长(秒) |
| 标签名 | tag_name | 1 | 素材标签名称 |
| 文件夹层级 | folder_level | 1 | 目录层级深度 |
| 素材使用次数 | use_count | 1 | 素材被引用次数 |

## 资源与配额

| 规范术语 | 对应字段 | 出现表数 | 说明 |
|----------|----------|----------|------|
| 素材空间容量 | material_space_size | 3 | 存储配额(字节) |
| 素材已用空间 | material_space_use_size | 3 | 已用存储(字节) |
| 积分总数 | total_points | 1 | 累计获得积分 |
| 剩余积分 | remaining_points | 2 | 可用积分余额 |
| 创作点数 | creation_points | 2 | AI创作配额 |
| 混剪资源时长 | aliyun_video_resource_time | 2 | 混剪配额(秒) |
| Token消耗 | total_input_tokens, total_output_tokens | 1 | AI模型Token用量 |

## 收入

| 规范术语 | 对应字段 | 出现表数 | 说明 |
|----------|----------|----------|------|
| 支付金额 | pay_intent_money, price | 2 | 实际支付金额 |
| 订单号 | indent_num | 1 | 支付订单号 |
| 佣金比例 | commission_rate | 1 | 委托佣金比例(%) |
| 销售额 | sales_amount30d | 1 | 近30天销售额(分) |
| 预估金额 | estimated_price | 1 | AI任务预估费用 |

## 时间

| 规范术语 | 对应字段 | 出现表数 | 说明 |
|----------|----------|----------|------|
| 创建时间 | create_time | 25 | 记录创建时间 |
| 更新时间 | update_time | 25 | 记录最后修改时间 |
| 统计日期 | statistical_time | 3 | 统计周期日期 |
| 支付时间 | pay_time | 1 | 订单支付时间 |
| 发布时间 | publish_time | 2 | 内容发布时间 |
| 会员开始/结束时间 | vip_start_time, vip_end_time | 3 | VIP有效期 |
| 删除时间 | delete_time | 3 | 逻辑删除时间 |

<!-- machine-generated end -->
