"""Agent 状态定义 - 为不同类型的 Agent 定义不同的状态结构。"""

from typing import Annotated, TypedDict

from langgraph.graph.message import MessagesState, add_messages


# ==============================================================
# SimpleAgent 状态 - 最简单的消息列表
# ==============================================================
class SimpleState(MessagesState):
    """简单状态，仅包含消息列表。等价于 {messages: Annotated[list, add_messages]}"""
    pass


# ==============================================================
# ReActAgent 状态 - 包含推理追踪信息
# ==============================================================
class ReActState(TypedDict):
    """ReAct Agent 状态 - 带推理历史和工具追踪。"""
    messages: Annotated[list, add_messages]
    tool_results: list                     # 工具执行结果记录
    step_count: int                        # 当前步数
    need_human_confirm: bool               # 是否需要人工确认


# ==============================================================
# ChatAgent 状态 - 多轮对话 + 记忆管理
# ==============================================================
class ChatState(TypedDict):
    """Chat Agent 状态 - 支持多轮对话记忆。"""
    messages: Annotated[list, add_messages]
    session_id: str                        # 会话 ID
    turn_count: int                        # 对话轮次


# ==============================================================
# PlannerAgent 状态 - 计划 + 执行追踪
# ==============================================================
class PlannerState(TypedDict):
    """Planner Agent 状态 - 计划制定与执行。"""
    messages: Annotated[list, add_messages]
    plan: list[str]                        # 执行计划步骤列表
    current_step: int                      # 当前执行到第几步
    step_results: list[str]                # 每步执行结果
    plan_complete: bool                    # 计划是否完成
