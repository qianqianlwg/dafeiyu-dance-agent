# nr_helper_material

> 角色: dim | 行数: 6,201,301 (L级) | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
素材库核心表。管理用户/团队的文件和文件夹，支持图片(img)、视频(video)、音乐(music)、文件夹(folder)四种类型。实现层级目录结构（father_folder_id + folder_level），记录文件元信息（md5/size/duration/resolution），支持逻辑删除和文件锁定，追踪素材使用次数。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint(20) unsigned | 主键ID | — | — | 1 |
| parent_uuid | char(32) | 团队UUID | 团队标识 | ✗ | 4a01df6655fe4f189601c961b056da33 |
| uuid | varchar(32) | 素材UUID | 素材唯一标识 | ✗ | 5123df117f5e46ec... |
| material_md5 | varchar(32) | 素材MD5 | 去重标识 | ✗ | — |
| content_analyze_uuid | varchar(32) | 内容分析素材UUID | 关联分析 | ✗ | — |
| url | varchar(512) | 资源链接 | OSS地址 | ✗ | — |
| type | varchar(255) | 资源类型 | img/video/music/folder | ✗ | folder |
| user_id | bigint(20) | 所属用户ID | — | ✗ | 60533 |
| dir_name | varchar(64) | 文件夹名 | 所属文件夹 | ✗ | 视频 |
| father_folder_id | bigint(20) | 父文件夹ID | 上级目录 | ✗ | -1 |
| folder_level | int(11) | 文件夹层级 | 目录深度 | ✓ | 0 |
| file_idx | int(11) | 文件位置 | 排序 | ✓ | — |
| source | tinyint(4) | 来源 | 1:上传 2:混剪 3:扫码 | ✗ | — |
| file_size | bigint(20) | 文件大小(KB) | — | ✓ | — |
| file_time | int(11) | 文件时长(秒) | 音视频时长 | ✓ | — |
| resolution_ratio | varchar(64) | 分辨率 | — | ✗ | — |
| delete_flag | tinyint(4) | 删除标记 | 0:未删除 1:已删除 | ✗ | 0 |
| lock_flag | int(11) | 文件锁 | 0:未锁定 1:已锁定 | ✗ | 0 |
| use_count | int(11) | 使用次数 | 素材被使用计数 | ✓ | 0 |
| create_time | datetime | 创建时间 | — | ✗ | 2024-10-23 15:05:35 |
| update_time | datetime | 更新时间 | — | ✗ | 2024-10-23 15:05:35 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_material_use_record | uuid = material_uuid | LEFT |
| nr_helper_material_tag_relation | uuid = uuid | LEFT |
| nr_helper_content_analyze_material | content_analyze_uuid = uuid | LEFT |
| nr_helper_user | user_id = id | LEFT |
| nr_helper_team_info | parent_uuid = uuid | LEFT |

## 常见查询场景
- 按 `parent_uuid + father_folder_id` 查询团队下的文件夹树结构
- 按 `parent_uuid + type` 查询团队下的特定类型素材
- 按 `material_md5` 去重检测重复上传
- 按 `use_count` 排名热门素材

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
