"""
日志工具模块

配置loguru日志系统
"""

import sys
from pathlib import Path
from loguru import logger


def setup_logger(config: dict):
    """
    设置日志系统

    Args:
        config: 日志配置字典
    """
    logging_config = config.get('logging', {})
    level = logging_config.get('level', 'INFO')
    log_file = logging_config.get('file', 'logs/app.log')
    max_size_mb = logging_config.get('max_size_mb', 10)
    backup_count = logging_config.get('backup_count', 5)

    # 创建日志目录
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # 移除默认处理器
    logger.remove()

    # 添加控制台处理器
    logger.add(
        sys.stderr,
        level=level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        colorize=True
    )

    # 添加文件处理器
    logger.add(
        log_file,
        level=level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation=f"{max_size_mb} MB",
        retention=backup_count,
        compression="zip",
        encoding="utf-8"
    )

    logger.info(f"日志系统初始化完成，级别: {level}，文件: {log_file}")
