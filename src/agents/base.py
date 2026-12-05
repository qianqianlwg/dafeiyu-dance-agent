"""Agent 抽象基类 - 定义所有 Agent 的统一接口。"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph

from src.config.loader import AgentConfig
from src.utils import get_logger


class BaseAgent(ABC):
    """Agent 抽象基类。所有 Agent 类型都继承此类。"""

    def __init__(self, config: AgentConfig, llm: BaseChatModel, tools: list):
        self.config = config
        self.llm = llm
        self.tools = tools
        self.logger = get_logger()
        self._compiled = None

    @abstractmethod
    def build_graph(self) -> StateGraph:
        """构建 LangGraph 状态图（子类实现）。"""
        ...

    def _resolve_prompt(self) -> str:
        """从配置中解析系统提示词，替换 {tool_descriptions}、{l1_table_index}、{current_time} 占位符。"""
        prompt = self.config.system_prompt
        if not prompt:
            return ""

        # 替换当前时间占位符
        if "{current_time}" in prompt:
            now = datetime.now()
            weekdays = ["一", "二", "三", "四", "五", "六", "日"]
            time_str = now.strftime(f"%Y年%m月%d日 %H:%M:%S (星期{weekdays[now.weekday()]})")
            prompt = prompt.replace("{current_time}", time_str)

        # 替换工具描述占位符
        if "{tool_descriptions}" in prompt:
            tool_desc = self._format_tool_list()
            prompt = prompt.replace("{tool_descriptions}", tool_desc)

        # 替换 L1 数据库知识库索引占位符（DataAnalysisAgent 专用）
        if "{l1_table_index}" in prompt:
            try:
                from src.tools.db_analysis.kb_loader import get_l1_raw_md, init_safety_cache
                l1_md = get_l1_raw_md()
                init_safety_cache()  # 同时把表行数写入 safety 缓存
            except Exception as e:
                l1_md = f"（加载 L1 索引失败: {e}）"
            prompt = prompt.replace("{l1_table_index}", l1_md)

        return prompt

    def _format_tool_list(self) -> str:
        """将工具列表格式化为可读描述。"""
        if not self.tools:
            return "（无可用工具）"
        lines = []
        for t in self.tools:
            desc = t.description.split("\n")[0]
            lines.append(f"- {t.name}: {desc}")
        return "\n".join(lines)

    def compile(self, **kwargs):
        """编译状态图。"""
        graph = self.build_graph()
        self._compiled = graph.compile(**kwargs)
        return self._compiled

    @property
    def graph(self):
        """获取已编译的图。"""
        if self._compiled is None:
            self.compile()
        return self._compiled

    def chat(self, user_input: str, thread_id: str = "default", **kwargs) -> str:
        """与 Agent 对话（非流式，等待完整响应）。"""
        config = {"configurable": {"thread_id": thread_id}}
        result = self.graph.invoke(
            {"messages": [HumanMessage(content=user_input)]},
            config=config,
        )
        return result["messages"][-1].content

    def _extract_text(self, content) -> str:
        """提取消息内容为纯文本，兼容 str 和 Anthropic list 格式。自动跳过 thinking 块，避免与 reasoning 重复。"""
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts = []
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") == "thinking":  # 跳过 thinking 块
                        continue
                    parts.append(block.get("text", ""))
                elif isinstance(block, str):
                    parts.append(block)
            return "".join(parts)
        return str(content) if content else ""

    def _extract_reasoning(self, msg) -> str:
        """提取 LLM 思考/推理内容。

        兼容两种格式：
          - OpenAI/DeepSeek: additional_kwargs["reasoning_content"]
          - Anthropic extended thinking: content list 中 type=thinking 的块
        """
        # OpenAI / DeepSeek 格式
        if hasattr(msg, "additional_kwargs"):
            rc = msg.additional_kwargs.get("reasoning_content", "")
            if rc:
                return rc
        # Anthropic 格式：content list 中的 thinking 块
        content = getattr(msg, "content", None)
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "thinking":
                    return block.get("thinking", "")
        return ""

    def stream_chat(self, user_input: str, thread_id: str = "default"):
        """流式对话 - 逐 token 输出，同时显示工具调用过程。

        Yields:
            {"type": "reasoning",  "content": "..."}            — LLM 思考过程（增量）
            {"type": "tool_start", "id": "...", "name": "..."}  — 工具调用开始（立即）
            {"type": "tool_call",  "id": "...", "name": "...", "args": {...}}  — 工具调用完整参数
            {"type": "tool_result","id": "...", "name": "...", "content": "..."}  — 工具返回结果
            {"type": "token",      "content": "..."}            — AI 回复文本增量

        混合模式策略：
          - messages 模式：
              * tool_call_chunks 首次有 name 时立即 yield tool_start（无需等待 args 完整）
              * reasoning_content / thinking 块 → yield reasoning（增量）
              * AI 文本 chunk → yield token
          - updates 模式：
              * LLM 节点完成 → yield tool_call（含完整 args）更新已有记录
              * 工具节点完成 → yield tool_result
        """
        config = {"configurable": {"thread_id": thread_id}}
        input_data = {"messages": [HumanMessage(content=user_input)]}

        try:
            emitted_starts: set[str] = set()  # 已发出 tool_start 的 id 集合

            for mode, data in self.graph.stream(
                input_data,
                config=config,
                stream_mode=["messages", "updates"],
            ):
                if mode == "messages":
                    msg, _metadata = data

                    # 1. Reasoning 内容（DeepSeek thinking 模式）
                    reasoning = self._extract_reasoning(msg)
                    if reasoning:
                        yield {"type": "reasoning", "content": reasoning}

                    # 2. 工具调用首次出现时立即通知（name 非空的第一个 chunk）
                    for tc_chunk in getattr(msg, "tool_call_chunks", []) or []:
                        name = tc_chunk.get("name", "")
                        tc_id = tc_chunk.get("id") or f"idx_{tc_chunk.get('index', 0)}"
                        if name and tc_id not in emitted_starts:
                            emitted_starts.add(tc_id)
                            yield {"type": "tool_start", "id": tc_id, "name": name}

                    # 3. AI 文本 token（跳过 ToolMessage）
                    if hasattr(msg, "tool_call_id") and msg.tool_call_id:
                        continue
                    if hasattr(msg, "content") and msg.content:
                        text = self._extract_text(msg.content)
                        if text:
                            yield {"type": "token", "content": text}

                elif mode == "updates":
                    # 节点完成：输出完整的 tool_call / tool_result
                    for _node_name, node_data in data.items():
                        if not isinstance(node_data, dict):
                            continue
                        msgs = node_data.get("messages", [])
                        if not msgs:
                            continue
                        last = msgs[-1]
                        if hasattr(last, "tool_calls") and last.tool_calls:
                            for tc in last.tool_calls:
                                yield {
                                    "type": "tool_call",
                                    "id": tc.get("id", ""),
                                    "name": tc.get("name", ""),
                                    "args": tc.get("args", {}),
                                }
                        elif hasattr(last, "tool_call_id") and last.tool_call_id:
                            yield {
                                "type": "tool_result",
                                "id": last.tool_call_id,
                                "name": getattr(last, "name", ""),
                                "content": self._extract_text(last.content),
                            }
        except Exception:
            # 某些图结构不支持 stream_mode 列表，退回节点级流式
            for event in self.graph.stream(input_data, config=config):
                for node_name, node_data in event.items():
                    msgs = node_data.get("messages", []) if isinstance(node_data, dict) else []
                    if msgs:
                        last = msgs[-1]
                        if hasattr(last, "tool_calls") and last.tool_calls:
                            for tc in last.tool_calls:
                                yield {"type": "tool_call", "id": tc.get("id", ""), "name": tc.get("name", ""), "args": tc.get("args", {})}
                        elif hasattr(last, "tool_call_id"):
                            yield {"type": "tool_result", "id": last.tool_call_id, "name": getattr(last, "name", ""), "content": self._extract_text(last.content)}
                        elif hasattr(last, "content") and last.content:
                            text = self._extract_text(last.content)
                            if text:
                                yield {"type": "token", "content": text}
    def get_info(self) -> str:
        """获取 Agent 描述信息。"""
        return f"[{self.config.type}] {self.config.name} - {self.config.description}"
