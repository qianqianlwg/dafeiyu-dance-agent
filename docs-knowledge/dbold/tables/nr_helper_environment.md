# nr_helper_environment

> 角色: dim | 行数: 15,096 | 时间字段: create_time, last_start_time

## 业务含义
指纹环境配置表。管理客户端的浏览器指纹隔离环境，每个环境可独立配置代理（直连/自由/平台/API）、基础指纹参数（Canvas/WebGL等）、高级指纹参数，支持 Cookie 持久化。用于多账号防关联登录场景。

## 核心字段

| 字段 | 类型 | 业务名 | 值域 |
|---|---|---|---|
| environment_uuid | varchar(32) | 环境编号(唯一) | |
| environment_name | varchar(32) | 环境名称 | |
| user_id | int(11) | 所属用户 | |
| parent_uuid | char(32) | 团队UUID | |
| proxy_setting | int(11) | 代理设置 | 0:本地直连 1:自由代理 2:平台代理 3:代理API |
| proxy_config_id | varchar(32) | 代理配置ID | 关联 nr_helper_proxy.uuid |
| proxy_config | json | 代理配置详情 | |
| base_fingerprint | json | 基础指纹参数 | Canvas/WebGL/字体等 |
| advanced_fingerprint | json | 高级指纹参数 | |
| cookie | mediumtext | 环境默认Cookie | |
| last_start_time | datetime | 最新启动时间 | |
| last_check_time | datetime | 最新检测连接时间 | |
| memo | varchar(256) | 环境备注 | |
| delete_flag | int(11) | 删除标识 | 0:未删除 1:已删除 |

## 关联关系

| 目标表 | 关联字段 |
|---|---|
| nr_helper_account | environment_uuid = environment_uuid |
| nr_helper_proxy | proxy_config_id = uuid |

<!-- machine-generated end -->
