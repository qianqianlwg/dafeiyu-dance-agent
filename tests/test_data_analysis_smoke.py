"""DataAnalysisAgent 冒烟测试 - 仅验证加载链路，不访问真实 DB。

验证点：
1. data_analysis.yaml 能被 ConfigLoader 解析
2. AgentFactory 能成功创建 Agent
3. 工具绑定 6 个 db_* + 1 个 time
4. {l1_table_index} 占位符被替换（即使 docs-knowledge/db/ 不存在也应优雅降级）
5. {tool_descriptions} 占位符被替换
6. 编译 LangGraph 不崩
"""

import sys
from pathlib import Path

# 确保 src 在 Python 路径中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config.loader import ConfigLoader
from src.agents.factory import AgentFactory
import src.tools  # noqa: F401 触发工具注册


def run():
    results = []

    # === 1. 配置加载 ===
    loader = ConfigLoader()
    loader.load_all()
    try:
        cfg = loader.get_agent("data_analysis")
        assert cfg.type == "react", f"期望 react, 实际 {cfg.type}"
        assert cfg.name == "数据分析 Agent"
        results.append(("配置加载", "OK", cfg.name))
    except Exception as e:
        results.append(("配置加载", "FAIL", str(e)))
        return _report(results)

    # === 2. 工具列表校验 ===
    expected_tools = {
        "time", "db_search_term", "db_get_table",
        "db_query_single", "db_join_query", "db_preset_query", "db_explain",
    }
    try:
        actual = set(cfg.tools)
        assert actual == expected_tools, f"工具集不匹配: {actual ^ expected_tools}"
        results.append(("工具列表", "OK", f"{len(actual)} 个工具"))
    except Exception as e:
        results.append(("工具列表", "FAIL", str(e)))

    # === 3. Agent 工厂创建 ===
    try:
        factory = AgentFactory(loader)
        agent = factory.create("data_analysis")
        assert agent is not None
        assert len(agent.tools) == 7, f"期望 7 个工具, 实际 {len(agent.tools)}"
        results.append(("Agent 实例化", "OK", f"{len(agent.tools)} 个工具已绑定"))
    except Exception as e:
        results.append(("Agent 实例化", "FAIL", str(e)))
        return _report(results)

    # === 4. 占位符替换 ===
    try:
        resolved = agent._resolve_prompt()
        assert "{tool_descriptions}" not in resolved, "tool_descriptions 未替换"
        assert "{l1_table_index}" not in resolved, "l1_table_index 未替换"
        assert "db_search_term" in resolved, "工具描述未注入"
        # L1 索引可能加载失败（docs-knowledge/db/index.md 不存在），但不应有占位符残留
        results.append(("Prompt 占位符替换", "OK", f"resolved 长度 {len(resolved)}"))
    except Exception as e:
        results.append(("Prompt 占位符替换", "FAIL", str(e)))

    # === 5. 编译状态图 ===
    try:
        compiled = agent.compile()
        assert compiled is not None
        results.append(("LangGraph 编译", "OK", "图已编译"))
    except Exception as e:
        results.append(("LangGraph 编译", "FAIL", str(e)))

    # === 6. 知识库加载器健壮性（不存在时不崩）===
    try:
        from src.tools.db_analysis.kb_loader import get_l1_raw_md
        md = get_l1_raw_md()
        # 不存在时应返回空字符串或提示文本，不抛异常
        results.append(("知识库加载器健壮性", "OK", f"返回长度 {len(md)}"))
    except Exception as e:
        results.append(("知识库加载器健壮性", "FAIL", str(e)))

    return _report(results)


def _report(results):
    print("\n" + "=" * 60)
    print("DataAnalysisAgent 冒烟测试报告")
    print("=" * 60)
    ok = 0
    for name, status, detail in results:
        flag = "PASS" if status == "OK" else "FAIL"
        print(f"  [{flag}] {name:25s} {status:6s} {detail}")
        if status == "OK":
            ok += 1
    print("-" * 60)
    print(f"通过 {ok}/{len(results)}")
    print("=" * 60)
    return ok == len(results)


if __name__ == "__main__":
    ok = run()
    sys.exit(0 if ok else 1)
