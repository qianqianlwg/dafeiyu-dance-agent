# nr_helper_material

> 角色: dim | 行数: 6,198,564 | 时间字段: create_time

<!-- machine-generated start -->

## 业务含义
素材库主表，存储用户/团队上传的全部素材文件（图片、视频、音乐、文件夹），支持目录层级、标签关联、内容分析关联、锁定保护等。是混剪任务和发布流程的内容基底，通过 parent_uuid 区分团队空间。

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|
| id | bigint unsigned | 主键ID | — | ✗ | 6198612 |
| parent_uuid | char(32) | 团队UUID | — | ✗ | team_xxx |
| uuid | varchar(32) | 素材UUID | — | ✗ | mat_xxx |
| material_md5 | varchar(32) | 素材MD5 | — | ✗ | d41d8cd9... |
| content_analyze_uuid | varchar(32) | 内容分析UUID | — | ✗ | ca_xxx |
| parentuuid | varchar(32) | 团队标识(冗余) | — | ✗ | team_xxx |
| url | varchar(512) | OSS资源链接 | — | ✗ | https://oss... |
| type | varchar(255) | 资源类型 | img/video/music/folder | ✗ | video |
| user_id | bigint | 所属用户ID | — | ✗ | 12345 |
| dir_name | varchar(64) | 文件夹名/任务名 | — | ✗ | 混剪任务1 |
| father_folder_id | bigint | 父文件夹ID | — | ✗ | 100 |
| folder_level | int | 文件夹层级 | — | ✓ | 2 |
| file_idx | int | 文件位置排序 | — | ✓ | 1 |
| source | tinyint | 来源 | 1手动/2混剪/3扫码 | ✗ | 1 |
| file_size | bigint | 文件大小(KB) | — | ✓ | 5120 |
| file_time | int | 文件时长(秒) | — | ✓ | 60 |
| resolution_ratio | varchar(64) | 分辨率 | — | ✗ | 1920x1080 |
| delete_flag | tinyint | 物理删除标记 | — | ✗ | 0 |
| delete_time | datetime | 删除时间 | — | ✗ | NULL |
| delete_user_id | int | 删除用户ID | — | ✗ | NULL |
| lock_flag | int | 文件夹锁定标记 | — | ✗ | 0 |
| use_count | int | 素材使用次数 | — | ✓ | 5 |
| create_time | datetime | 创建时间 | — | ✗ | 2025-07-15 |
| update_time | datetime | 更新时间 | — | ✗ | 2025-07-16 |

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|
| nr_helper_user | user_id = id | LEFT |
| nr_helper_team_info | parent_uuid = uuid | LEFT |
| nr_helper_material_tag_relation | uuid = uuid | LEFT |
| nr_helper_material | father_folder_id = id | LEFT (自引用) |

## 常见查询场景
- 团队素材空间用量：`SELECT parent_uuid, SUM(file_size) FROM nr_helper_material WHERE delete_flag=0 AND type!='folder' GROUP BY parent_uuid`
- 某文件夹下素材：`SELECT * FROM nr_helper_material WHERE father_folder_id=? AND delete_flag=0`
- 按类型统计：`SELECT type, COUNT(*), SUM(file_size) FROM nr_helper_material WHERE delete_flag=0 GROUP BY type`

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
