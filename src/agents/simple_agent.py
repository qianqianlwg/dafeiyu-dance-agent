"""SimpleAgent - 最基础的工具调用 Agent。

图结构：START -> agent -> [条件] -> tools -> agent -> END
"""

from typing import Literal

from langchain_core.language_models import BaseChatModel
from langgraph.graph import START, END, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from src.state.agent_state import SimpleState
from src.nodes.reasoner import ReasonerNode

from .base import BaseAgent


class SimpleAgent(BaseAgent):
    """简单 Agent：2 个节点的基础工具调用循环。"""

    def build_graph(self) -> StateGraph:
        prompt = self._resolve_prompt()
        llm_with_tools = self.llm.bind_tools(self.tools) if self.tools else self.llm

        reasoner = ReasonerNode(llm_with_tools, prompt)

        graph = StateGraph(SimpleState)
        graph.add_node("agent", reasoner)
        graph.add_node("tools", ToolNode(self.tools))

        graph.add_edge(START, "agent")
        graph.add_conditional_edges("agent", tools_condition)
        graph.add_edge("tools", "agent")

        return graph
