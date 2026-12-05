"""统一日志工具 - 单例 Logger，支持分级输出与横幅。

对外暴露:
    get_logger()        -> 单例 Logger
    set_log_level(lvl)  -> 切换全局日志级别
    LogLevel            -> 级别枚举

Logger 方法:
    info / warn / error / debug / verbose  -> 行日志
    banner(lines)                          -> 横幅块
    separator(char='-', count=60)          -> 分隔线
    step(prefix, title, detail='')         -> 步骤日志
    level (attribute)                      -> 当前级别
"""

from __future__ import annotations

import sys
from enum import IntEnum


class LogLevel(IntEnum):
    """日志级别（数值越大越详细）。"""
    QUIET = 0
    NORMAL = 1
    VERBOSE = 2
    DEBUG = 3


class _Logger:
    """简易 stderr 日志器——直接写 sys.__stderr__，绕过 Streamlit/Uvicorn 的 stdout 重定向。"""

    def __init__(self, level: LogLevel = LogLevel.NORMAL):
        self.level: LogLevel = level

    # ---- 基础输出 ----
    def _emit(self, prefix: str, msg: str):
        try:
            sys.__stderr__.write(f"{prefix}{msg}\n")
            sys.__stderr__.flush()
        except Exception:
            pass

    # ---- 分级方法 ----
    def info(self, msg: str = ""):
        if self.level >= LogLevel.NORMAL:
            self._emit("", msg)

    def warn(self, msg: str = ""):
        if self.level >= LogLevel.NORMAL:
            self._emit("[WARN] ", msg)

    def error(self, msg: str = ""):
        # error 任意级别都打印
        self._emit("[ERROR] ", msg)

    def verbose(self, msg: str = ""):
        if self.level >= LogLevel.VERBOSE:
            self._emit("[V] ", msg)

    def debug(self, msg: str = ""):
        if self.level >= LogLevel.DEBUG:
            self._emit("[D] ", msg)

    # ---- 步骤日志 ----
    def step(self, prefix: str, title: str, detail: str = ""):
        """打印一条带 emoji 前缀和可选详情的步骤日志。"""
        if self.level >= LogLevel.NORMAL:
            line = f"{prefix} {title}"
            if detail:
                line += f"  — {detail}"
            self._emit("", line)

    # ---- 装饰输出 ----
    def separator(self, char: str = "-", count: int = 60):
        if self.level >= LogLevel.NORMAL:
            self._emit("", char * count)

    def banner(self, lines):
        if self.level < LogLevel.NORMAL:
            return
        text_lines = [str(l) for l in lines]
        width = max((len(l) for l in text_lines), default=0)
        width = max(width, 40)
        bar = "═" * (width + 4)
        self._emit("", bar)
        for l in text_lines:
            self._emit("", f"  {l}")
        self._emit("", bar)


# ---- 全局单例 ----
_singleton: _Logger | None = None


def get_logger() -> _Logger:
    global _singleton
    if _singleton is None:
        _singleton = _Logger()
    return _singleton


def set_log_level(level: LogLevel) -> None:
    logger = get_logger()
    logger.level = level


__all__ = ["get_logger", "set_log_level", "LogLevel"]
