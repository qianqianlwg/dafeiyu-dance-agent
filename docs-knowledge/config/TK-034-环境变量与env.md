# TK-034 · 环境变量与 .env（Layer C）

**所属分类：** config **上级：** `catalog.md`
**标签：** `#.env` `#环境变量` `#安全`
**成熟度：** ✅ 稳定
**源文件引用：** `src/config/settings.py` · `.env.example` · `models.yaml`

---

## 环境变量清单

### 必需变量

| 变量名 | 说明 | 来源 |
|--------|------|------|
| `ANTHROPIC_API_KEY` | Anthropic 协议 API Key | 对应 models.yaml 中 deepseek 的 api_key_env |
| `ANTHROPIC_BASE_URL` | API Base URL | 对应 models.yaml 中 deepseek 的 base_url_env |

### 可选变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `MODEL_NAME` | 默认模型名（用于独立脚本） | deepseek-reasoner |
| `SMALL_MODEL_NAME` | 小模型名称 | deepseek-chat |

### LangSmith 调试追踪

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `LANGSMITH_TRACING` | 是否启用 LangSmith 追踪 | true |
| `LANGSMITH_API_KEY` | LangSmith API Key | - |
| `LANGSMITH_PROJECT` | LangSmith 项目名称 | default |
| `LANGSMITH_ENDPOINT` | 自定义 API 端点 | `https://api.smith.langchain.com` |

---

## .env 示例

```bash
# DeepSeek Anthropic 兼容接口配置
ANTHROPIC_API_KEY=sk-xxx
ANTHROPIC_BASE_URL=https://api.deepseek.com/anthropic

# 模型名称
MODEL_NAME=deepseek-reasoner
SMALL_MODEL_NAME=deepseek-chat

# LangSmith tracing
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=lsv2_pt_...
LANGSMITH_PROJECT=default
# LANGSMITH_ENDPOINT=https://api.smith.langchain.com
```

---

## 加载机制

```python
# src/config/settings.py
from dotenv import load_dotenv

# 加载 .env
load_dotenv(PROJECT_ROOT / ".env", override=True)
```

注意：使用 `override=True` 确保 .env 文件中的值覆盖环境变量中可能存在的旧值。

---

## 安全建议

1. **不要提交 .env 文件**：确保 `.gitignore` 包含 `.env`
2. **使用 .env.example**：提供模板，不包含真实密钥
3. **本地开发**：复制 `.env.example` 为 `.env`，填入真实值
4. **生产环境**：通过部署平台注入环境变量，不使用 .env 文件

---

## 配置读取流程

```
.env 文件
    ↓
load_dotenv() → os.environ
    ↓
ModelProviderConfig.api_key 属性 → os.getenv(api_key_env)
ModelProviderConfig.base_url 属性 → os.getenv(base_url_env)
    ↓
LLMClient._create_anthropic/openai() → 创建 LLM 实例
    ↓
（LangSmith 自动通过环境变量启用追踪）
```
