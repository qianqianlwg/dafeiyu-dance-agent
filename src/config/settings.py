"""全局配置管理 - 从 .env 加载环境变量。"""

import os
from pathlib import Path

from dotenv import load_dotenv

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# 加载 .env
load_dotenv(PROJECT_ROOT / ".env", override=True)
