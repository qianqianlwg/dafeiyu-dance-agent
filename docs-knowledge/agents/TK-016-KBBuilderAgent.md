# TK-016 · KBBuilderAgent（知识库构建 Agent）（Layer C）

**所属分类：** agents **上级：** `catalog.md`
**标签：** `#planner` `#知识库` `#Schema扫描` `#MD`
**成熟度：** 🟡 新增
**源文件引用：** `agent_configs/kb_builder.yaml` · `src/tools/kb_builder/`

---

## 一、定位

KBBuilderAgent 是**一次性（或按需重建）**的 Planner 类型 Agent，
用于扫描目标数据库的全部表 → 推断业务语义 → 生成 **Markdown 格式**知识库，
供下游 `DataAnalysisAgent`（TK-017）在 prompt 注入 + 按需 tool 拉取消费。

**配置类型：** `type: planner`
**模型：** `deepseek-v4-pro-thinking`（需要较强语义推断能力）
**步数：** `max_steps: 300`（表数量可能 >100，预留充足）
**启动方式：** 交互式 `python -m src.main` → 选择 `kb_builder`

---

## 二、产出目录结构

```
docs-knowledge/db/
├── index.md               # L1 总索引（全表目录，供 prompt 注入）
├── business_terms.md      # 业务术语词典（dau → 日活跃用户数 ...）
├── preset_queries.md      # 预定义查询模板（固定内容）
└── tables/
    └── {table_name}.md    # L2 表详情（一表一文件，按需加载）
```

每个 MD 文件均包含 `<!-- machine-generated start --> / <!-- machine-generated end -->`
标记，machine 区块可被 KBBuilder 覆盖重写，标记之外的"人工备注"区块不会被覆盖。

---

## 三、工作流（system prompt 内编排）

```
Step 1  kb_list_tables           → 取全部表名
Step 2  过滤系统/备份表（__/bak_/tmp_ 开头）
Step 3  分批（每批 ≤5 张）处理每张表：
         - kb_describe           字段定义
         - kb_count              行数 + S/M/L/XL 级别
         - kb_sample             最多 3 行样本（行数=0 跳过）
         - 推断角色（fact/dim/config/relation）
         - 推断字段业务名与别名
         - kb_md_write           写入 tables/{table}.md
Step 4  生成 index.md            L1 总索引
Step 5  基于同名字段推断关联     回写 L2 "关联关系" 章节
Step 6  提取高频业务术语         写入 business_terms.md
Step 7  写入 preset_queries.md   （固定内容模板）
```

---

## 四、L2 表详情 MD 模板（严格约束）

```markdown
# {table_name}

> 角色: {role} | 行数: {row_count} | 时间字段: {time_field_or_none}

<!-- machine-generated start -->

## 业务含义
（20-80 字描述）

## 字段

| 字段 | 类型 | 业务名 | 别名 | 可聚合 | 示例值 |
|---|---|---|---|---|---|

## 关联关系

| 目标表 | 关联字段 | JOIN 类型 |
|---|---|---|

## 常见查询场景
- ...

<!-- machine-generated end -->

## 人工备注
（此区块不被覆盖）
```

---

## 五、配置关键字段

| 字段 | 值 | 说明 |
|------|---|------|
| `agent.type` | `planner` | 使用 Planner 规划-执行循环 |
| `model.temperature` | `1` | 语义推断需要创造性 |
| `strategy.max_steps` | `300` | 表数量 × 步骤数的上限保护 |
| `strategy.enable_human_confirm` | `false` | 全程自动，写文件失败不中断 |
| `tools` | `kb_*` 6 项 | 仅知识库构建工具，无查询工具 |

完整工具清单参见 TK-023。

---

## 六、与 DataAnalysisAgent 的关系

当前架构是**两个独立 Agent**，通过文件系统（`docs-knowledge/db/`）解耦：

```
KBBuilderAgent           写 MD       DataAnalysisAgent
  (planner)     ──────────────►        (react)
  max_steps=300                          max_steps=20
  高 temperature                         temperature=0
  一次性/离线                             在线实时
```

未来可合并为父-子 Agent 关系（预留 `sub_agents`），实现"用户问题 → 父 Agent 判断
知识库是否过期 → 自动触发 KB 重建"的闭环。

---

## 七、常见问题

| 问题 | 定位 |
|------|------|
| 生成的 L2 字段推断不准 | 检查 `kb_sample` 样本是否代表性不足；增大采样或人工修正"人工备注"区块 |
| 写文件失败 | 查看 `md_writer.py` 路径白名单（只允许写 `docs-knowledge/db/` 下的 `.md`） |
| 表数量 >100 步数不够 | 增大 `strategy.max_steps` 或分批次运行 |
| 想跳过某些表 | 在 Step 2 过滤规则中追加前缀匹配 |

---

## source_refs

- `agent_configs/kb_builder.yaml` — Agent 配置与 system prompt 全量
- `src/tools/kb_builder/db_schema_tools.py` — 4 个 Schema 探查工具
- `src/tools/kb_builder/md_writer.py` — MD 写入（路径白名单、64KB 上限）
- `src/tools/kb_builder/md_templates.py` — L1/L2 模板常量
