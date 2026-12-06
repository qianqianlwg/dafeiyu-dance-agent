# TK-012 · BaseAgent 抽象基类（Layer C）

**所属分类：** agents **上级：** `catalog.md`
**标签：** `#抽象` `#接口` `#流式`
**成熟度：** ✅ 稳定
**源文件引用：** `src/agents/base.py`

---

## 类定义

```python
class BaseAgent(ABC):
    def __init__(self, config: AgentConfig, llm: BaseChatModel, tools: list):
        self.config = config      # Agent 配置（名称、描述、提示词等）
        self.llm = llm            # LLM 实例（已绑定工具）
        self.tools = tools        # 工具列表
        self.logger = get_logger()
        self._compiled = None     # 已编译的 LangGraph 图

    @abstractmethod
    def build_graph(self) -> StateGraph: ...
```

## 核心方法

| 方法 | 类型 | 说明 |
|------|------|------|
| `build_graph()` | 抽象 | 子类必须实现，定义 LangGraph 状态图 |
| `compile()` | 实现 | 调用 build_graph() + graph.compile() |
| `chat(user_input)` | 实现 | 非流式对话，返回完整回复文本 |
| `stream_chat(user_input)` | 实现 | 流式对话，yield 逐 token/工具事件 |
| `get_info()` | 实现 | 返回 Agent 描述信息 |
| `_extract_text(content)` | 实现 | 提取纯文本，兼容 Anthropic list 格式 |
| `_resolve_prompt()` | 实现 | 解析系统提示词，替换 {tool_descriptions} |
| `_format_tool_list()` | 实现 | 将工具列表格式化为可读描述 |

## 流式输出机制

`stream_chat()` 返回的事件类型：

| 类型 | 数据结构 | 何时产生 |
|------|---------|---------|
| `token` | `{"type": "token", "content": "..."}` | LLM 生成文本时 |
| `tool_call` | `{"type": "tool_call", "name": "...", "args": {...}}` | LLM 决定调用工具时 |
| `tool_result` | `{"type": "tool_result", "content": "..."}` | 工具执行完成时 |
| `node` | `{"type": "node", "name": "...", "content": "..."}` | 节点执行时 |

流式策略：
1. **混合模式**：`stream_mode=["messages", "updates"]`
   - `messages` 模式：只处理 token 级文本流式输出（跳过 tool_call 增量 chunk）
   - `updates` 模式：节点完成时输出完整的 tool_call / tool_result（name 和 args 已完整）
2. 如果图结构不支持流模式列表，退回节点级流式 `stream()`
3. 每种事件类型在 UI 层（Streamlit/Gradio）中被解析并渲染

## 提示词解析

```python
def _resolve_prompt(self) -> str:
    prompt = self.config.system_prompt
    if "{tool_descriptions}" in prompt:
        tool_desc = self._format_tool_list()
        prompt = prompt.replace("{tool_descriptions}", tool_desc)
    return prompt
```

Agent 配置的 system_prompt 中可以包含 `{tool_descriptions}` 占位符，运行时会被自动替换为工具列表的可读描述。
