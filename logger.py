# -*- coding: utf-8 -*-
"""
日志工具模块

提供统一的日志记录接口，基于 loguru 实现。
所有模块的日志记录应使用此模块，而不是直接使用 loguru。
"""

import sys
from typing import Optional
from loguru import logger as _logger


# 导出 logger 实例供外部使用
logger = _logger


def init_logger(
    log_file: Optional[str] = None,
    level: str = "INFO",
    format_string: Optional[str] = None
) -> None:
    """初始化日志系统

    Args:
        log_file: 日志文件路径，None 则不写入文件
        level: 日志级别
        format_string: 自定义日志格式
    """
    # 移除默认处理器
    _logger.remove()

    # 默认格式
    if format_string is None:
        format_string = (
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        )

    # 控制台输出
    _logger.add(
        sys.stderr,
        format=format_string,
        level=level,
        colorize=True
    )

    # 文件输出（如果指定）
    if log_file:
        _logger.add(
            log_file,
            rotation="00:00",  # 每天轮转
            retention="30 days",  # 保留30天
            level="DEBUG",
            encoding="utf-8",
            format=format_string
        )


def get_logger(name: str):
    """获取带模块名的 logger

    Args:
        name: 模块名称

    Returns:
        配置好的 logger 实例
    """
    return _logger.bind(name=name)
