"""工具注册表 - 统一管理所有可用工具。"""


class ToolRegistry:
    """工具注册表，按名称管理工具。"""

    def __init__(self):
        self._tools: dict = {}

    def register(self, name: str, tool_func):
        """注册一个工具。"""
        self._tools[name] = tool_func

    def get(self, name: str):
        """按名称获取工具。"""
        if name not in self._tools:
            available = ", ".join(self._tools.keys())
            raise ValueError(f"工具 '{name}' 不存在，可用: {available}")
        return self._tools[name]

    def get_by_names(self, names: list[str]) -> list:
        """批量按名称获取工具（用于 Agent 配置）。"""
        return [self.get(name) for name in names]

    def get_all(self) -> list:
        """获取所有已注册的工具。"""
        return list(self._tools.values())

    def list_names(self) -> list[str]:
        """列出所有工具名称。"""
        return list(self._tools.keys())


# 全局工具注册表
_registry = ToolRegistry()


def get_tool_registry() -> ToolRegistry:
    """获取全局工具注册表。"""
    return _registry
