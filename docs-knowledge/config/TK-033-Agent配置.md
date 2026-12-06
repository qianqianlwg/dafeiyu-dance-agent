# TK-033 · Agent 配置（Layer C）

**所属分类：** config **上级：** `catalog.md`
**标签：** `#agent_configs` `#YAML` `#AgentConfig`
**成熟度：** ✅ 稳定
**源文件引用：** `agent_configs/` · `src/config/loader.py`

---

## Agent 配置结构

```yaml
# agent_configs/<name>.yaml
agent:
  name: "<显示名>"
  type: simple|react|chat|planner     # Agent 类型
  description: "<描述>"

model:
  provider: <provider_key>            # 引用 models.yaml 中的 provider
  model_name: <model_id>              # 具体模型 ID
  temperature: 0-1

prompt:
  system: |                           # 系统提示词，支持 {tool_descriptions} 占位符
    你是...
    可用工具：
    {tool_descriptions}

strategy:
  max_steps: 10                       # 最大推理步数
  enable_verbose: false               # 是否显示详细过程
  enable_human_confirm: false         # 是否需要人工确认
  memory_type: buffer_window          # 记忆类型
  memory_window: 10                   # 记忆窗口大小

tools:                                # 工具列表（引用 src/tools/__init__.py 中的注册名）
  - time
  - math

sub_agents: []                        # 子 Agent 引用（预留）
```

---

## 已配置的 Agent

### simple.yaml

```yaml
agent:
  name: "简单问答 Agent"
  type: simple
  description: "基础 ReAct Agent，适合简单工具调用场景"

model:
  provider: deepseek
  model_name: deepseek-v4-pro
  temperature: 0

prompt:
  system: |
    你是一个智能助手，可以使用以下工具来帮助用户：

    {tool_descriptions}

    请根据用户的问题，决定是否需要使用工具。如果需要，请调用合适的工具；如果不需要，直接回答即可。
    回答请使用中文。

strategy:
  max_steps: 5
  enable_verbose: false

tools:
  - time
  - math
```

### chat.yaml

```yaml
agent:
  name: "多轮对话 Agent"
  type: chat
  description: "支持上下文记忆的多轮对话 Agent"

model:
  provider: deepseek
  model_name: deepseek-v4-pro
  temperature: 0

strategy:
  max_steps: 20
  memory_type: buffer_window
  memory_window: 10

tools:
  - time
```

### react.yaml

```yaml
agent:
  name: "高级推理 Agent"
  type: react
  description: "多步推理 Agent，带验证和人工确认"

model:
  provider: deepseek
  model_name: deepseek-v4-pro
  temperature: 0

strategy:
  max_steps: 10
  enable_verbose: true
  enable_human_confirm: true

tools:
  - time
  - math
```

### planner.yaml

```yaml
agent:
  name: "规划执行 Agent"
  type: planner
  description: "先制定计划再逐步执行的 Agent（Plan-and-Execute）"

model:
  provider: deepseek
  model_name: deepseek-v4-pro
  temperature: 0

strategy:
  max_steps: 15
  enable_verbose: true

tools:
  - time
  - math
```

---

## 配置字段说明

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| agent.name | string | 是 | 显示名称 |
| agent.type | string | 是 | 类型：simple/react/chat/planner |
| agent.description | string | 是 | 描述信息 |
| model.provider | string | 是 | 引用 models.yaml 中的 provider key |
| model.model_name | string | 是 | 模型选择 ID |
| model.temperature | float | 否 | 温度，覆盖 models.yaml 中的设置 |
| prompt.system | string | 是 | 系统提示词 |
| strategy.max_steps | int | 否 | 默认 10 |
| strategy.enable_verbose | bool | 否 | 默认 false |
| strategy.enable_human_confirm | bool | 否 | 默认 false |
| strategy.memory_type | string | 否 | 默认 buffer_window |
| strategy.memory_window | int | 否 | 默认 10 |
| tools | list[str] | 否 | 工具名称列表 |
| sub_agents | list | 否 | 预留 |

---

## 占位符替换

`prompt.system` 中的 `{tool_descriptions}` 会被 `BaseAgent._resolve_prompt()` 自动替换为工具列表的可读描述：

```
- time: 获取当前的日期和时间
- math: 计算数学表达式的结果
```
