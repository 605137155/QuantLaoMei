"""
配置工具模块

加载和管理配置文件
"""

import os
from pathlib import Path
from typing import Dict, Optional
import yaml
from loguru import logger


def load_config(config_path: str = "config/config.yaml") -> Dict:
    """
    加载配置文件

    Args:
        config_path: 配置文件路径

    Returns:
        配置字典
    """
    try:
        # 获取项目根目录
        root_dir = Path(__file__).parent.parent.parent
        full_path = root_dir / config_path

        if not full_path.exists():
            logger.error(f"配置文件不存在: {full_path}")
            return _get_default_config()

        with open(full_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)

        logger.info(f"配置文件加载成功: {full_path}")

        # 合并默认配置
        default_config = _get_default_config()
        merged_config = _merge_configs(default_config, config)

        return merged_config

    except Exception as e:
        logger.error(f"加载配置文件失败: {e}")
        return _get_default_config()


def _get_default_config() -> Dict:
    """获取默认配置"""
    return {
        'data_sources': {
            'finnhub': {
                'api_key': '',
                'symbols': [
                    'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META',
                    'TSLA', 'NVDA', 'AMD', 'INTC', 'NFLX'
                ]
            }
        },
        'strategies': {
            'sudden_rise': {
                'threshold_percent': 3,
                'time_window_minutes': 5
            },
            'volume_surge': {
                'min_volume_usd': 50000,
                'volume_multiplier': 2
            }
        },
        'combined_strategies': {
            'rise_with_volume': {
                'conditions': ['sudden_rise', 'volume_surge'],
                'logic': 'AND'
            }
        },
        'notifications': {
            'desktop': {
                'enabled': True,
                'duration': 20,
                'title': '美股监控提醒'
            },
            'console': {
                'enabled': True,
                'level': 'INFO'
            }
        },
        'refresh': {
            'interval_seconds': 10,
            'retry_attempts': 3,
            'retry_delay_seconds': 5
        },
        'logging': {
            'level': 'INFO',
            'file': 'logs/app.log',
            'max_size_mb': 10,
            'backup_count': 5
        },
        'gui': {
            'title': '美股盘前盘中涨幅监控系统',
            'width': 1200,
            'height': 800,
            'theme': 'dark'
        }
    }


def _merge_configs(default: Dict, custom: Dict) -> Dict:
    """
    合并配置

    Args:
        default: 默认配置
        custom: 自定义配置

    Returns:
        合并后的配置
    """
    result = default.copy()

    for key, value in custom.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _merge_configs(result[key], value)
        else:
            result[key] = value

    return result


def save_config(config: Dict, config_path: str = "config/config.yaml") -> bool:
    """
    保存配置文件

    Args:
        config: 配置字典
        config_path: 配置文件路径

    Returns:
        是否保存成功
    """
    try:
        root_dir = Path(__file__).parent.parent.parent
        full_path = root_dir / config_path

        # 创建目录
        full_path.parent.mkdir(parents=True, exist_ok=True)

        with open(full_path, 'w', encoding='utf-8') as f:
            yaml.dump(config, f, default_flow_style=False, allow_unicode=True)

        logger.info(f"配置文件保存成功: {full_path}")
        return True

    except Exception as e:
        logger.error(f"保存配置文件失败: {e}")
        return False
