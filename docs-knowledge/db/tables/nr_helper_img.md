# nr_helper_img

> **角色**: dim | **行数**: 223 (S) | **时间字段**: create_time

<!-- machine-generated start -->

## 业务含义

小助手客户端图库表。存储用户上传的图片资源，包含OSS地址、分组归属、团队标识。支持软删除（物理删除标记）。每行代表一张用户上传的图片。

## 字段

| 字段名 | 类型 | 业务名 | 可聚合 | 示例值 |
|--------|------|--------|--------|--------|
| id | BIGINT(20) | 主键ID | ✓ | 2 |
| uuid | VARCHAR(32) | 图片UUID | ✗ | c47f9ce04a54… |
| user_id | INT(11) | 上传用户ID | ✓ | 1 |
| parent_uuid | CHAR(32) | 团队UUID | ✗ | 5db909e2c0d… |
| img_url | VARCHAR(256) | 图片地址(OSS) | ✗ | https://newxpic.oss-cn-hangzhou… |
| group_uuid | VARCHAR(32) | 图库分组ID | ✗ | 48837307737c… |
| delete_flag | TINYINT(4) | 删除标记 | ✓ | 0(未删)/1(已删) |
| create_time | DATETIME | 创建时间 | ✗ | 2023-06-26 |
| update_time | DATETIME | 更新时间 | ✗ | 2023-06-27 |

## 关联关系

| 目标表 | 本表字段 | 目标字段 | JOIN 类型 |
|--------|----------|----------|-----------|
| nr_helper_user | user_id | id | LEFT |
| nr_helper_team_info | parent_uuid | uuid | LEFT |

## 常见查询场景

1. **用户图片列表**: `SELECT img_url FROM nr_helper_img WHERE user_id=? AND delete_flag=0;`
2. **按分组统计**: `SELECT group_uuid, COUNT(*) FROM nr_helper_img WHERE delete_flag=0 GROUP BY group_uuid;`

<!-- machine-generated end -->

## 人工备注

（无）
