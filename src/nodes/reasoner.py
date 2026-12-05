"""推理节点 - 调用 LLM 进行推理。"""

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import SystemMessage

from src.utils import get_logger


class ReasonerNode:
    """推理节点：调用 LLM 进行推理，决定下一步动作。"""

    def __init__(self, llm: BaseChatModel, system_prompt: str):
        self.llm = llm
        self.system_prompt = system_prompt
        self.logger = get_logger()

    def __call__(self, state: dict) -> dict:
        messages = [SystemMessage(content=self.system_prompt)] + state["messages"]
        self.logger.debug(f"推理节点：输入 {len(messages)} 条消息")

        response = self.llm.invoke(messages)

        result = {"messages": [response]}

        # 如果状态有 step_count，递增
        if "step_count" in state:
            result["step_count"] = state["step_count"] + 1

        return result
