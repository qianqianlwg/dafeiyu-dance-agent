"""ReActAgent - 多步推理 Agent，带验证和人工确认。

图结构：
  START -> reasoner -> [条件]
                        ├─ 需要工具 -> tools -> validator -> [条件] -> reasoner
                        ├─ 需要确认 -> human -> END
                        └─ 完成 -> END
"""

from typing import Literal

from langgraph.graph import START, END, StateGraph
from langgraph.checkpoint.memory import MemorySaver

from src.state.agent_state import ReActState
from src.nodes.reasoner import ReasonerNode
from src.nodes.tool_executor import ToolExecutorNode
from src.nodes.validator import ValidatorNode
from src.nodes.human import HumanNode

from .base import BaseAgent


class ReActAgent(BaseAgent):
    """高级 ReAct Agent：5 个节点，带验证、人工确认。"""

    def build_graph(self) -> StateGraph:
        prompt = self._resolve_prompt()
        llm_with_tools = self.llm.bind_tools(self.tools) if self.tools else self.llm
        max_steps = self.config.strategy.max_steps

        reasoner = ReasonerNode(llm_with_tools, prompt)
        tool_executor = ToolExecutorNode(self.tools)
        validator = ValidatorNode()
        human = HumanNode()

        def should_continue(state: dict) -> Literal["tools", "human", "__end__"]:
            last_message = state["messages"][-1]
            if state.get("step_count", 0) >= max_steps:
                self.logger.warn(f"达到最大步数限制 ({max_steps})，自动结束")
                return "__end__"
            if hasattr(last_message, "tool_calls") and last_message.tool_calls:
                return "tools"
            if state.get("need_human_confirm"):
                return "human"
            return "__end__"

        def after_validator(state: dict) -> Literal["human", "reasoner"]:
            if state.get("need_human_confirm"):
                return "human"
            return "reasoner"

        graph = StateGraph(ReActState)
        graph.add_node("reasoner", reasoner)
        graph.add_node("tools", tool_executor)
        graph.add_node("validator", validator)
        graph.add_node("human", human)

        graph.add_edge(START, "reasoner")
        graph.add_conditional_edges("reasoner", should_continue)
        graph.add_edge("tools", "validator")
        graph.add_conditional_edges("validator", after_validator)
        graph.add_edge("human", END)

        return graph

    def compile(self, **kwargs):
        graph = self.build_graph()
        checkpointer = MemorySaver()
        self._compiled = graph.compile(checkpointer=checkpointer)
        return self._compiled
