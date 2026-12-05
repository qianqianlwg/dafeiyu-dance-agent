"""Agent 工厂 - 根据配置创建对应类型的 Agent 实例。"""

from src.config.loader import ConfigLoader, AgentConfig
from src.llm.client import LLMClient
from src.tools.registry import get_tool_registry
from src.utils import get_logger

from .base import BaseAgent
from .simple_agent import SimpleAgent
from .react_agent import ReActAgent
from .chat_agent import ChatAgent
from .planner_agent import PlannerAgent


# Agent 类型注册表
_AGENT_TYPES: dict[str, type[BaseAgent]] = {
    "simple": SimpleAgent,
    "react": ReActAgent,
    "chat": ChatAgent,
    "planner": PlannerAgent,
}


class AgentFactory:
    """根据 AgentConfig + ConfigLoader 创建 Agent 实例。"""

    def __init__(self, config_loader: ConfigLoader):
        self._loader = config_loader
        self._logger = get_logger()

    def create(self, agent_name: str) -> BaseAgent:
        """根据 Agent 名称创建 Agent。

        Args:
            agent_name: agent_configs/ 下的配置文件名（不含 .yaml）
        """
        config = self._loader.get_agent(agent_name)
        self._logger.debug(f"创建 Agent: {config.name} (type={config.type})")

        if config.type == "dance":
            from .dance_agent import DanceAgent
            return DanceAgent.from_config(config, self._loader.get_model_provider(config.model.provider))

        # 1. 获取 Agent 类
        if config.type not in _AGENT_TYPES:
            available = ", ".join(_AGENT_TYPES.keys())
            raise ValueError(f"不支持的 Agent 类型: '{config.type}'，可用: {available}")

        agent_cls = _AGENT_TYPES[config.type]

        # 2. 通过 LLMClient 创建 LLM
        provider_config = self._loader.get_model_provider(config.model.provider)
        client = LLMClient(provider_config)
        llm = client.create_from_agent_model(config.model)

        # 3. 获取工具
        registry = get_tool_registry()
        tools = registry.get_by_names(config.tools) if config.tools else []

        # 4. 创建并编译 Agent
        agent = agent_cls(config=config, llm=llm, tools=tools)
        agent.compile()

        self._logger.debug(f"Agent '{config.name}' 创建完成，工具: {config.tools}")
        return agent

    @staticmethod
    def register_type(name: str, agent_cls: type[BaseAgent]):
        """注册自定义 Agent 类型。"""
        _AGENT_TYPES[name] = agent_cls

    @staticmethod
    def available_types() -> list[str]:
        """列出所有可用的 Agent 类型。"""
        return list(_AGENT_TYPES.keys())

