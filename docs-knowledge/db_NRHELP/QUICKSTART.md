# 知识库快速入门指南

> 适用角色：DataAnalysisAgent / Human Reviewer / 业务运营人员

---

## 5 分钟上手

### 1. 我该怎么找到一张表？

打开 `index.md`，按模块或关键词搜索。例如想知道「VIP 订单」相关表：

```
在 index.md 搜索 "vip" → 找到：
  • nr_helper_user_vip_indent  → VIP订单表
  • nr_helper_vip_info         → VIP套餐配置表
  • nr_helper_vip_daily_statistics → VIP日统计表
```

### 2. 我该怎么理解一张表？

打开 `tables/{表名}.md`，依次阅读：

| 区块 | 回答的问题 |
|------|-----------|
| `> 角色 \| 行数 \| 时间字段` | 这是什么类型的表？有多少数据？ |
| `## 业务含义` | 这张表是干什么的？（一句话） |
| `## 字段` | 有哪些列？每列是什么意思？能不能求和？ |
| `## 关联关系` | 能和哪些表 JOIN？用什么字段？ |
| `## 常见查询场景` | 有哪些现成的 SQL 可以直接用？ |

### 3. 我该怎么查询数据？

打开 `preset_queries.md`，找到匹配的模板：

```
需求：「我想看最近 7 天的日活趋势」
      ↓
匹配模板：trend_recent_days
      ↓
替换参数：table=nr_helper_daily_statistics,
          value_field=user_active_num,
          time_field=statistical_time, days=7
      ↓
执行 SQL
```

### 4. 我该怎么补充业务知识？

打开对应表的 L2 文件，在文件末尾的 `## 人工备注` 区域添加内容：

```markdown
## 人工备注

- 该表的 pay_status=2（支付失败）通常在网络超时时出现
- vip_level 枚举值已更新，增加了「3-豪华版」
```

> ⚠️ 不要修改 `<!-- machine-generated start -->` 和 `<!-- machine-generated end -->` 之间的内容——这些会在下次构建时被自动覆盖。

---

## DataAnalysisAgent 专用指南

### 查询处理流程

```
用户自然语言请求
      │
      ▼
① md_read("index.md")           — 定位候选表
      │
      ▼
② md_read("tables/{table}.md")  — 确认字段名和类型
      │
      ▼
③ md_read("preset_queries.md")  — 匹配查询模板
      │
      ▼
④ 替换 {param} 占位符           — 填入真实表名/字段名
      │
      ▼
⑤ 执行 SQL                      — 返回结果给用户
```

### 术语歧义处理

当用户使用的术语与数据库字段名不一致时，查阅 `business_terms.md`：

```
用户说：「查一下付费用户数」
          ↓
business_terms.md → 「支付金额」→ pay_intent_money（nr_helper_daily_statistics）
                  → 「订单金额」→ price（nr_helper_user_vip_indent）
          ↓
根据上下文选择正确的表和字段
```

### 模板匹配优先级

| 用户表述 | 匹配模板 |
|----------|----------|
| "最近N天"、"趋势"、"走势" | `trend_recent_days` |
| "Top N"、"排行"、"最多"、"最少" | `top_n` |
| "环比"、"对比上月"、"增长率" | `period_over_period` |
| "按XX分组"、"每个XX的" | `group_by_dimension` |
| "配置"、"有哪些选项" | `config_lookup` |
| "关联查询"、"同时看XX和YY" | `relation_expand` |

---

## 常见问题

### Q: 知识库中的表不全怎么办？
A: 当前为 P0-Batch1 版本（nr_helper 模块 25 张表）。如需其他模块（nr_main_*、ad_* 等），请联系 KBBuilderAgent 触发增量构建。

### Q: 表结构变了怎么办？
A: 系统每月自动检测结构变更。如有紧急变更，可手动触发增量更新。

### Q: 我写的 SQL 查不到数据？
A: 检查：① 表名和字段名是否与 L2 文件一致；② 是否使用了正确的 JOIN 字段（参考「关联关系」区块）；③ 时间字段格式是否正确。

---

> 最后更新：2025-07-17 | 版本：v1.0.0-batch1
