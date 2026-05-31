"""
通知模块

负责发送桌面弹窗通知和控制台日志
"""

import threading
import time
from datetime import datetime
from typing import Dict, List, Optional
from loguru import logger

try:
    from win10toast_click import ToastNotifier
    HAS_WIN10TOAST = True
except ImportError:
    HAS_WIN10TOAST = False
    logger.warning("win10toast_click未安装，桌面通知功能不可用")

try:
    from plyer import notification as plyer_notification
    HAS_PLYER = True
except ImportError:
    HAS_PLYER = False


class DesktopNotifier:
    """桌面通知器（Windows Toast Notification）"""

    def __init__(self, config: Dict):
        self.config = config
        self.enabled = config.get('enabled', True)
        self.duration = config.get('duration', 20)
        self.title = config.get('title', '美股监控提醒')
        self.toaster = None

        if HAS_WIN10TOAST and self.enabled:
            try:
                self.toaster = ToastNotifier()
                logger.info("桌面通知初始化成功")
            except Exception as e:
                logger.error(f"桌面通知初始化失败: {e}")
                self.toaster = None

    def notify(self, message: str, symbol: str = "", duration: int = None):
        """发送桌面通知"""
        if not self.enabled:
            return

        if duration is None:
            duration = self.duration

        # 使用线程发送通知，避免阻塞
        thread = threading.Thread(
            target=self._send_notification,
            args=(message, symbol, duration),
            daemon=True
        )
        thread.start()

    def _send_notification(self, message: str, symbol: str, duration: int):
        """发送通知（在后台线程中执行）"""
        try:
            if self.toaster:
                # 使用win10toast
                self.toaster.show_toast(
                    title=self.title,
                    msg=message,
                    duration=duration,
                    threaded=True
                )
            elif HAS_PLYER:
                # 使用plyer作为备用
                plyer_notification.notify(
                    title=self.title,
                    message=message,
                    timeout=duration
                )
            else:
                # 如果都没有，使用控制台输出
                logger.info(f"[桌面通知] {message}")
        except Exception as e:
            logger.error(f"发送桌面通知失败: {e}")


class ConsoleNotifier:
    """控制台通知器"""

    def __init__(self, config: Dict):
        self.config = config
        self.enabled = config.get('enabled', True)
        self.level = config.get('level', 'INFO')

    def notify(self, message: str, level: str = "INFO"):
        """发送控制台通知"""
        if not self.enabled:
            return

        if level == "DEBUG":
            logger.debug(message)
        elif level == "INFO":
            logger.info(message)
        elif level == "WARNING":
            logger.warning(message)
        elif level == "ERROR":
            logger.error(message)
        else:
            logger.info(message)


class NotificationManager:
    """通知管理器"""

    def __init__(self, config: Dict):
        self.config = config
        self.desktop_notifier = None
        self.console_notifier = None
        self._initialize_notifiers()

    def _initialize_notifiers(self):
        """初始化通知器"""
        notifications_config = self.config.get('notifications', {})

        # 初始化桌面通知
        desktop_config = notifications_config.get('desktop', {})
        self.desktop_notifier = DesktopNotifier(desktop_config)

        # 初始化控制台通知
        console_config = notifications_config.get('console', {})
        self.console_notifier = ConsoleNotifier(console_config)

        logger.info("通知管理器初始化完成")

    def notify_strategy_signal(self, signal):
        """通知策略信号"""
        # 桌面通知
        if self.desktop_notifier:
            self.desktop_notifier.notify(
                message=signal.message,
                symbol=signal.symbol
            )

        # 控制台通知
        if self.console_notifier:
            self.console_notifier.notify(
                message=f"[策略信号] {signal.message}",
                level="INFO"
            )

    def notify_info(self, message: str):
        """发送信息通知"""
        if self.console_notifier:
            self.console_notifier.notify(message, level="INFO")

    def notify_error(self, message: str):
        """发送错误通知"""
        if self.console_notifier:
            self.console_notifier.notify(message, level="ERROR")
