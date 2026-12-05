"""统一配置加载器 - 加载 models.yaml 和 agent_configs/*.yaml。

启动时调用此模块加载所有配置，后续模块通过此处获取配置信息。
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .settings import PROJECT_ROOT


# ==============================================================
# 模型配置数据结构
# ==============================================================

@dataclass
class ModelInfo:
    """单个模型信息。"""
    name: str                                    # 选择/显示用的 ID（唯一）
    api_model: str = ""                          # 实际传给 API 的模型名，留空则同 name
    description: str = ""
    temperature: float = 0
    thinking_enabled: bool = False               # 是否开启思考模式
    effort: str = "high"                         # 思考强度：high / max（仅 thinking_enabled=True 时生效）

    @property
    def api_model_name(self) -> str:
        """实际调用 API 时使用的模型名。"""
        return self.api_model or self.name


@dataclass
class ModelProviderConfig:
    """一个模型提供商的配置。"""
    name: str                                    # 显示名
    provider: str                                # 协议：anthropic / openai
    api_key_env: str = ""                        # API Key 环境变量名
    base_url_env: str = ""                       # Base URL 环境变量名
    default_model: str = ""                      # 默认模型名
    available_models: list[ModelInfo] = field(default_factory=list)

    @property
    def api_key(self) -> str:
        """从环境变量读取 API Key。"""
        return os.getenv(self.api_key_env, "")

    @property
    def base_url(self) -> str:
        """从环境变量读取 Base URL。"""
        return os.getenv(self.base_url_env, "")


# ==============================================================
# Agent 配置数据结构
# ==============================================================

@dataclass
class AgentModelConfig:
    """Agent 中的模型引用配置。"""
    provider: str = ""                           # 引用 models.yaml 中的提供商 key
    model_name: str = ""                         # 具体模型名
    temperature: float = 0
    fallback_model_names: list[str] = field(default_factory=list)


@dataclass
class AgentStrategyConfig:
    """Agent 策略配置。"""
    max_steps: int = 10
    enable_verbose: bool = False
    enable_human_confirm: bool = False
    memory_type: str = "buffer_window"
    memory_window: int = 10


@dataclass
class SubAgentRef:
    """子 Agent 引用（预留）。"""
    name: str = ""
    config: str = ""
    description: str = ""


@dataclass
class AgentConfig:
    """完整的 Agent 配置。"""
    # 基本信息
    name: str = ""
    description: str = ""
    type: str = "simple"                         # simple / react / chat / planner

    # 模型
    model: AgentModelConfig = field(default_factory=AgentModelConfig)

    # 提示词（支持 {tool_descriptions} 占位符）
    system_prompt: str = ""
    prompt_config: dict = field(default_factory=dict)

    # 策略
    strategy: AgentStrategyConfig = field(default_factory=AgentStrategyConfig)

    # 工具列表（名称）
    tools: list[str] = field(default_factory=list)

    # 子 Agent（预留）
    sub_agents: list[SubAgentRef] = field(default_factory=list)


# ==============================================================
# 配置加载器
# ==============================================================

class ConfigLoader:
    """统一配置加载器 - 加载 models.yaml 和 agent_configs/*.yaml。"""

    def __init__(
        self,
        models_path: str | Path | None = None,
        agents_dir: str | Path | None = None,
    ):
        self.models_path = Path(models_path or PROJECT_ROOT / "models.yaml")
        self.agents_dir = Path(agents_dir or PROJECT_ROOT / "agent_configs")

        self._model_providers: dict[str, ModelProviderConfig] = {}
        self._default_provider: str = ""
        self._agents: dict[str, AgentConfig] = {}

    # ----------------------------------------------------------
    # 加载模型配置
    # ----------------------------------------------------------
    def load_models(self) -> dict[str, ModelProviderConfig]:
        """加载 models.yaml。"""
        if not self.models_path.exists():
            raise FileNotFoundError(f"模型配置文件不存在: {self.models_path}")

        with open(self.models_path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f)

        for key, val in raw.get("models", {}).items():
            models = []
            for m in val.get("available_models", []):
                models.append(ModelInfo(
                    name=m.get("name", ""),
                    api_model=m.get("api_model", ""),
                    description=m.get("description", ""),
                    temperature=m.get("temperature", 0),
                    thinking_enabled=m.get("thinking_enabled", False),
                    effort=m.get("effort", "high"),
                ))
            self._model_providers[key] = ModelProviderConfig(
                name=val.get("name", key),
                provider=val.get("provider", "anthropic"),
                api_key_env=val.get("api_key_env", ""),
                base_url_env=val.get("base_url_env", ""),
                default_model=val.get("default_model", ""),
                available_models=models,
            )

        self._default_provider = raw.get("default_model_provider", "")
        return self._model_providers

    def get_model_provider(self, name: str = "") -> ModelProviderConfig:
        """获取模型提供商配置。留空返回默认。"""
        if not self._model_providers:
            self.load_models()
        key = name or self._default_provider
        if key not in self._model_providers:
            available = ", ".join(self._model_providers.keys())
            raise ValueError(f"模型提供商 '{key}' 不存在，可用: {available}")
        return self._model_providers[key]

    # ----------------------------------------------------------
    # 加载 Agent 配置
    # ----------------------------------------------------------
    def load_agents(self) -> dict[str, AgentConfig]:
        """扫描 agent_configs/ 目录，加载所有 .yaml 文件。"""
        if not self.agents_dir.exists():
            raise FileNotFoundError(f"Agent 配置目录不存在: {self.agents_dir}")

        self._agents = {}
        for yaml_file in sorted(self.agents_dir.glob("*.yaml")):
            key = yaml_file.stem  # 文件名（不含扩展名）作为 key
            self._agents[key] = self._parse_agent_config(yaml_file)

        return self._agents

    def _parse_agent_config(self, path: Path) -> AgentConfig:
        """解析单个 Agent YAML 配置文件。"""
        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f)

        agent_section = raw.get("agent", {})
        model_section = raw.get("model", {})
        prompt_section = raw.get("prompt", {})
        strategy_section = raw.get("strategy", {})
        tools_section = raw.get("tools", [])
        sub_agents_section = raw.get("sub_agents", [])

        # 解析子 Agent 引用
        sub_agents = []
        if sub_agents_section:
            for sa in sub_agents_section:
                if isinstance(sa, dict):
                    sub_agents.append(SubAgentRef(
                        name=sa.get("name", ""),
                        config=sa.get("config", ""),
                        description=sa.get("description", ""),
                    ))

        fallbacks = model_section.get("fallback_model_names", [])
        if not isinstance(fallbacks, list) or any(not isinstance(name, str) or not name.strip() for name in fallbacks):
            raise ValueError('fallback_model_names 必须是按优先级排列的模型名称列表')

        return AgentConfig(
            name=agent_section.get("name", ""),
            description=agent_section.get("description", ""),
            type=agent_section.get("type", "simple"),
            model=AgentModelConfig(
                provider=model_section.get("provider", self._default_provider),
                model_name=model_section.get("model_name", ""),
                temperature=model_section.get("temperature", 0),
                fallback_model_names=fallbacks,
            ),
            system_prompt=prompt_section.get("system", ""),
            prompt_config=prompt_section,
            strategy=AgentStrategyConfig(
                max_steps=strategy_section.get("max_steps", 10),
                enable_verbose=strategy_section.get("enable_verbose", False),
                enable_human_confirm=strategy_section.get("enable_human_confirm", False),
                memory_type=strategy_section.get("memory_type", "buffer_window"),
                memory_window=strategy_section.get("memory_window", 10),
            ),
            tools=tools_section or [],
            sub_agents=sub_agents,
        )

    def get_agent(self, name: str) -> AgentConfig:
        """获取指定 Agent 配置。"""
        if not self._agents:
            self.load_agents()
        if name not in self._agents:
            available = ", ".join(self._agents.keys())
            raise ValueError(f"Agent '{name}' 不存在，可用: {available}")
        return self._agents[name]

    def list_agents(self) -> list[tuple[str, AgentConfig]]:
        """列出所有可用 Agent。"""
        if not self._agents:
            self.load_agents()
        return list(self._agents.items())

    # ----------------------------------------------------------
    # 一次性加载全部
    # ----------------------------------------------------------
    def load_all(self):
        """加载模型 + Agent 配置。"""
        self.load_models()
        self.load_agents()
        return self
