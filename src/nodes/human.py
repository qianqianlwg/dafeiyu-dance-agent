"""人工确认节点 - 等待用户确认。"""

from src.utils import get_logger


class HumanNode:
    """人工确认节点：展示信息并等待用户确认。"""

    def __init__(self):
        self.logger = get_logger()

    def __call__(self, state: dict) -> dict:
        self.logger.separator("=")
        self.logger.info("⚠️  需要人工确认")
        self.logger.separator("=")

        tool_results = state.get("tool_results", [])
        if tool_results:
            last = tool_results[-1]
            self.logger.info(f"最后执行：{last['tool']}")
            self.logger.info(f"结果：{last['result']}")

        try:
            response = input("继续执行？(y/n): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            response = "n"

        confirmed = response in ("y", "yes", "是", "")
        return {"need_human_confirm": False}
