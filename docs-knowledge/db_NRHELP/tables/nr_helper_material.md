# nr_helper_material

> **角色**: dim | **行数**: 9,190 (M) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

素材库主表。存储用户/团队上传的所有素材文件（图片、视频、音乐）及文件夹结构。支持多级文件夹、软删除、锁定等操作。每行代表一个素材文件或文件夹节点。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 1807 |
| uuid | VARCHAR(32) | 素材UUID | ✗ | 79beea04911f… |
| type | VARCHAR(255) | 资源类型 | ✗ | folder/img/video/music |
| url | VARCHAR(1024) | 资源链接(OSS) | ✗ | — |
| user_id | BIGINT(20) | 所属人ID | ✓ | 4 |
| parent_uuid | VARCHAR(32) | 团队UUID | ✗ | a8fdc87f41a3… |
| dir_name | VARCHAR(64) | 文件夹名 | ✗ | 测试文件夹 |
| father_folder_id | BIGINT(20) | 父文件夹ID | ✓ | -1(根目录) |
| folder_level | INT(11) | 文件夹层级 | ✓ | 0 |
| source | TINYINT(4) | 来源 | ✓ | 1(手动上传)/2(混剪)/3(扫码) |
| file_size | BIGINT(20) | 文件大小(KB) | ✓ | — |
| file_time | INT(11) | 文件时长(秒) | ✓ | — |
| resolution_ratio | VARCHAR(64) | 分辨率 | ✗ | — |
| material_md5 | VARCHAR(32) | 素材MD5 | ✗ | — |
| use_count | INT(11) | 使用次数 | ✓ | 0 |
| lock_flag | INT(11) | 文件锁 | ✓ | 0(未锁)/1(锁定)/2(…) |
| delete_flag | TINYINT(4) | 删除标记(物理) | ✓ | 0(未删)/1(已删) |
| create_time | DATETIME | 创建时间 | ✗ | 2024-10-10 |
| update_time | DATETIME | 更新时间 | ✗ | 2024-10-10 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 | 关系说明 |
|--------|----------|----------|-----------|----------|
| nr_helper_user | user_id | id | LEFT | 素材→用户 N:1 |
| nr_helper_team_info | parent_uuid | uuid | LEFT | 素材→团队 N:1 |
| nr_helper_material_tag_relation | uuid | uuid | LEFT | 素材→标签 1:N |

## 常见查询场景

1. **用户素材列表**: `SELECT * FROM nr_helper_material WHERE user_id=? AND delete_flag=0 AND type!='folder';`
2. **文件夹树**: `SELECT * FROM nr_helper_material WHERE parent_uuid=? AND father_folder_id=? AND delete_flag=0;`
3. **素材空间统计**: `SELECT user_id, SUM(file_size) FROM nr_helper_material WHERE type!='folder' AND delete_flag=0 GROUP BY user_id;`

<!-- machine-generated end -->

## 人工备注

（无）
