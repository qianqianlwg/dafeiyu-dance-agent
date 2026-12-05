"""企业级 Agent 入口 - 支持多 Agent 选择、模型选择和交互式对话。"""

import sys
from pathlib import Path

# 确保 src 在 Python 路径中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config.loader import ConfigLoader
from src.agents.factory import AgentFactory
from src.utils import get_logger, set_log_level, LogLevel

# 触发工具自动注册
import src.tools  # noqa: F401


def select_agent(loader: ConfigLoader) -> str:
    """交互式选择 Agent。"""
    logger = get_logger()
    agents = loader.list_agents()

    logger.info("\n可用 Agent：")
    logger.separator("-", 60)
    for i, (key, cfg) in enumerate(agents, 1):
        logger.info(f"  [{i}] {key:10s} | {cfg.name} - {cfg.description}")
    logger.separator("-", 60)

    while True:
        try:
            choice = input(f"请选择 Agent (1-{len(agents)}, 直接回车默认 1): ").strip()
        except (EOFError, KeyboardInterrupt):
            return agents[0][0]

        if not choice:
            return agents[0][0]

        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(agents):
                return agents[idx][0]

        if choice in dict(agents):
            return choice

        logger.warn(f"无效选择: {choice}")


def select_model(loader: ConfigLoader, current_provider: str) -> tuple[str, str] | None:
    """交互式选择模型。返回 (provider_key, model_name) 或 None 取消。"""
    logger = get_logger()

    # 列出所有提供商和模型
    providers = loader._model_providers
    if not providers:
        loader.load_models()
        providers = loader._model_providers

    all_models = []
    for pkey, pconfig in providers.items():
        for m in pconfig.available_models:
            all_models.append((pkey, m.name, m.description, pconfig.name))

    if not all_models:
        logger.warn("没有可用的模型配置")
        return None

    logger.info("\n可用模型：")
    logger.separator("-", 60)
    for i, (pkey, mname, mdesc, pname) in enumerate(all_models, 1):
        logger.info(f"  [{i}] {mname:20s} | {pname} - {mdesc}")
    logger.separator("-", 60)

    while True:
        try:
            choice = input(f"请选择模型 (1-{len(all_models)}, 直接回车取消): ").strip()
        except (EOFError, KeyboardInterrupt):
            return None

        if not choice:
            return None

        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(all_models):
                pkey, mname, _, _ = all_models[idx]
                return (pkey, mname)

        logger.warn(f"无效选择: {choice}")


def run_chat(agent, agent_name: str, logger):
    """运行交互式对话。"""
    logger.banner([
        f"当前 Agent: {agent.get_info()}",
        f"模型: {agent.config.model.provider} / {agent.config.model.model_name}",
        "",
        "命令: quit=退出 | switch=切换Agent | model=切换模型 | verbose/debug=日志",
    ])

    thread_id = "session_1"

    while True:
        try:
            user_input = input("你: ").strip()
        except (EOFError, KeyboardInterrupt):
            logger.info("\n再见！")
            return "quit"

        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd in ("quit", "exit", "q"):
            logger.info("再见！")
            return "quit"
        if cmd == "switch":
            return "switch"
        if cmd == "model":
            return "model"
        if cmd == "verbose":
            current = logger.level
            if current == LogLevel.VERBOSE:
                set_log_level(LogLevel.NORMAL)
                logger.info("[详细模式已关闭]")
            else:
                set_log_level(LogLevel.VERBOSE)
                logger.info("[详细模式已开启]")
            continue
        if cmd == "debug":
            set_log_level(LogLevel.DEBUG)
            logger.info("[调试模式已开启]")
            continue

        try:
            print("\nAgent: ", end="", flush=True)
            for chunk in agent.stream_chat(user_input, thread_id=thread_id):
                if chunk["type"] == "token":
                    # content 始终是 str（已由 _extract_text 处理）
                    print(chunk["content"], end="", flush=True)
                elif chunk["type"] == "tool_call":
                    print(f"\n  🔧 调用工具: {chunk['name']}({chunk['args']})", flush=True)
                elif chunk["type"] == "tool_result":
                    print(f"  📎 结果: {chunk['content'][:100]}", flush=True)
            print("\n")
        except Exception as e:
            logger.error(str(e))
            logger.info("")


def main():
    """主入口。"""
    logger = get_logger()

    # 加载所有配置
    loader = ConfigLoader()
    try:
        loader.load_all()
    except FileNotFoundError as e:
        logger.error(str(e))
        return

    agents_list = loader.list_agents()
    logger.banner([
        "企业级 Agent 系统",
        f"模型配置: models.yaml",
        f"Agent 配置: agent_configs/",
        f"可用 Agent: {len(agents_list)} 个",
    ])

    factory = AgentFactory(loader)
    current_agent_name = None

    while True:
        # 选择 Agent
        agent_name = select_agent(loader)
        current_agent_name = agent_name

        logger.info(f"\n正在创建 Agent: {agent_name}...")
        try:
            agent = factory.create(agent_name)
        except Exception as e:
            logger.error(f"创建 Agent 失败: {e}")
            continue

        result = run_chat(agent, agent_name, logger)

        if result == "quit":
            break
        elif result == "model":
            # 切换模型后重新创建当前 Agent
            model_choice = select_model(loader, "")
            if model_choice:
                provider_key, model_name = model_choice
                # 修改当前 Agent 配置中的模型
                cfg = loader.get_agent(current_agent_name)
                cfg.model.provider = provider_key
                cfg.model.model_name = model_name
                logger.info(f"已切换模型为: {model_name}")
            # 回到选择 Agent（会用新模型重新创建）
            continue
        # result == "switch" -> 继续循环


if __name__ == "__main__":
    main()
