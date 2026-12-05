"""LLM API 客户端 - 统一的模型调用入口。

所有与 LLM API 的交互都通过此客户端，不直接在业务代码中创建 LLM 实例。
"""

from langchain_core.language_models import BaseChatModel

from src.config.loader import ModelProviderConfig, AgentModelConfig, ModelInfo
from src.utils import get_logger


class LLMClient:
    """统一 LLM API 客户端。

    根据模型提供商配置创建 LLM 实例，封装所有 API 调用细节。
    """

    def __init__(self, provider_config: ModelProviderConfig):
        self._provider_config = provider_config
        self._logger = get_logger()

    @property
    def provider_name(self) -> str:
        return self._provider_config.name

    @property
    def protocol(self) -> str:
        return self._provider_config.provider

    def _find_model_info(self, model_name: str) -> ModelInfo | None:
        """从提供商配置中查找对应的 ModelInfo。"""
        for m in self._provider_config.available_models:
            if m.name == model_name:
                return m
        return None

    def create_llm(
        self,
        model_name: str = "",
        temperature: float = 0,
        model_info: ModelInfo | None = None,
    ) -> BaseChatModel:
        """创建 LLM 实例。

        Args:
            model_name: 选择 ID（对应 models.yaml 的 name 字段），留空使用默认
            temperature: 温度（会被 model_info 覆盖）
            model_info: 直接传入 ModelInfo 对象（优先级最高）
        """
        # 查找 ModelInfo
        if model_info is None:
            name = model_name or self._provider_config.default_model
            model_info = self._find_model_info(name)

        if model_info:
            api_model = model_info.api_model_name
            temp = model_info.temperature
            thinking = model_info.thinking_enabled
            effort = model_info.effort
        else:
            api_model = model_name or self._provider_config.default_model
            temp = temperature
            thinking = False
            effort = "high"

        api_key = self._provider_config.api_key
        base_url = self._provider_config.base_url

        if not api_key:
            raise ValueError(
                f"API Key 未配置。请在 .env 中设置 {self._provider_config.api_key_env}"
            )

        mode = "思考" if thinking else "非思考"
        self._logger.debug(
            f"创建 LLM: {api_model} [{mode}] protocol={self.protocol}"
        )

        if self.protocol == "anthropic":
            return self._create_anthropic(api_model, temp, api_key, base_url, thinking, effort)
        elif self.protocol == "openai":
            return self._create_openai(api_model, temp, api_key, base_url, thinking, effort)
        else:
            raise ValueError(f"不支持的 API 协议: {self.protocol}")

    def _create_anthropic(
        self, model: str, temperature: float,
        api_key: str, base_url: str,
        thinking: bool, effort: str,
    ) -> BaseChatModel:
        """创建 Anthropic 协议 LLM。

        思考模式通过 model_kwargs 传入 output_config（DeepSeek Anthropic 格式）。
        非思考模式不传 output_config，默认行为由 API 决定。
        """
        from langchain_anthropic import ChatAnthropic

        kwargs = dict(
            model=model,
            api_key=api_key,
            base_url=base_url or None,
            temperature=temperature,
        )

        if thinking:
            # 思考模式：作为顶层参数传入 output_config（避免 model_kwargs 警告）
            kwargs["output_config"] = {"effort": effort}
        # else：非思考不传额外参数（API 行为取决于默认设置）

        return ChatAnthropic(**kwargs)

    def _create_openai(
        self, model: str, temperature: float,
        api_key: str, base_url: str,
        thinking: bool, effort: str,
    ) -> BaseChatModel:
        """创建 OpenAI 协议 LLM。

        思考模式通过 model_kwargs 的 extra_body 传入。
        """
        from langchain_openai import ChatOpenAI

        kwargs = dict(
            model=model,
            api_key=api_key,
            base_url=base_url or None,
            temperature=temperature,
        )

        if thinking:
            kwargs["model_kwargs"] = {
                "reasoning_effort": effort,
                "extra_body": {"thinking": {"type": "enabled"}},
            }
        else:
            kwargs["model_kwargs"] = {
                "extra_body": {"thinking": {"type": "disabled"}},
            }

        return ChatOpenAI(**kwargs)

    def create_llm_with_tools(
        self,
        tools: list,
        model_name: str = "",
        temperature: float = 0,
    ) -> BaseChatModel:
        """创建绑定了工具的 LLM 实例。"""
        llm = self.create_llm(model_name=model_name, temperature=temperature)
        if tools:
            return llm.bind_tools(tools)
        return llm

    def create_from_agent_model(
        self,
        agent_model: AgentModelConfig,
    ) -> BaseChatModel:
        """根据 Agent 的 model 配置创建 LLM。"""
        model_info = self._find_model_info(agent_model.model_name)
        return self.create_llm(
            model_name=agent_model.model_name,
            temperature=agent_model.temperature,
            model_info=model_info,
        )
