"""工具执行节点 - 执行 LLM 请求的工具调用。"""

from langchain_core.messages import ToolMessage

from src.utils import get_logger


class ToolExecutorNode:
    """工具执行节点：根据 LLM 的 tool_calls 执行对应工具。"""

    def __init__(self, tools: list):
        self.tools = {t.name: t for t in tools}
        self.logger = get_logger()

    def __call__(self, state: dict) -> dict:
        last_message = state["messages"][-1]

        if not hasattr(last_message, "tool_calls") or not last_message.tool_calls:
            return state

        tool_messages = []
        tool_results = []

        for tool_call in last_message.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            self.logger.step("🔧", f"调用工具: {tool_name}", f"参数: {tool_args}")

            tool_func = self.tools.get(tool_name)
            if not tool_func:
                msg = f"工具 {tool_name} 不存在"
                tool_messages.append(ToolMessage(content=msg, tool_call_id=tool_call["id"]))
                tool_results.append({"tool": tool_name, "args": tool_args, "result": msg, "success": False})
                continue

            try:
                result = tool_func.invoke(tool_args)
                self.logger.step("✅", f"工具返回: {tool_name}", str(result)[:100])
                tool_messages.append(ToolMessage(content=result, tool_call_id=tool_call["id"]))
                tool_results.append({"tool": tool_name, "args": tool_args, "result": result, "success": True})
            except Exception as e:
                error_msg = f"工具执行错误：{e}"
                self.logger.step("❌", f"工具失败: {tool_name}", error_msg)
                tool_messages.append(ToolMessage(content=error_msg, tool_call_id=tool_call["id"]))
                tool_results.append({"tool": tool_name, "args": tool_args, "result": str(e), "success": False})

        result = {"messages": tool_messages}

        # 如果状态有 tool_results，追加
        if "tool_results" in state:
            result["tool_results"] = state["tool_results"] + tool_results

        return result
