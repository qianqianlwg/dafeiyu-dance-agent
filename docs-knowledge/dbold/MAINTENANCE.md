# 知识库维护指南

> 数据库: newrank_helper | nr_helper 模块 | 创建时间: 2025-07-17

<!-- machine-generated start -->

## 一、更新触发条件

| 触发场景 | 检测方式 | 更新策略 |
|----------|----------|----------|
| **新增表** | `db_list_tables` 对比 index.md 表目录 | 增量追加 |
| **表结构变更** | `db_describe` 的 `create_sql` hash 对比 | 覆盖更新 |
| **表删除** | index.md 中存在但 `db_list_tables` 中缺失 | 标记废弃 |
| **数据量显著变化** | `db_count` 行数级别跃迁 (S→M→L→XL) | 更新行数级别 |
| **定期全量刷新** | 建议每月一次 | 全量重建 |

## 二、增量更新流程

### 2.1 检测阶段

```
1. md_read("index.md") → 解析已有表目录，构建已知表集合 K
2. db_list_tables() → 获取当前全部表，过滤 nr_helper_*，构建当前表集合 C
3. 计算差集:
   - 新增表 = C - K  → 需要添加
   - 删除表 = K - C  → 标记废弃
   - 存量表 = K ∩ C  → 检查结构变更
```

### 2.2 结构变更检测

对存量表中的每一张表:

```
1. db_describe(table) → 获取当前 create_sql
2. 计算 hash(current_create_sql)
3. 与上次记录的 hash 对比 (可存储在 index.md 的隐藏注释中)
4. 若 hash 不同 → 标记为结构变更，重新生成该表的 L2 文件
```

### 2.3 增量写入

```
新增表: 执行完整的数据采集 → 推理 → L2 生成流程
变更表: 重新 db_describe → 推理 → 覆盖写入 L2 文件
删除表: 在 index.md 中标记 ~~删除线~~，保留 L2 文件但添加废弃标记
聚合文件: 基于更新后的全部表数据，重新生成 index.md / business_terms.md / preset_queries.md
```

## 三、全量重建流程

建议每月执行一次全量重建，确保数据一致性:

```
1. 执行 db_list_tables → 过滤 nr_helper_*
2. 对全部表并行执行 db_describe + db_count
3. 重新执行完整的 9 步构建流程
4. 覆盖写入全部 28 个文件
```

## 四、版本记录

| 版本 | 日期 | 变更内容 | 表数 |
|------|------|----------|------|
| v1.0 | 2025-07-17 | 初始构建，全量 25 张 nr_helper 表 | 25 |

## 五、自动化建议

### 5.1 CI/CD 集成

```yaml
# 建议的定时任务配置
schedule:
  - cron: "0 2 1 * *"  # 每月1日凌晨2点全量重建
  - cron: "0 6 * * 1"  # 每周一早上6点增量检测
```

### 5.2 变更告警

当检测到以下情况时触发告警:
- 单次新增超过 5 张表 → 可能是新模块上线
- 核心表（user/account/material）结构变更 → 可能影响业务
- 表被删除 → 确认是否为预期操作

### 5.3 Hash 存储格式

在 index.md 的 machine-generated 区块中可附加隐藏的 hash 映射:

```html
<!-- hash_map: {"nr_helper_user": "a1b2c3...", "nr_helper_account": "d4e5f6..."} -->
```

## 六、当前快照

| 属性 | 值 |
|------|-----|
| 构建时间 | 2025-07-17 |
| 数据库 | newrank_helper |
| 收录模块 | nr_helper (25 表) |
| 引擎/字符集 | InnoDB / utf8mb4 |
| COMMENT 覆盖率 | 表 100% / 字段 ~95% |
| 知识库版本 | v1.0 |

<!-- machine-generated end -->

## 人工备注
（不会被覆盖，保留给人工修正）
