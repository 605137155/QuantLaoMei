"""
GUI主窗口模块

使用PyQt6创建主窗口，包含涨幅排行榜、图表和复盘功能
"""

import sys
from datetime import datetime, date
from typing import Dict, List, Optional
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QPushButton,
    QLabel, QHeaderView, QGroupBox, QGridLayout,
    QStatusBar, QMessageBox, QTabWidget, QComboBox,
    QSplitter, QFrame
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QThread
from PyQt6.QtGui import QColor, QFont, QIcon, QAction
from loguru import logger

from src.strategy.ranking import RankingManager, StockRanking
from src.data.recorder import DataRecorder, ReplayManager
from src.gui.chart_window import ChartWindow


class RankingTable(QTableWidget):
    """涨幅排行榜表格"""

    stock_selected = pyqtSignal(str)  # 股票选中信号
    chart_requested = pyqtSignal(str)  # 请求查看图表信号

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        # 设置列
        columns = [
            "排名", "股票代码", "当前价格", "涨幅(%)", "成交额($)", "操作"
        ]
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(columns)

        # 设置表格属性
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        # 设置列宽
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)

        # 设置样式
        self.setStyleSheet("""
            QTableWidget {
                background-color: #1e1e1e;
                alternate-background-color: #2d2d2d;
                color: #ffffff;
                gridline-color: #3d3d3d;
                border: 1px solid #3d3d3d;
            }
            QTableWidget::item {
                padding: 5px;
                border-bottom: 1px solid #3d3d3d;
            }
            QTableWidget::item:selected {
                background-color: #0078d7;
            }
            QHeaderView::section {
                background-color: #2d2d2d;
                color: #ffffff;
                padding: 5px;
                border: 1px solid #3d3d3d;
                font-weight: bold;
            }
        """)

        # 连接信号
        self.cellClicked.connect(self.on_cell_clicked)

    def update_rankings(self, rankings: List[StockRanking]):
        """更新排行榜"""
        self.setRowCount(0)  # 清空表格

        for ranking in rankings:
            row = self.rowCount()
            self.insertRow(row)

            # 排名
            rank_item = QTableWidgetItem(str(ranking.rank))
            rank_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if ranking.rank <= 3:
                rank_item.setForeground(QColor("#ffd700"))  # 金色
            self.setItem(row, 0, rank_item)

            # 股票代码
            symbol_item = QTableWidgetItem(ranking.symbol)
            symbol_item.setFont(QFont("Arial", 11, QFont.Weight.Bold))
            self.setItem(row, 1, symbol_item)

            # 当前价格
            price_item = QTableWidgetItem(f"${ranking.current_price:.2f}")
            self.setItem(row, 2, price_item)

            # 涨幅（带颜色）
            change_item = QTableWidgetItem(f"{ranking.change_percent:+.2f}%")
            if ranking.change_percent > 0:
                change_item.setForeground(QColor("#00ff00"))  # 绿色
            elif ranking.change_percent < 0:
                change_item.setForeground(QColor("#ff0000"))  # 红色
            self.setItem(row, 3, change_item)

            # 成交额
            volume_item = QTableWidgetItem(f"${ranking.volume_usd:,.0f}")
            self.setItem(row, 4, volume_item)

            # 查看图表按钮
            chart_btn = QPushButton("查看图表")
            chart_btn.setStyleSheet("""
                QPushButton {
                    background-color: #0078d7;
                    color: white;
                    border: none;
                    padding: 5px 10px;
                    font-size: 11px;
                    border-radius: 3px;
                }
                QPushButton:hover {
                    background-color: #006cbd;
                }
            """)
            chart_btn.clicked.connect(lambda checked, s=ranking.symbol: self.chart_requested.emit(s))
            self.setCellWidget(row, 5, chart_btn)

    def on_cell_clicked(self, row: int, col: int):
        """单元格点击事件"""
        symbol_item = self.item(row, 1)
        if symbol_item:
            self.stock_selected.emit(symbol_item.text())


class TriggeredTable(QTableWidget):
    """触发策略的股票表格"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        # 设置列
        columns = [
            "股票代码", "触发策略", "触发价格", "涨幅(%)", "成交额($)", "触发时间"
        ]
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(columns)

        # 设置表格属性
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        # 设置列宽
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)

        # 设置样式
        self.setStyleSheet("""
            QTableWidget {
                background-color: #1e1e1e;
                alternate-background-color: #2d2d2d;
                color: #ffffff;
                gridline-color: #3d3d3d;
                border: 1px solid #3d3d3d;
            }
            QTableWidget::item {
                padding: 5px;
                border-bottom: 1px solid #3d3d3d;
            }
            QTableWidget::item:selected {
                background-color: #0078d7;
            }
            QHeaderView::section {
                background-color: #2d2d2d;
                color: #ffffff;
                padding: 5px;
                border: 1px solid #3d3d3d;
                font-weight: bold;
            }
        """)

    def add_triggered_stock(self, symbol: str, strategy: str, price: float,
                           change_percent: float, volume_usd: float, timestamp: str):
        """添加触发策略的股票"""
        # 新增行（插入到最前面）
        row = 0
        self.insertRow(row)

        # 股票代码
        symbol_item = QTableWidgetItem(symbol)
        symbol_item.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        self.setItem(row, 0, symbol_item)

        # 触发策略
        strategy_item = QTableWidgetItem(strategy)
        strategy_item.setForeground(QColor("#ffff00"))  # 黄色
        self.setItem(row, 1, strategy_item)

        # 触发价格
        price_item = QTableWidgetItem(f"${price:.2f}")
        self.setItem(row, 2, price_item)

        # 涨幅（带颜色）
        change_item = QTableWidgetItem(f"{change_percent:+.2f}%")
        if change_percent > 0:
            change_item.setForeground(QColor("#00ff00"))  # 绿色
        elif change_percent < 0:
            change_item.setForeground(QColor("#ff0000"))  # 红色
        self.setItem(row, 3, change_item)

        # 成交额
        volume_item = QTableWidgetItem(f"${volume_usd:,.0f}")
        self.setItem(row, 4, volume_item)

        # 触发时间
        time_item = QTableWidgetItem(timestamp)
        self.setItem(row, 5, time_item)

        # 高亮整行
        for col in range(self.columnCount()):
            item = self.item(row, col)
            if item:
                item.setBackground(QColor("#2d2d2d"))


class ControlPanel(QWidget):
    """控制面板"""

    start_clicked = pyqtSignal()
    pause_clicked = pyqtSignal()
    stop_clicked = pyqtSignal()
    refresh_clicked = pyqtSignal()
    chart_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        layout = QHBoxLayout(self)

        # 开始按钮
        self.start_btn = QPushButton("开始监控")
        self.start_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d7;
                color: white;
                border: none;
                padding: 10px 20px;
                font-size: 14px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #006cbd;
            }
            QPushButton:pressed {
                background-color: #005ba1;
            }
        """)
        self.start_btn.clicked.connect(self.start_clicked.emit)
        layout.addWidget(self.start_btn)

        # 暂停按钮
        self.pause_btn = QPushButton("暂停")
        self.pause_btn.setEnabled(False)
        self.pause_btn.setStyleSheet("""
            QPushButton {
                background-color: #ffa500;
                color: white;
                border: none;
                padding: 10px 20px;
                font-size: 14px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #e69500;
            }
            QPushButton:pressed {
                background-color: #cc8400;
            }
            QPushButton:disabled {
                background-color: #666666;
            }
        """)
        self.pause_btn.clicked.connect(self.pause_clicked.emit)
        layout.addWidget(self.pause_btn)

        # 停止按钮
        self.stop_btn = QPushButton("停止")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #ff0000;
                color: white;
                border: none;
                padding: 10px 20px;
                font-size: 14px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #cc0000;
            }
            QPushButton:pressed {
                background-color: #990000;
            }
            QPushButton:disabled {
                background-color: #666666;
            }
        """)
        self.stop_btn.clicked.connect(self.stop_clicked.emit)
        layout.addWidget(self.stop_btn)

        # 刷新按钮
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #666666;
                color: white;
                border: none;
                padding: 10px 20px;
                font-size: 14px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #555555;
            }
            QPushButton:pressed {
                background-color: #444444;
            }
        """)
        self.refresh_btn.clicked.connect(self.refresh_clicked.emit)
        layout.addWidget(self.refresh_btn)

        # 查看图表按钮
        self.chart_btn = QPushButton("查看图表")
        self.chart_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d7;
                color: white;
                border: none;
                padding: 10px 20px;
                font-size: 14px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #006cbd;
            }
            QPushButton:pressed {
                background-color: #005ba1;
            }
        """)
        self.chart_btn.clicked.connect(self.chart_clicked.emit)
        layout.addWidget(self.chart_btn)

        # 市场阶段标签
        self.phase_label = QLabel("市场阶段: -")
        self.phase_label.setStyleSheet("color: #ffffff; font-size: 14px; font-weight: bold;")
        layout.addWidget(self.phase_label)

        # 间隔
        layout.addStretch()

        # 状态标签
        self.status_label = QLabel("状态: 未启动")
        self.status_label.setStyleSheet("color: #ffffff; font-size: 14px;")
        layout.addWidget(self.status_label)

    def set_status(self, status: str):
        """设置状态"""
        self.status_label.setText(f"状态: {status}")

    def set_phase(self, phase_name: str):
        """设置市场阶段"""
        self.phase_label.setText(f"市场阶段: {phase_name}")

    def set_monitoring(self, is_monitoring: bool):
        """设置监控状态"""
        self.start_btn.setEnabled(not is_monitoring)
        self.pause_btn.setEnabled(is_monitoring)
        self.stop_btn.setEnabled(is_monitoring)


class MainWindow(QMainWindow):
    """主窗口"""

    def __init__(self, config: Dict, data_manager=None):
        super().__init__()
        self.config = config
        self.is_monitoring = False
        self.chart_windows: Dict[str, ChartWindow] = {}
        self.data_manager = data_manager  # 数据管理器引用
        self.current_stock_list = config.get('ranking', {}).get('stock_list', 'all')

        # 初始化组件
        self.ranking_manager = RankingManager(config)
        self.data_recorder = DataRecorder(config)
        self.replay_manager = ReplayManager(self.data_recorder)

        # 数据源（优先使用TradingView）
        self.tradingview_scanner = None
        self.finviz_scanner = None
        self.alpaca_collector = None
        self.market_scanner = None
        if data_manager:
            if hasattr(data_manager, 'tradingview_scanner') and data_manager.tradingview_scanner:
                self.tradingview_scanner = data_manager.tradingview_scanner
            if hasattr(data_manager, 'finviz_scanner') and data_manager.finviz_scanner:
                self.finviz_scanner = data_manager.finviz_scanner
            if hasattr(data_manager, 'alpaca_collector') and data_manager.alpaca_collector:
                self.alpaca_collector = data_manager.alpaca_collector
            if hasattr(data_manager, 'market_scanner') and data_manager.market_scanner:
                self.market_scanner = data_manager.market_scanner

        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        # 窗口属性
        gui_config = self.config.get('gui', {})
        self.setWindowTitle(gui_config.get('title', '美股盘前盘中涨幅监控系统'))
        self.setGeometry(100, 100, gui_config.get('width', 1400), gui_config.get('height', 900))

        # 设置暗色主题
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e1e;
            }
            QWidget {
                background-color: #1e1e1e;
                color: #ffffff;
            }
            QTabWidget::pane {
                border: 1px solid #3d3d3d;
                background-color: #1e1e1e;
            }
            QTabBar::tab {
                background-color: #2d2d2d;
                color: #ffffff;
                padding: 8px 16px;
                border: 1px solid #3d3d3d;
                border-bottom: none;
            }
            QTabBar::tab:selected {
                background-color: #0078d7;
            }
            QTabBar::tab:hover {
                background-color: #3d3d3d;
            }
        """)

        # 中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # 标题
        title_label = QLabel("美股盘前盘中涨幅监控系统")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setFont(QFont("Microsoft YaHei", 18, QFont.Weight.Bold))
        title_label.setStyleSheet("color: #0078d7; padding: 10px;")
        main_layout.addWidget(title_label)

        # 控制面板
        self.control_panel = ControlPanel()
        main_layout.addWidget(self.control_panel)

        # 创建标签页
        self.tab_widget = QTabWidget()
        main_layout.addWidget(self.tab_widget)

        # 涨幅排行榜标签页
        self.ranking_tab = self.create_ranking_tab()
        self.tab_widget.addTab(self.ranking_tab, "涨幅排行榜")

        # 触发策略标签页
        self.triggered_tab = self.create_triggered_tab()
        self.tab_widget.addTab(self.triggered_tab, "触发策略")

        # 复盘标签页
        self.replay_tab = self.create_replay_tab()
        self.tab_widget.addTab(self.replay_tab, "盘后复盘")

        # 状态栏
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("就绪")

        # 连接信号
        self.control_panel.start_clicked.connect(self.start_monitoring)
        self.control_panel.pause_clicked.connect(self.pause_monitoring)
        self.control_panel.stop_clicked.connect(self.stop_monitoring)
        self.control_panel.refresh_clicked.connect(self.refresh_rankings)
        self.control_panel.chart_clicked.connect(self.open_chart_window)

        # 定时器
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_rankings_display)

        logger.info("GUI初始化完成")

    def create_ranking_tab(self) -> QWidget:
        """创建涨幅排行榜标签页"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 顶部选择栏
        select_layout = QHBoxLayout()

        # 股票列表选择
        list_label = QLabel("股票列表:")
        list_label.setStyleSheet("color: #ffffff; font-size: 14px;")
        select_layout.addWidget(list_label)

        self.stock_list_combo = QComboBox()
        self.stock_list_combo.addItems(["全部", "S&P 500", "科技股", "中概股", "小盘股", "生物科技"])
        self.stock_list_combo.setCurrentText("全部")
        self.stock_list_combo.setStyleSheet("""
            QComboBox {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                padding: 5px;
                min-width: 100px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #2d2d2d;
                color: #ffffff;
                selection-background-color: #0078d7;
            }
        """)
        self.stock_list_combo.currentTextChanged.connect(self.on_stock_list_changed)
        select_layout.addWidget(self.stock_list_combo)

        # 市场阶段选择
        phase_label = QLabel("市场阶段:")
        phase_label.setStyleSheet("color: #ffffff; font-size: 14px;")
        select_layout.addWidget(phase_label)

        self.phase_combo = QComboBox()
        self.phase_combo.addItems(["盘前", "盘中", "盘后", "自动检测"])
        self.phase_combo.setCurrentText("自动检测")
        self.phase_combo.setStyleSheet("""
            QComboBox {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                padding: 5px;
                min-width: 100px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #2d2d2d;
                color: #ffffff;
                selection-background-color: #0078d7;
            }
        """)
        select_layout.addWidget(self.phase_combo)

        select_layout.addStretch()

        # 状态标签
        self.scan_status_label = QLabel("等待扫描...")
        self.scan_status_label.setStyleSheet("color: #888888; font-size: 12px;")
        select_layout.addWidget(self.scan_status_label)

        layout.addLayout(select_layout)

        # 涨幅排行榜
        self.ranking_table = RankingTable()
        self.ranking_table.stock_selected.connect(self.on_stock_selected)
        self.ranking_table.chart_requested.connect(self.open_stock_chart)
        layout.addWidget(self.ranking_table)

        return tab

    def create_triggered_tab(self) -> QWidget:
        """创建触发策略标签页"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 标题
        title_label = QLabel("触发策略的股票")
        title_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        title_label.setStyleSheet("color: #ffff00; padding: 10px;")
        layout.addWidget(title_label)

        # 触发策略表格
        self.triggered_table = TriggeredTable()
        layout.addWidget(self.triggered_table)

        return tab

    def create_replay_tab(self) -> QWidget:
        """创建复盘标签页"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 日期选择
        date_layout = QHBoxLayout()
        date_label = QLabel("选择日期:")
        date_label.setStyleSheet("color: #ffffff; font-size: 14px;")
        date_layout.addWidget(date_label)

        self.date_combo = QComboBox()
        self.date_combo.setStyleSheet("""
            QComboBox {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                padding: 5px;
                min-width: 150px;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox QAbstractItemView {
                background-color: #2d2d2d;
                color: #ffffff;
                selection-background-color: #0078d7;
            }
        """)
        self.date_combo.currentTextChanged.connect(self.load_replay_data)
        date_layout.addWidget(self.date_combo)

        # 刷新日期列表按钮
        refresh_dates_btn = QPushButton("刷新日期")
        refresh_dates_btn.setStyleSheet("""
            QPushButton {
                background-color: #666666;
                color: white;
                border: none;
                padding: 5px 10px;
                font-size: 12px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #555555;
            }
        """)
        refresh_dates_btn.clicked.connect(self.refresh_replay_dates)
        date_layout.addWidget(refresh_dates_btn)

        date_layout.addStretch()
        layout.addLayout(date_layout)

        # 复盘排行榜
        self.replay_ranking_table = RankingTable()
        self.replay_ranking_table.chart_requested.connect(self.open_stock_chart)
        layout.addWidget(self.replay_ranking_table)

        # 初始化日期列表
        self.refresh_replay_dates()

        return tab

    def start_monitoring(self):
        """开始监控"""
        self.is_monitoring = True
        self.control_panel.set_monitoring(True)
        self.control_panel.set_status("监控中")
        self.status_bar.showMessage("监控已启动")
        self.scan_status_label.setText("正在扫描市场...")

        # 启动定时器
        interval = self.config.get('refresh', {}).get('interval_seconds', 10) * 1000
        self.update_timer.start(interval)

        # 触发初始市场扫描
        import threading

        def do_initial_scan():
            try:
                # 优先使用TradingView
                if self.tradingview_scanner:
                    top_n = self.config.get('ranking', {}).get('top_n', 30)
                    self.tradingview_scanner.scan_market(top_n)
                # 备用：Finviz + Alpaca组合
                elif self.finviz_scanner and self.alpaca_collector and self.alpaca_collector.data_client:
                    top_n = self.config.get('ranking', {}).get('top_n', 30)
                    self.finviz_scanner.scan_market(top_n)
                    # 更新实时价格
                    self.finviz_scanner.update_realtime_prices(self.alpaca_collector.data_client)
                # 仅Finviz
                elif self.finviz_scanner:
                    top_n = self.config.get('ranking', {}).get('top_n', 30)
                    self.finviz_scanner.scan_market(top_n)
                # 仅Alpaca
                elif self.alpaca_collector and self.alpaca_collector.data_client:
                    top_n = self.config.get('ranking', {}).get('top_n', 30)
                    self.alpaca_collector.scan_market(top_n)
                # 备用：使用yfinance
                elif self.market_scanner:
                    self.market_scanner.scan_market(self.current_stock_list)

                from PyQt6.QtCore import QMetaObject, Qt
                QMetaObject.invokeMethod(self, "update_rankings_display",
                                       Qt.ConnectionType.QueuedConnection)
            except Exception as e:
                logger.error(f"初始扫描失败: {e}")

        thread = threading.Thread(target=do_initial_scan, daemon=True)
        thread.start()

        logger.info("开始监控")

    def pause_monitoring(self):
        """暂停监控"""
        self.is_monitoring = False
        self.control_panel.set_monitoring(False)
        self.control_panel.set_status("已暂停")
        self.status_bar.showMessage("监控已暂停")

        # 停止定时器
        self.update_timer.stop()

        logger.info("暂停监控")

    def stop_monitoring(self):
        """停止监控"""
        self.is_monitoring = False
        self.control_panel.set_monitoring(False)
        self.control_panel.set_status("已停止")
        self.status_bar.showMessage("监控已停止")

        # 停止定时器
        self.update_timer.stop()

        logger.info("停止监控")

    def refresh_rankings(self):
        """刷新排行榜"""
        self.update_rankings_display()

    def on_stock_list_changed(self, text: str):
        """股票列表切换"""
        # 映射显示名称到配置名称
        list_map = {
            "全部": "all",
            "S&P 500": "sp500",
            "科技股": "tech",
            "中概股": "chinese",
            "小盘股": "small_cap",
            "生物科技": "biotech"
        }
        self.current_stock_list = list_map.get(text, "all")

        # 如果正在监控，触发重新扫描
        if self.is_monitoring:
            self.scan_status_label.setText("正在扫描...")
            import threading

            def do_scan():
                try:
                    # 优先使用TradingView
                    if self.tradingview_scanner:
                        top_n = self.config.get('ranking', {}).get('top_n', 30)
                        self.tradingview_scanner.scan_market(top_n)
                    # 备用：Finviz + Alpaca组合
                    elif self.finviz_scanner and self.alpaca_collector and self.alpaca_collector.data_client:
                        top_n = self.config.get('ranking', {}).get('top_n', 30)
                        self.finviz_scanner.scan_market(top_n)
                        # 更新实时价格
                        self.finviz_scanner.update_realtime_prices(self.alpaca_collector.data_client)
                    # 仅Finviz
                    elif self.finviz_scanner:
                        top_n = self.config.get('ranking', {}).get('top_n', 30)
                        self.finviz_scanner.scan_market(top_n)
                    # 仅Alpaca
                    elif self.alpaca_collector and self.alpaca_collector.data_client:
                        top_n = self.config.get('ranking', {}).get('top_n', 30)
                        self.alpaca_collector.scan_market(top_n)
                    # 备用：使用yfinance
                    elif self.market_scanner:
                        self.market_scanner.scan_market(self.current_stock_list)

                    from PyQt6.QtCore import QMetaObject, Qt
                    QMetaObject.invokeMethod(self, "update_rankings_display",
                                           Qt.ConnectionType.QueuedConnection)
                except Exception as e:
                    logger.error(f"扫描失败: {e}")

            thread = threading.Thread(target=do_scan, daemon=True)
            thread.start()

    def update_rankings_display(self):
        """更新排行榜显示"""
        rankings = []
        stock_count = 0

        # 优先使用TradingView
        if self.tradingview_scanner and self.tradingview_scanner.market_data:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            market_rankings = self.tradingview_scanner.get_top_gainers(top_n)

            from src.strategy.ranking import StockRanking
            for i, data in enumerate(market_rankings):
                ranking = StockRanking(
                    rank=i + 1,
                    symbol=data.get('symbol', ''),
                    current_price=data.get('current_price', 0),
                    change_percent=data.get('change_percent', 0),
                    volume_usd=data.get('volume', 0) * data.get('current_price', 0),
                    market_phase='regular',
                    timestamp=data.get('timestamp', datetime.now())
                )
                rankings.append(ranking)

            stock_count = len(self.tradingview_scanner.market_data)
            self.scan_status_label.setText(f"TradingView - {stock_count} 只股票")

        # 备用：使用Finviz
        elif self.finviz_scanner and self.finviz_scanner.market_data:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            market_rankings = self.finviz_scanner.get_top_gainers(top_n)

            from src.strategy.ranking import StockRanking
            for i, data in enumerate(market_rankings):
                ranking = StockRanking(
                    rank=i + 1,
                    symbol=data.get('symbol', ''),
                    current_price=data.get('current_price', 0),
                    change_percent=data.get('change_percent', 0),
                    volume_usd=data.get('volume_usd', 0),
                    market_phase='regular',
                    timestamp=data.get('timestamp', datetime.now())
                )
                rankings.append(ranking)

            stock_count = len(self.finviz_scanner.market_data)
            self.scan_status_label.setText(f"Finviz - {stock_count} 只股票")

        # 备用：使用Alpaca
        elif self.alpaca_collector and self.alpaca_collector.data_client:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            market_rankings = self.alpaca_collector.get_top_gainers(top_n)

            from src.strategy.ranking import StockRanking
            for i, data in enumerate(market_rankings):
                ranking = StockRanking(
                    rank=i + 1,
                    symbol=data.get('symbol', ''),
                    current_price=data.get('current_price', 0),
                    change_percent=data.get('change_percent', 0),
                    volume_usd=data.get('volume_usd', 0),
                    market_phase='regular',
                    timestamp=data.get('timestamp', datetime.now())
                )
                rankings.append(ranking)

            stock_count = len(self.alpaca_collector.market_data)
            self.scan_status_label.setText(f"Alpaca - {stock_count} 只股票")

        # 备用：使用yfinance扫描器
        elif self.market_scanner and self.market_scanner.market_data:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            market_rankings = self.market_scanner.get_top_gainers(top_n)

            from src.strategy.ranking import StockRanking
            for i, data in enumerate(market_rankings):
                ranking = StockRanking(
                    rank=i + 1,
                    symbol=data.get('symbol', ''),
                    current_price=data.get('current_price', 0),
                    change_percent=data.get('change_percent', 0),
                    volume_usd=data.get('volume_usd', 0),
                    market_phase='regular',
                    timestamp=data.get('timestamp', datetime.now())
                )
                rankings.append(ranking)

            stock_count = len(self.market_scanner.market_data)
            self.scan_status_label.setText(f"yfinance - {stock_count} 只股票")

        else:
            # 使用本地排行榜管理器
            phase_text = self.phase_combo.currentText()
            if phase_text == "自动检测":
                phase = None
            elif phase_text == "盘前":
                phase = "pre_market"
            elif phase_text == "盘中":
                phase = "regular"
            elif phase_text == "盘后":
                phase = "after_hours"
            else:
                phase = None

            rankings = self.ranking_manager.get_rankings(phase)

        # 更新表格
        self.ranking_table.update_rankings(rankings)

        # 更新市场阶段显示
        current_phase = self.ranking_manager.phase_detector.get_current_phase()
        phase_name = self.ranking_manager.phase_detector.get_phase_name(current_phase)
        self.control_panel.set_phase(phase_name)

    def update_stock_data(self, symbol: str, data: Dict):
        """更新股票数据"""
        # 更新排行榜管理器
        self.ranking_manager.update_data(symbol, data)

        # 记录数据
        current_phase = self.ranking_manager.phase_detector.get_current_phase()
        self.data_recorder.record_snapshot(symbol, data, current_phase)

    def add_triggered_stock(self, symbol: str, data: Dict, strategy_name: str):
        """添加触发策略的股票"""
        # 添加到触发策略表格
        self.triggered_table.add_triggered_stock(
            symbol=symbol,
            strategy=strategy_name,
            price=data.get('current_price', 0),
            change_percent=data.get('change_percent', 0),
            volume_usd=data.get('volume_usd', 0),
            timestamp=datetime.now().strftime("%H:%M:%S")
        )

        # 记录触发数据
        self.data_recorder.record_triggered_stock(symbol, data, strategy_name)

        # 切换到触发策略标签页
        self.tab_widget.setCurrentIndex(1)

    def on_stock_selected(self, symbol: str):
        """股票选中事件"""
        logger.info(f"Selected stock: {symbol}")

    def open_stock_chart(self, symbol: str):
        """打开股票图表窗口"""
        if symbol not in self.chart_windows:
            chart_window = ChartWindow(symbol, self)
            self.chart_windows[symbol] = chart_window
        self.chart_windows[symbol].show()
        self.chart_windows[symbol].raise_()

    def open_chart_window(self):
        """打开图表窗口"""
        # 获取当前选中的股票
        current_table = self.ranking_table
        if self.tab_widget.currentIndex() == 1:
            current_table = self.triggered_table

        selected_rows = current_table.selectionModel().selectedRows()
        if selected_rows:
            row = selected_rows[0].row()
            symbol_item = current_table.item(row, 1)  # 股票代码列
            if symbol_item:
                self.open_stock_chart(symbol_item.text())
        else:
            QMessageBox.information(self, "提示", "请先选择一只股票")

    def refresh_replay_dates(self):
        """刷新复盘日期列表"""
        self.date_combo.clear()
        dates = self.replay_manager.get_available_dates()
        self.date_combo.addItems(dates)

    def load_replay_data(self, date_str: str):
        """加载复盘数据"""
        if not date_str:
            return

        if self.replay_manager.load_date(date_str):
            # 获取复盘数据
            rankings = self.replay_manager.get_rankings('regular')  # 默认显示盘中数据

            # 更新复盘表格
            self.replay_ranking_table.update_rankings(rankings)

            logger.info(f"Loaded replay data for {date_str}")
        else:
            logger.warning(f"No replay data for {date_str}")

    def closeEvent(self, event):
        """关闭事件"""
        reply = QMessageBox.question(
            self, '确认退出',
            "确定要退出监控系统吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            # 关闭所有图表窗口
            for window in self.chart_windows.values():
                window.close()
            event.accept()
        else:
            event.ignore()
