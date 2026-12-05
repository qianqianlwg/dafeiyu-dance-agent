"""共享数据库连接 — 从 .env 读取配置。"""

import os

import pymysql

from src.config.settings import PROJECT_ROOT


def get_db_connection():
    """从 .env 读取数据库配置，返回 pymysql 连接。"""
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env", override=True)

    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", ""),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "phb_test"),
        charset="utf8mb4",
        connect_timeout=10,
        cursorclass=pymysql.cursors.DictCursor,
    )
