"""ChatAgent - 多轮对话 Agent，带上下文记忆管理。

图结构：START -> agent -> [条件] -> tools -> agent -> END
特点：使用 MemorySaver 检查点实现跨轮次的对话记忆。
"""

from langgraph.graph import START, StateGraph
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import ToolNode, tools_condition

from src.state.agent_state import ChatState
from src.nodes.reasoner import ReasonerNode

from .base import BaseAgent


class ChatAgent(BaseAgent):
    """多轮对话 Agent：支持上下文记忆，跨轮次保持对话连贯。"""

    def build_graph(self) -> StateGraph:
        prompt = self._resolve_prompt()
        llm_with_tools = self.llm.bind_tools(self.tools) if self.tools else self.llm

        reasoner = ReasonerNode(llm_with_tools, prompt)

        graph = StateGraph(ChatState)
        graph.add_node("agent", reasoner)
        graph.add_node("tools", ToolNode(self.tools))

        graph.add_edge(START, "agent")
        graph.add_conditional_edges("agent", tools_condition)
        graph.add_edge("tools", "agent")

        return graph

    def compile(self, **kwargs):
        """ChatAgent 默认启用检查点（多轮对话记忆）。"""
        graph = self.build_graph()
        checkpointer = MemorySaver()
        self._compiled = graph.compile(checkpointer=checkpointer)
        return self._compiled

    def chat(self, user_input: str, thread_id: str = "default", **kwargs) -> str:
        """多轮对话 - 使用 thread_id 隔离会话。"""
        config = {"configurable": {"thread_id": thread_id}}

        from langchain_core.messages import HumanMessage

        result = self.graph.invoke(
            {"messages": [HumanMessage(content=user_input)]},
            config=config,
        )

        # 更新轮次计数
        turn_count = result.get("turn_count", 0)
        self.logger.debug(f"对话轮次: {turn_count}")

        return result["messages"][-1].content
