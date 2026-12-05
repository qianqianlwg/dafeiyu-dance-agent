"""PlannerAgent - 先规划后执行的 Agent。

图结构：
  START -> planner -> executor -> [条件]
                                   ├─ 有工具调用 -> tools -> executor（循环）
                                   ├─ 未完成 -> checker -> executor（循环）
                                   └─ 已完成 -> END
"""

from typing import Literal

from langgraph.graph import START, END, StateGraph
from langgraph.checkpoint.memory import MemorySaver

from src.state.agent_state import PlannerState
from src.nodes.planner_nodes import PlannerNode, StepExecutorNode, PlanCheckerNode
from src.nodes.tool_executor import ToolExecutorNode

from .base import BaseAgent


class PlannerAgent(BaseAgent):
    """规划执行 Agent：先制定计划，再逐步执行。"""

    def build_graph(self) -> StateGraph:
        prompt = self._resolve_prompt()
        llm_with_tools = self.llm.bind_tools(self.tools) if self.tools else self.llm

        planner = PlannerNode(self.llm)
        executor = StepExecutorNode(llm_with_tools, prompt)
        checker = PlanCheckerNode()
        tool_executor = ToolExecutorNode(self.tools)

        def after_executor(state: dict) -> Literal["tools", "checker", "__end__"]:
            """执行器之后的路由。"""
            last_message = state["messages"][-1]
            # 如果有工具调用，先执行工具
            if hasattr(last_message, "tool_calls") and last_message.tool_calls:
                return "tools"
            # 计划完成
            if state.get("plan_complete", False):
                return "__end__"
            return "checker"

        def after_checker(state: dict) -> Literal["executor", "__end__"]:
            """检查后的路由。"""
            if state.get("plan_complete", False):
                return "__end__"
            return "executor"

        graph = StateGraph(PlannerState)
        graph.add_node("planner", planner)
        graph.add_node("executor", executor)
        graph.add_node("tools", tool_executor)
        graph.add_node("checker", checker)

        graph.add_edge(START, "planner")
        graph.add_edge("planner", "executor")
        graph.add_conditional_edges("executor", after_executor)
        graph.add_edge("tools", "executor")       # 工具执行完回到 executor
        graph.add_conditional_edges("checker", after_checker)

        return graph

    def compile(self, **kwargs):
        graph = self.build_graph()
        checkpointer = MemorySaver()
        self._compiled = graph.compile(checkpointer=checkpointer)
        return self._compiled
