"""
美股盘前盘中涨幅监控系统 - 主程序入口

启动GUI应用程序，初始化数据采集、策略引擎和通知系统
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到Python路径
root_dir = Path(__file__).parent
sys.path.insert(0, str(root_dir))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer
from loguru import logger

from src.utils.config import load_config
from src.utils.logger import setup_logger
from src.data.collector import DataManager
from src.data.recorder import DataRecorder
from src.strategy.engine import StrategyEngine
from src.strategy.ranking import RankingManager
from src.notification.notifier import NotificationManager
from src.gui.main_window import MainWindow


class StockMonitorApp:
    """股票监控应用"""

    def __init__(self):
        self.config = None
        self.data_manager = None
        self.strategy_engine = None
        self.ranking_manager = None
        self.data_recorder = None
        self.notification_manager = None
        self.main_window = None

    def initialize(self):
        """初始化应用"""
        # 加载配置
        self.config = load_config()

        # 设置日志
        setup_logger(self.config)

        logger.info("=" * 50)
        logger.info("美股盘前盘中涨幅监控系统启动")
        logger.info("=" * 50)

        # 初始化数据管理器
        self.data_manager = DataManager(self.config)
        self.data_manager.initialize()

        # 初始化策略引擎
        self.strategy_engine = StrategyEngine(self.config)

        # 初始化排行榜管理器
        self.ranking_manager = RankingManager(self.config)

        # 初始化数据记录器
        self.data_recorder = DataRecorder(self.config)

        # 初始化通知管理器
        self.notification_manager = NotificationManager(self.config)

        # 连接回调
        self.data_manager.add_callback(self._on_data_update)
        self.strategy_engine.add_callback(self._on_strategy_signal)

        logger.info("应用初始化完成")

    def _on_data_update(self, symbol: str, data: dict):
        """数据更新回调"""
        # 更新排行榜管理器
        self.ranking_manager.update_data(symbol, data)

        # 记录数据
        current_phase = self.ranking_manager.phase_detector.get_current_phase()
        self.data_recorder.record_snapshot(symbol, data, current_phase)

        # 更新GUI
        if self.main_window and self.main_window.is_monitoring:
            self.main_window.update_stock_data(symbol, data)

            # 检查策略
            history = self.data_manager.cache.get(symbol, minutes=5)
            self.strategy_engine.check_all(symbol, data, history)

    def _on_strategy_signal(self, signal):
        """策略信号回调"""
        # 发送桌面通知
        self.notification_manager.notify_strategy_signal(signal)

        # 更新GUI - 发送到「触发策略」Tab
        if self.main_window:
            self.main_window.add_triggered_stock(
                signal.symbol,
                {
                    'current_price': signal.price,
                    'change_percent': signal.change_percent,
                    'volume_usd': signal.volume_usd,
                    'timestamp': signal.timestamp
                },
                signal.strategy_name
            )

    def run(self):
        """运行应用"""
        # 创建Qt应用
        app = QApplication(sys.argv)

        # 创建主窗口（传递data_manager引用）
        self.main_window = MainWindow(self.config, data_manager=self.data_manager)

        # 连接窗口信号
        self.main_window.control_panel.start_clicked.connect(self._start_monitoring)
        self.main_window.control_panel.pause_clicked.connect(self._pause_monitoring)
        self.main_window.control_panel.stop_clicked.connect(self._stop_monitoring)

        # 显示窗口
        self.main_window.show()

        # 启动事件循环
        sys.exit(app.exec())

    def _start_monitoring(self):
        """开始监控"""
        interval = self.config.get('refresh', {}).get('interval_seconds', 10)
        self.data_manager.start(interval)
        logger.info(f"开始监控，刷新间隔: {interval}秒")

    def _pause_monitoring(self):
        """暂停监控"""
        self.data_manager.stop()
        logger.info("暂停监控")

    def _stop_monitoring(self):
        """停止监控"""
        self.data_manager.stop()
        logger.info("停止监控")


def main():
    """主函数"""
    try:
        app = StockMonitorApp()
        app.initialize()
        app.run()
    except Exception as e:
        logger.error(f"应用启动失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
