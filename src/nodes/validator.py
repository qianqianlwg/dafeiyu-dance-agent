"""验证节点 - 检查工具执行结果。"""

from src.utils import get_logger


class ValidatorNode:
    """验证节点：检查最近的工具执行是否有失败。"""

    def __init__(self):
        self.logger = get_logger()

    def __call__(self, state: dict) -> dict:
        # 检查最近的工具执行结果
        tool_results = state.get("tool_results", [])
        if tool_results:
            recent = tool_results[-1]
            if not recent.get("success", True):
                self.logger.step("⚠️", "工具执行有失败，标记需人工确认")
                return {"need_human_confirm": True}

        return {"need_human_confirm": False}
