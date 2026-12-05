"""Planner 节点 - 用于 Plan-and-Execute 模式。"""

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from src.utils import get_logger


class PlannerNode:
    """规划节点：制定或调整执行计划。"""

    def __init__(self, llm: BaseChatModel):
        self.llm = llm
        self.logger = get_logger()

    def __call__(self, state: dict) -> dict:
        plan = state.get("plan", [])
        plan_complete = state.get("plan_complete", False)

        # 如果上一轮计划已完成，需要为新的用户输入重新规划
        last_msg = state["messages"][-1] if state.get("messages") else None
        need_new_plan = (not plan) or plan_complete or (
            last_msg and isinstance(last_msg, HumanMessage)
        )

        if need_new_plan:
            # 制定新计划
            self.logger.step("📋", "制定执行计划...")
            user_msg = last_msg.content if last_msg else ""
            planning_prompt = f"""请为以下任务制定一个分步执行计划。
每个步骤独占一行，格式为 "步骤N: 具体操作"。只输出计划步骤，不要其他内容。
如果是简单的问候或问题，只需一步 "步骤1: 直接回答用户"。

任务：{user_msg}"""

            response = self.llm.invoke([HumanMessage(content=planning_prompt)])
            plan_text = response.content
            if isinstance(plan_text, list):
                plan_text = "".join(str(c) for c in plan_text)

            # 解析计划
            steps = []
            for line in plan_text.strip().split("\n"):
                line = line.strip()
                if line and ("步骤" in line or ":" in line or "：" in line):
                    steps.append(line)
                elif line and len(steps) == 0:
                    steps.append(line)

            if not steps:
                steps = [plan_text.strip()]

            self.logger.step("📋", f"计划制定完成，共 {len(steps)} 步")
            for i, s in enumerate(steps, 1):
                self.logger.verbose(f"  [{i}] {s}")

            return {
                "plan": steps,
                "current_step": 0,
                "step_results": [],
                "plan_complete": False,
            }
        else:
            return {}


class StepExecutorNode:
    """步骤执行节点：执行计划中的当前步骤。"""

    def __init__(self, llm: BaseChatModel, system_prompt: str):
        self.llm = llm
        self.system_prompt = system_prompt
        self.logger = get_logger()

    def __call__(self, state: dict) -> dict:
        plan = state.get("plan", [])
        current_step = state.get("current_step", 0)
        step_results = state.get("step_results", [])

        if current_step >= len(plan):
            return {"plan_complete": True}

        step = plan[current_step]
        self.logger.step("▶️", f"执行步骤 {current_step + 1}/{len(plan)}", step)

        # 构建上下文：之前步骤的结果
        context = ""
        if step_results:
            context = "\n已完成的步骤结果：\n"
            for i, r in enumerate(step_results):
                context += f"步骤 {i + 1}: {r}\n"

        messages = [
            SystemMessage(content=self.system_prompt),
        ] + state["messages"]

        if context:
            messages.append(HumanMessage(content=f"{context}\n请执行当前步骤：{step}"))
        else:
            messages.append(HumanMessage(content=f"请执行当前步骤：{step}"))

        response = self.llm.invoke(messages)

        # 检查是否有工具调用
        if hasattr(response, "tool_calls") and response.tool_calls:
            return {"messages": [response]}

        # 直接得到结果
        new_results = step_results + [response.content[:200]]
        return {
            "messages": [response],
            "current_step": current_step + 1,
            "step_results": new_results,
            "plan_complete": (current_step + 1) >= len(plan),
        }


class PlanCheckerNode:
    """计划检查节点：检查执行进度，决定是否继续。"""

    def __init__(self):
        self.logger = get_logger()

    def __call__(self, state: dict) -> dict:
        plan = state.get("plan", [])
        current_step = state.get("current_step", 0)
        plan_complete = state.get("plan_complete", False)

        if plan_complete or current_step >= len(plan):
            self.logger.step("🏁", "计划执行完毕")
            return {"plan_complete": True}

        self.logger.verbose(f"进度：{current_step}/{len(plan)}")
        return {"plan_complete": False}
