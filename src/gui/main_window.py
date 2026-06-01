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
    QSplitter, QFrame, QLineEdit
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
            "排名", "股票代码", "当前价格", "涨幅(%)", "5分钟涨幅", "开盘价", "开盘涨幅", "成交额($)", "操作"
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
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)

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

            # 5分钟涨幅（带颜色）
            if ranking.change_5m is not None:
                change5_item = QTableWidgetItem(f"{ranking.change_5m:+.2f}%")
                if ranking.change_5m > 0:
                    change5_item.setForeground(QColor("#00ff00"))
                elif ranking.change_5m < 0:
                    change5_item.setForeground(QColor("#ff0000"))
            else:
                change5_item = QTableWidgetItem("--")
                change5_item.setForeground(QColor("#666666"))
            self.setItem(row, 4, change5_item)

            # 当日开盘价
            if ranking.open_price is not None and ranking.open_price > 0:
                open_item = QTableWidgetItem(f"${ranking.open_price:.2f}")
            else:
                open_item = QTableWidgetItem("--")
                open_item.setForeground(QColor("#666666"))
            self.setItem(row, 5, open_item)

            # 开盘到当前涨幅（带颜色）
            if ranking.open_price and ranking.open_price > 0 and ranking.current_price > 0:
                change_open = ((ranking.current_price - ranking.open_price) / ranking.open_price) * 100
                change_open_item = QTableWidgetItem(f"{change_open:+.2f}%")
                if change_open > 0:
                    change_open_item.setForeground(QColor("#00ff00"))
                elif change_open < 0:
                    change_open_item.setForeground(QColor("#ff0000"))
            else:
                change_open_item = QTableWidgetItem("--")
                change_open_item.setForeground(QColor("#666666"))
            self.setItem(row, 6, change_open_item)

            # 成交额
            volume_item = QTableWidgetItem(f"${ranking.volume_usd:,.0f}")
            self.setItem(row, 7, volume_item)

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
            self.setCellWidget(row, 8, chart_btn)

    def on_cell_clicked(self, row: int, col: int):
        """单元格点击事件"""
        symbol_item = self.item(row, 1)
        if symbol_item:
            self.stock_selected.emit(symbol_item.text())


class VolumeRankingTable(QTableWidget):
    """异常成交量排行榜表格"""

    stock_selected = pyqtSignal(str)
    chart_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        columns = [
            "排名", "股票代码", "当前价格", "相对成交量", "当前成交量", "10日均量",
            "涨幅(%)", "开盘价", "开盘涨幅", "操作"
        ]
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(columns)

        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(9, QHeaderView.ResizeMode.ResizeToContents)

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

        self.cellClicked.connect(self.on_cell_clicked)

    def update_rankings(self, data_list: list):
        """更新异常成交量排行榜

        Args:
            data_list: TradingView 数据字典列表，需含 relative_volume 等字段
        """
        self.setRowCount(0)

        for i, data in enumerate(data_list):
            row = self.rowCount()
            self.insertRow(row)

            # 排名
            rank_item = QTableWidgetItem(str(i + 1))
            rank_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if i < 3:
                rank_item.setForeground(QColor("#ffd700"))
            self.setItem(row, 0, rank_item)

            # 股票代码
            symbol = data.get('symbol', '')
            symbol_item = QTableWidgetItem(symbol)
            symbol_item.setFont(QFont("Arial", 11, QFont.Weight.Bold))
            self.setItem(row, 1, symbol_item)

            # 当前价格
            price = data.get('current_price', 0)
            price_item = QTableWidgetItem(f"${price:.2f}")
            self.setItem(row, 2, price_item)

            # 相对成交量（核心指标，带颜色高亮）
            rel_vol = data.get('relative_volume', 0) or 0
            rel_vol_item = QTableWidgetItem(f"{rel_vol:.2f}x")
            if rel_vol >= 5:
                rel_vol_item.setForeground(QColor("#ff4444"))  # 深红：极端放量
            elif rel_vol >= 3:
                rel_vol_item.setForeground(QColor("#ff8800"))  # 橙色：大幅放量
            elif rel_vol >= 2:
                rel_vol_item.setForeground(QColor("#ffcc00"))  # 黄色：明显放量
            else:
                rel_vol_item.setForeground(QColor("#00ff00"))  # 绿色：温和放量
            self.setItem(row, 3, rel_vol_item)

            # 当前成交量
            volume = data.get('volume', 0) or 0
            volume_item = QTableWidgetItem(f"{volume:,}")
            self.setItem(row, 4, volume_item)

            # 10日均量
            avg_vol = data.get('avg_volume_10d', 0) or 0
            avg_vol_item = QTableWidgetItem(f"{avg_vol:,}")
            self.setItem(row, 5, avg_vol_item)

            # 涨幅
            change = data.get('change_percent', 0) or 0
            change_item = QTableWidgetItem(f"{change:+.2f}%")
            if change > 0:
                change_item.setForeground(QColor("#00ff00"))
            elif change < 0:
                change_item.setForeground(QColor("#ff0000"))
            self.setItem(row, 6, change_item)

            # 当日开盘价
            open_price = data.get('open_price')
            if open_price and open_price > 0:
                open_item = QTableWidgetItem(f"${open_price:.2f}")
            else:
                open_item = QTableWidgetItem("--")
                open_item.setForeground(QColor("#666666"))
            self.setItem(row, 7, open_item)

            # 开盘到当前涨幅
            if open_price and open_price > 0 and price > 0:
                change_open = ((price - open_price) / open_price) * 100
                change_open_item = QTableWidgetItem(f"{change_open:+.2f}%")
                if change_open > 0:
                    change_open_item.setForeground(QColor("#00ff00"))
                elif change_open < 0:
                    change_open_item.setForeground(QColor("#ff0000"))
            else:
                change_open_item = QTableWidgetItem("--")
                change_open_item.setForeground(QColor("#666666"))
            self.setItem(row, 8, change_open_item)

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
            chart_btn.clicked.connect(lambda checked, s=symbol: self.chart_requested.emit(s))
            self.setCellWidget(row, 9, chart_btn)

    def on_cell_clicked(self, row: int, col: int):
        symbol_item = self.item(row, 1)
        if symbol_item:
            self.stock_selected.emit(symbol_item.text())


class PreMarketSurgeTable(QTableWidget):
    """盘前异动表格（前后两次扫描价格对比）"""

    stock_selected = pyqtSignal(str)
    chart_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._prev_prices: Dict[str, float] = {}   # 上一次扫描的价格 {symbol: price}
        self._prev_volumes: Dict[str, int] = {}    # 上一次扫描的累计成交量 {symbol: volume}
        self._surge_counts: Dict[str, int] = {}     # 每只股票的累计突涨次数
        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        columns = [
            "时间", "股票代码", "当前价格", "10秒涨幅", "突涨次数",
            "10秒成交额", "上次价格", "当日涨幅", "操作"
        ]
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(columns)

        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)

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

        self.cellClicked.connect(self.on_cell_clicked)

    def update_surge_rankings(self, market_data: dict, min_change_10s: float = 15.0):
        """对比前后两次扫描，找出 10 秒内涨幅超过阈值的股票（累积模式）

        异动记录不清空，持续追加到表格顶部，最新的在最上面。

        Args:
            market_data: 当前扫描的全部数据 {symbol: data_dict}
            min_change_10s: 10秒内涨幅阈值（%），默认 15%
        """
        # 计算每只股票相对于上次扫描的涨幅和成交额增量
        surge_list = []
        for symbol, data in market_data.items():
            current_price = data.get('current_price', 0)
            current_volume = data.get('volume', 0) or 0
            if current_price <= 0:
                continue

            prev_price = self._prev_prices.get(symbol)
            prev_volume = self._prev_volumes.get(symbol)

            if prev_price and prev_price > 0:
                change_10s = ((current_price - prev_price) / prev_price) * 100
                if abs(change_10s) >= min_change_10s:
                    # 计算 10 秒内新增成交额
                    if prev_volume is not None and current_volume >= prev_volume:
                        vol_delta = current_volume - prev_volume
                        vol_delta_usd = vol_delta * current_price
                    else:
                        vol_delta_usd = 0

                    self._surge_counts[symbol] = self._surge_counts.get(symbol, 0) + 1
                    surge_list.append({
                        'symbol': symbol,
                        'current_price': current_price,
                        'prev_price': prev_price,
                        'change_10s': change_10s,
                        'surge_count': self._surge_counts[symbol],
                        'change_percent': data.get('change_percent', 0),
                        'vol_delta_usd': vol_delta_usd,
                    })

        # 按 10 秒涨幅降序排列
        surge_list.sort(key=lambda x: abs(x['change_10s']), reverse=True)

        # 插入到表格顶部（最新的在最上面），不清空旧记录
        for item in reversed(surge_list):  # 反序插入，保证涨幅最高的排最前
            self.insertRow(0)

            # 时间戳
            time_item = QTableWidgetItem(datetime.now().strftime("%H:%M:%S"))
            time_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(0, 0, time_item)

            # 股票代码
            symbol_item = QTableWidgetItem(item['symbol'])
            symbol_item.setFont(QFont("Arial", 11, QFont.Weight.Bold))
            self.setItem(0, 1, symbol_item)

            # 当前价格
            price_item = QTableWidgetItem(f"${item['current_price']:.2f}")
            self.setItem(0, 2, price_item)

            # 10秒涨幅（核心指标）
            change_10s = item['change_10s']
            change_item = QTableWidgetItem(f"{change_10s:+.2f}%")
            if change_10s >= 20:
                change_item.setForeground(QColor("#ff4444"))
            elif change_10s >= 15:
                change_item.setForeground(QColor("#ff8800"))
            else:
                change_item.setForeground(QColor("#ffcc00"))
            self.setItem(0, 3, change_item)

            # 突涨次数
            count = item['surge_count']
            count_item = QTableWidgetItem(str(count))
            count_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if count >= 5:
                count_item.setForeground(QColor("#ff4444"))
            elif count >= 3:
                count_item.setForeground(QColor("#ff8800"))
            elif count >= 2:
                count_item.setForeground(QColor("#ffcc00"))
            self.setItem(0, 4, count_item)

            # 10秒成交额
            vol_usd = item['vol_delta_usd']
            if vol_usd >= 200000:
                vol_item = QTableWidgetItem(f"${vol_usd:,.0f}")
                vol_item.setForeground(QColor("#ff4444"))
            elif vol_usd >= 50000:
                vol_item = QTableWidgetItem(f"${vol_usd:,.0f}")
                vol_item.setForeground(QColor("#ff8800"))
            elif vol_usd >= 10000:
                vol_item = QTableWidgetItem(f"${vol_usd:,.0f}")
                vol_item.setForeground(QColor("#ffcc00"))
            elif vol_usd > 0:
                vol_item = QTableWidgetItem(f"${vol_usd:,.0f}")
                vol_item.setForeground(QColor("#00ff00"))
            else:
                vol_item = QTableWidgetItem("--")
                vol_item.setForeground(QColor("#666666"))
            self.setItem(0, 5, vol_item)

            # 上次价格
            prev_item = QTableWidgetItem(f"${item['prev_price']:.2f}")
            prev_item.setForeground(QColor("#888888"))
            self.setItem(0, 6, prev_item)

            # 当日涨幅
            change_daily = item['change_percent'] or 0
            daily_item = QTableWidgetItem(f"{change_daily:+.2f}%")
            if change_daily > 0:
                daily_item.setForeground(QColor("#00ff00"))
            elif change_daily < 0:
                daily_item.setForeground(QColor("#ff0000"))
            self.setItem(0, 7, daily_item)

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
            chart_btn.clicked.connect(lambda checked, s=item['symbol']: self.chart_requested.emit(s))
            self.setCellWidget(0, 8, chart_btn)

        # 限制最大行数（防止表格无限增长）
        max_rows = 200
        while self.rowCount() > max_rows:
            self.removeRow(self.rowCount() - 1)

        # 保存本次扫描的价格和成交量，供下次对比
        self._prev_prices = {
            symbol: data.get('current_price', 0)
            for symbol, data in market_data.items()
            if data.get('current_price', 0) > 0
        }
        self._prev_volumes = {
            symbol: data.get('volume', 0) or 0
            for symbol, data in market_data.items()
        }

    def on_cell_clicked(self, row: int, col: int):
        symbol_item = self.item(row, 1)
        if symbol_item:
            self.stock_selected.emit(symbol_item.text())


class AfterHoursSieveTable(QTableWidget):
    """盘后筛选表格：从异常成交量中筛选跳空大但盘中没动的个股"""

    stock_selected = pyqtSignal(str)
    chart_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        columns = [
            "排名", "股票代码", "当前价格", "当日涨幅", "开盘涨幅",
            "相对成交量", "流通市值(万$)", "成交量", "操作"
        ]
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(columns)

        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)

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

        self.cellClicked.connect(self.on_cell_clicked)

    def update_sieve(self, data_list: list):
        """更新盘后筛选结果"""
        self.setRowCount(0)

        for i, data in enumerate(data_list):
            row = self.rowCount()
            self.insertRow(row)

            # 排名
            rank_item = QTableWidgetItem(str(i + 1))
            rank_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if i < 3:
                rank_item.setForeground(QColor("#ffd700"))
            self.setItem(row, 0, rank_item)

            # 股票代码
            symbol = data.get('symbol', '')
            symbol_item = QTableWidgetItem(symbol)
            symbol_item.setFont(QFont("Arial", 11, QFont.Weight.Bold))
            self.setItem(row, 1, symbol_item)

            # 当前价格
            price = data.get('current_price', 0)
            price_item = QTableWidgetItem(f"${price:.2f}")
            self.setItem(row, 2, price_item)

            # 当日涨幅（大，红色高亮）
            change_daily = data.get('change_percent', 0) or 0
            change_item = QTableWidgetItem(f"{change_daily:+.2f}%")
            if change_daily >= 20:
                change_item.setForeground(QColor("#ff4444"))
            elif change_daily >= 10:
                change_item.setForeground(QColor("#ff8800"))
            else:
                change_item.setForeground(QColor("#ffcc00"))
            self.setItem(row, 3, change_item)

            # 开盘涨幅（小，绿色表示盘中没怎么动）
            open_price = data.get('open_price')
            if open_price and open_price > 0 and price > 0:
                change_open = ((price - open_price) / open_price) * 100
                change_open_item = QTableWidgetItem(f"{change_open:+.2f}%")
                if abs(change_open) <= 1:
                    change_open_item.setForeground(QColor("#888888"))  # 几乎没动
                elif abs(change_open) <= 3:
                    change_open_item.setForeground(QColor("#aaaaaa"))
                else:
                    change_open_item.setForeground(QColor("#00ff00"))
            else:
                change_open_item = QTableWidgetItem("--")
                change_open_item.setForeground(QColor("#666666"))
            self.setItem(row, 4, change_open_item)

            # 相对成交量
            rel_vol = data.get('relative_volume', 0) or 0
            rel_vol_item = QTableWidgetItem(f"{rel_vol:.2f}x")
            if rel_vol >= 5:
                rel_vol_item.setForeground(QColor("#ff4444"))
            elif rel_vol >= 3:
                rel_vol_item.setForeground(QColor("#ff8800"))
            elif rel_vol >= 2:
                rel_vol_item.setForeground(QColor("#ffcc00"))
            else:
                rel_vol_item.setForeground(QColor("#00ff00"))
            self.setItem(row, 5, rel_vol_item)

            # 流通市值（万美金）
            market_cap = data.get('market_cap_float', 0) or data.get('market_cap', 0) or 0
            cap_wan = market_cap / 10000  # 转为万美金
            if cap_wan >= 100000:
                cap_item = QTableWidgetItem(f"{cap_wan:,.0f}")
                cap_item.setForeground(QColor("#ff4444"))
            elif cap_wan >= 10000:
                cap_item = QTableWidgetItem(f"{cap_wan:,.0f}")
                cap_item.setForeground(QColor("#ff8800"))
            else:
                cap_item = QTableWidgetItem(f"{cap_wan:,.0f}")
            self.setItem(row, 6, cap_item)

            # 成交量
            volume = data.get('volume', 0) or 0
            vol_item = QTableWidgetItem(f"{volume:,}")
            self.setItem(row, 7, vol_item)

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
            chart_btn.clicked.connect(lambda checked, s=symbol: self.chart_requested.emit(s))
            self.setCellWidget(row, 8, chart_btn)

    def on_cell_clicked(self, row: int, col: int):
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

        # 盘前涨幅排行榜标签页
        self.premarket_ranking_tab = self.create_premarket_ranking_tab()
        self.tab_widget.addTab(self.premarket_ranking_tab, "盘前涨幅排行榜")

        # 异常成交量排行榜标签页
        self.volume_ranking_tab = self.create_volume_ranking_tab()
        self.tab_widget.addTab(self.volume_ranking_tab, "异常成交量")

        # 盘前异动标签页
        self.premarket_surge_tab = self.create_premarket_surge_tab()
        self.tab_widget.addTab(self.premarket_surge_tab, "盘前异动")

        # 盘后异动筛选标签页
        self.after_hours_sieve_tab = self.create_after_hours_sieve_tab()
        self.tab_widget.addTab(self.after_hours_sieve_tab, "盘后异动筛选")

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

        # 阶段切换时自动刷新显示
        self.phase_combo.currentIndexChanged.connect(self.on_phase_changed)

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

    def create_premarket_ranking_tab(self) -> QWidget:
        """创建盘前涨幅排行榜标签页"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 顶部选择栏
        select_layout = QHBoxLayout()

        # 股票列表选择
        list_label = QLabel("股票列表:")
        list_label.setStyleSheet("color: #ffffff; font-size: 14px;")
        select_layout.addWidget(list_label)

        self.premarket_stock_list_combo = QComboBox()
        self.premarket_stock_list_combo.addItems(["全部", "S&P 500", "科技股", "中概股", "小盘股", "生物科技"])
        self.premarket_stock_list_combo.setCurrentText("全部")
        self.premarket_stock_list_combo.setStyleSheet("""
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
        select_layout.addWidget(self.premarket_stock_list_combo)

        select_layout.addStretch()

        # 状态标签
        self.premarket_status_label = QLabel("等待盘前数据...")
        self.premarket_status_label.setStyleSheet("color: #888888; font-size: 12px;")
        select_layout.addWidget(self.premarket_status_label)

        layout.addLayout(select_layout)

        # 盘前涨幅排行榜
        self.premarket_ranking_table = RankingTable()
        self.premarket_ranking_table.stock_selected.connect(self.on_stock_selected)
        self.premarket_ranking_table.chart_requested.connect(self.open_stock_chart)
        layout.addWidget(self.premarket_ranking_table)

        return tab

    def create_volume_ranking_tab(self) -> QWidget:
        """创建异常成交量排行榜标签页"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 顶部选择栏
        select_layout = QHBoxLayout()

        # 筛选说明
        filter_label = QLabel("筛选条件: 相对成交量 >")
        filter_label.setStyleSheet("color: #ffffff; font-size: 14px;")
        select_layout.addWidget(filter_label)

        self.volume_filter_combo = QComboBox()
        self.volume_filter_combo.addItems(["1.5x", "2.0x", "3.0x", "5.0x"])
        self.volume_filter_combo.setCurrentText("2.0x")
        self.volume_filter_combo.setStyleSheet("""
            QComboBox {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                padding: 5px;
                min-width: 80px;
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
        self.volume_filter_combo.currentIndexChanged.connect(self.on_volume_filter_changed)
        select_layout.addWidget(self.volume_filter_combo)

        select_layout.addStretch()

        # 状态标签
        self.volume_status_label = QLabel("等待数据...")
        self.volume_status_label.setStyleSheet("color: #888888; font-size: 12px;")
        select_layout.addWidget(self.volume_status_label)

        layout.addLayout(select_layout)

        # 异常成交量排行榜
        self.volume_ranking_table = VolumeRankingTable()
        self.volume_ranking_table.stock_selected.connect(self.on_stock_selected)
        self.volume_ranking_table.chart_requested.connect(self.open_stock_chart)
        layout.addWidget(self.volume_ranking_table)

        return tab

    def on_volume_filter_changed(self):
        """成交量筛选条件变化时刷新显示"""
        if self.tradingview_scanner and self.tradingview_scanner.market_data:
            self.update_volume_rankings_display()

    def create_premarket_surge_tab(self) -> QWidget:
        """创建盘前异动标签页"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 顶部状态栏
        top_layout = QHBoxLayout()

        # 说明标签
        desc_label = QLabel("⚡ 盘前异动：涨幅超过 15% 的个股（爬虫实时检测）")
        desc_label.setStyleSheet("color: #ff8800; font-size: 13px; font-weight: bold;")
        top_layout.addWidget(desc_label)

        top_layout.addStretch()

        # 状态标签
        self.surge_status_label = QLabel("等待数据...")
        self.surge_status_label.setStyleSheet("color: #888888; font-size: 12px;")
        top_layout.addWidget(self.surge_status_label)

        layout.addLayout(top_layout)

        # 盘前异动表格
        self.premarket_surge_table = PreMarketSurgeTable()
        self.premarket_surge_table.stock_selected.connect(self.on_stock_selected)
        self.premarket_surge_table.chart_requested.connect(self.open_stock_chart)
        layout.addWidget(self.premarket_surge_table)

        return tab

    def update_premarket_surge_display(self):
        """更新盘前异动排行榜（对比前后两次扫描的价格）"""
        if not self.tradingview_scanner or not self.tradingview_scanner.market_data:
            self.surge_status_label.setText("等待数据...")
            return

        market_data = self.tradingview_scanner.market_data
        self.premarket_surge_table.update_surge_rankings(market_data, min_change_10s=15.0)
        count = self.premarket_surge_table.rowCount()
        self.surge_status_label.setText(f"{count} 只异动股票 (10秒内涨幅 ≥ 15%)")

    def create_after_hours_sieve_tab(self) -> QWidget:
        """创建盘后异动筛选标签页：从异常成交量中筛选跳空大但盘中没动的个股"""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # 顶部筛选条件
        filter_layout = QHBoxLayout()

        input_style = """
            QLineEdit {
                background-color: #2d2d2d; color: #ffffff;
                border: 1px solid #3d3d3d; padding: 4px;
                min-width: 60px; max-width: 80px;
                font-size: 13px;
            }
        """

        # 当日涨幅下限
        daily_label = QLabel("当日涨幅 ≥")
        daily_label.setStyleSheet("color: #ffffff; font-size: 13px;")
        filter_layout.addWidget(daily_label)

        self.sieve_daily_input = QLineEdit("15")
        self.sieve_daily_input.setStyleSheet(input_style)
        self.sieve_daily_input.setPlaceholderText("%")
        filter_layout.addWidget(self.sieve_daily_input)

        pct1 = QLabel("%")
        pct1.setStyleSheet("color: #ffffff; font-size: 13px;")
        filter_layout.addWidget(pct1)

        # 开盘到当前涨幅上限
        open_label = QLabel("  开盘变动 ≤")
        open_label.setStyleSheet("color: #ffffff; font-size: 13px;")
        filter_layout.addWidget(open_label)

        self.sieve_open_input = QLineEdit("30")
        self.sieve_open_input.setStyleSheet(input_style)
        self.sieve_open_input.setPlaceholderText("%")
        filter_layout.addWidget(self.sieve_open_input)

        pct2 = QLabel("%")
        pct2.setStyleSheet("color: #ffffff; font-size: 13px;")
        filter_layout.addWidget(pct2)

        # 相对成交量下限
        vol_label = QLabel("  相对成交量 ≥")
        vol_label.setStyleSheet("color: #ffffff; font-size: 13px;")
        filter_layout.addWidget(vol_label)

        self.sieve_vol_input = QLineEdit("2")
        self.sieve_vol_input.setStyleSheet(input_style)
        self.sieve_vol_input.setPlaceholderText("x")
        filter_layout.addWidget(self.sieve_vol_input)

        x_label = QLabel("x")
        x_label.setStyleSheet("color: #ffffff; font-size: 13px;")
        filter_layout.addWidget(x_label)

        # 流通市值下限
        cap_label = QLabel("  流通市值 ≥")
        cap_label.setStyleSheet("color: #ffffff; font-size: 13px;")
        filter_layout.addWidget(cap_label)

        cap_input_style = """
            QLineEdit {
                background-color: #2d2d2d; color: #ffffff;
                border: 1px solid #3d3d3d; padding: 4px;
                min-width: 80px; max-width: 100px;
                font-size: 13px;
            }
        """
        self.sieve_cap_input = QLineEdit("100")
        self.sieve_cap_input.setStyleSheet(cap_input_style)
        self.sieve_cap_input.setPlaceholderText("万美金")
        filter_layout.addWidget(self.sieve_cap_input)

        cap_unit = QLabel("万$")
        cap_unit.setStyleSheet("color: #ffffff; font-size: 13px;")
        filter_layout.addWidget(cap_unit)

        # 筛选按钮
        sieve_btn = QPushButton("筛 选")
        sieve_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d7; color: white;
                border: none; padding: 5px 20px;
                font-size: 13px; font-weight: bold;
                border-radius: 3px; margin-left: 10px;
            }
            QPushButton:hover { background-color: #006cbd; }
        """)
        sieve_btn.clicked.connect(self.update_after_hours_sieve_display)
        filter_layout.addWidget(sieve_btn)

        filter_layout.addStretch()

        # 状态标签
        self.sieve_status_label = QLabel("等待数据...")
        self.sieve_status_label.setStyleSheet("color: #888888; font-size: 12px;")
        filter_layout.addWidget(self.sieve_status_label)

        layout.addLayout(filter_layout)

        # 说明
        desc_label = QLabel("💡 筛选逻辑：当日涨幅大（跳空）但开盘后没怎么动的个股，可能有延续性")
        desc_label.setStyleSheet("color: #888888; font-size: 11px; padding: 2px 0;")
        layout.addWidget(desc_label)

        # 盘后异动筛选表格
        self.sieve_table = AfterHoursSieveTable()
        self.sieve_table.stock_selected.connect(self.on_stock_selected)
        self.sieve_table.chart_requested.connect(self.open_stock_chart)
        layout.addWidget(self.sieve_table)

        return tab

    def update_after_hours_sieve_display(self):
        """更新盘后异动筛选结果"""
        if not self.tradingview_scanner or not self.tradingview_scanner.volume_data:
            self.sieve_status_label.setText("等待异常成交量数据...")
            return

        # 读取手动输入的阈值
        try:
            min_daily = float(self.sieve_daily_input.text().strip() or "15")
            max_open = float(self.sieve_open_input.text().strip() or "30")
            min_vol = float(self.sieve_vol_input.text().strip() or "2")
            min_cap = float(self.sieve_cap_input.text().strip() or "100")  # 万美金
        except ValueError:
            self.sieve_status_label.setText("⚠️ 请输入有效数字")
            return

        # 从异常成交量数据中筛选
        result = []
        for symbol, data in self.tradingview_scanner.volume_data.items():
            change_daily = data.get('change_percent', 0) or 0
            rel_vol = data.get('relative_volume', 0) or 0
            open_price = data.get('open_price')
            current_price = data.get('current_price', 0)
            market_cap = data.get('market_cap_float', 0) or data.get('market_cap', 0) or 0

            # 条件1：当日涨幅 >= min_daily
            if change_daily < min_daily:
                continue

            # 条件2：相对成交量 >= min_vol
            if rel_vol < min_vol:
                continue

            # 条件3：开盘到当前涨幅 <= max_open
            if open_price and open_price > 0 and current_price > 0:
                change_open = abs(((current_price - open_price) / open_price) * 100)
                if change_open > max_open:
                    continue
            else:
                continue

            # 条件4：市值 >= min_cap（万美金 → 美金）
            if market_cap < min_cap * 10000:
                continue

            result.append(data)

        # 按当日涨幅降序排列
        result.sort(key=lambda x: x.get('change_percent', 0), reverse=True)

        self.sieve_table.update_sieve(result)
        self.sieve_status_label.setText(
            f"{len(result)} 只 (涨≥{min_daily}% 开盘≤{max_open}% 量≥{min_vol}x 市值≥{min_cap:,.0f}万$)"
        )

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
                        # 盘前扫描（专用 premarket_change 排序）
                        self.tradingview_scanner.scan_premarket(top_n, min_premarket_change=5.0)
                        # 异常成交量扫描
                        self.tradingview_scanner.scan_volume_surge(top_n)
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

    def _get_current_phase(self) -> str:
        """获取当前应使用的市场阶段（考虑用户下拉选择）"""
        phase_text = self.phase_combo.currentText()
        if phase_text == "自动检测":
            return self.ranking_manager.phase_detector.get_current_phase()
        elif phase_text == "盘前":
            return "pre_market"
        elif phase_text == "盘中":
            return "regular"
        elif phase_text == "盘后":
            return "after_hours"
        return self.ranking_manager.phase_detector.get_current_phase()

    def _get_phase_aware_data(self, data: Dict, phase: str) -> tuple:
        """根据市场阶段返回对应的价格、涨幅、成交额、5分钟涨幅和开盘价

        Returns:
            (price, change_percent, volume_usd, change_5m, open_price)
        """
        change_5m = data.get('change_5m')
        open_price = data.get('open_price')
        if phase == 'pre_market' and data.get('premarket_price') is not None:
            price = data['premarket_price']
            change = data.get('premarket_change', 0) or 0
            volume = data.get('premarket_volume', 0) or 0
            return price, change, volume * price, change_5m, open_price
        else:
            # 盘中/盘后/休市 — 原有逻辑不变
            price = data.get('current_price', 0)
            change = data.get('change_percent', 0)
            volume = data.get('volume', 0)
            return price, change, volume * price, change_5m, open_price

    def on_phase_changed(self):
        """市场阶段选择变化时刷新显示"""
        if self.tradingview_scanner and self.tradingview_scanner.market_data:
            self.update_rankings_display()

    def update_rankings_display(self):
        """更新排行榜显示"""
        rankings = []
        stock_count = 0

        # 优先使用TradingView
        if self.tradingview_scanner and self.tradingview_scanner.market_data:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            current_phase = self._get_current_phase()
            # 休市时降级为盘中数据
            effective_phase = current_phase if current_phase != 'closed' else 'regular'
            market_rankings = self.tradingview_scanner.get_top_gainers(top_n, phase=effective_phase)

            from src.strategy.ranking import StockRanking
            for i, data in enumerate(market_rankings):
                price, change, volume_usd, change_5m, open_price = self._get_phase_aware_data(data, effective_phase)
                ranking = StockRanking(
                    rank=i + 1,
                    symbol=data.get('symbol', ''),
                    current_price=price,
                    change_percent=change,
                    volume_usd=volume_usd,
                    market_phase=effective_phase,
                    timestamp=data.get('timestamp', datetime.now()),
                    change_5m=change_5m,
                    open_price=open_price
                )
                rankings.append(ranking)

            stock_count = len(self.tradingview_scanner.market_data)
            self.scan_status_label.setText(f"TradingView - {stock_count} 只股票")

        # 备用：使用Finviz
        elif self.finviz_scanner and self.finviz_scanner.market_data:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            current_phase = self._get_current_phase()
            effective_phase = current_phase if current_phase != 'closed' else 'regular'
            market_rankings = self.finviz_scanner.get_top_gainers(top_n)

            from src.strategy.ranking import StockRanking
            for i, data in enumerate(market_rankings):
                ranking = StockRanking(
                    rank=i + 1,
                    symbol=data.get('symbol', ''),
                    current_price=data.get('current_price', 0),
                    change_percent=data.get('change_percent', 0),
                    volume_usd=data.get('volume_usd', 0),
                    market_phase=effective_phase,
                    timestamp=data.get('timestamp', datetime.now())
                )
                rankings.append(ranking)

            stock_count = len(self.finviz_scanner.market_data)
            self.scan_status_label.setText(f"Finviz - {stock_count} 只股票")

        # 备用：使用Alpaca
        elif self.alpaca_collector and self.alpaca_collector.data_client:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            current_phase = self._get_current_phase()
            effective_phase = current_phase if current_phase != 'closed' else 'regular'
            market_rankings = self.alpaca_collector.get_top_gainers(top_n)

            from src.strategy.ranking import StockRanking
            for i, data in enumerate(market_rankings):
                ranking = StockRanking(
                    rank=i + 1,
                    symbol=data.get('symbol', ''),
                    current_price=data.get('current_price', 0),
                    change_percent=data.get('change_percent', 0),
                    volume_usd=data.get('volume_usd', 0),
                    market_phase=effective_phase,
                    timestamp=data.get('timestamp', datetime.now())
                )
                rankings.append(ranking)

            stock_count = len(self.alpaca_collector.market_data)
            self.scan_status_label.setText(f"Alpaca - {stock_count} 只股票")

        # 备用：使用yfinance扫描器
        elif self.market_scanner and self.market_scanner.market_data:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            current_phase = self._get_current_phase()
            effective_phase = current_phase if current_phase != 'closed' else 'regular'
            market_rankings = self.market_scanner.get_top_gainers(top_n)

            from src.strategy.ranking import StockRanking
            for i, data in enumerate(market_rankings):
                ranking = StockRanking(
                    rank=i + 1,
                    symbol=data.get('symbol', ''),
                    current_price=data.get('current_price', 0),
                    change_percent=data.get('change_percent', 0),
                    volume_usd=data.get('volume_usd', 0),
                    market_phase=effective_phase,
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

        # 同时更新盘前排行榜
        self.update_premarket_rankings_display()

        # 同时更新异常成交量排行榜
        self.update_volume_rankings_display()

        # 同时更新盘前异动排行榜
        self.update_premarket_surge_display()

        # 同时更新盘后筛选
        self.update_after_hours_sieve_display()

    def update_premarket_rankings_display(self):
        """更新盘前涨幅排行榜（独立 Tab）— 使用专用盘前扫描数据"""
        rankings = []
        current_phase = self.ranking_manager.phase_detector.get_current_phase()

        # 优先使用专用盘前扫描数据（premarket_change 排序）
        if self.tradingview_scanner and self.tradingview_scanner.premarket_data:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            market_rankings = self.tradingview_scanner.get_premarket_top_gainers(top_n)

            from src.strategy.ranking import StockRanking
            for i, data in enumerate(market_rankings):
                # 盘前数据中 current_price 已经是 premarket_close
                price = data.get('premarket_price') or data.get('current_price', 0)
                change = data.get('premarket_change') or data.get('change_percent', 0)
                volume = data.get('premarket_volume') or data.get('volume', 0)
                volume_usd = volume * price

                ranking = StockRanking(
                    rank=i + 1,
                    symbol=data.get('symbol', ''),
                    current_price=price,
                    change_percent=change,
                    volume_usd=volume_usd,
                    market_phase='pre_market',
                    timestamp=data.get('timestamp', datetime.now()),
                    change_5m=None,
                    open_price=data.get('open_price')
                )
                rankings.append(ranking)

            self.premarket_status_label.setText(f"盘前交易中 - {len(rankings)} 只股票")

        # 降级：使用 market_data 中的盘前字段
        elif self.tradingview_scanner and self.tradingview_scanner.market_data:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            market_rankings = self.tradingview_scanner.get_top_gainers(top_n, phase='pre_market')

            from src.strategy.ranking import StockRanking
            for i, data in enumerate(market_rankings):
                price, change, volume_usd, change_5m, open_price = self._get_phase_aware_data(data, 'pre_market')
                ranking = StockRanking(
                    rank=i + 1,
                    symbol=data.get('symbol', ''),
                    current_price=price,
                    change_percent=change,
                    volume_usd=volume_usd,
                    market_phase='pre_market',
                    timestamp=data.get('timestamp', datetime.now()),
                    change_5m=change_5m,
                    open_price=open_price
                )
                rankings.append(ranking)

            self.premarket_status_label.setText(f"降级模式 - {len(rankings)} 只股票")
        else:
            if current_phase == 'pre_market':
                self.premarket_status_label.setText("等待盘前数据...")
            else:
                self.premarket_status_label.setText("非盘前时段")

        self.premarket_ranking_table.update_rankings(rankings)

    def update_volume_rankings_display(self):
        """更新异常成交量排行榜"""
        if not self.tradingview_scanner or not self.tradingview_scanner.market_data:
            self.volume_status_label.setText("无数据")
            return

        top_n = self.config.get('ranking', {}).get('top_n', 30)
        # 获取相对成交量最高的股票
        volume_rankings = self.tradingview_scanner.get_top_volume_surge(top_n)

        # 根据筛选条件过滤
        filter_text = self.volume_filter_combo.currentText()
        min_ratio = float(filter_text.replace('x', ''))
        filtered = [d for d in volume_rankings if (d.get('relative_volume') or 0) >= min_ratio]

        self.volume_ranking_table.update_rankings(filtered)
        self.volume_status_label.setText(f"{len(filtered)} 只股票 (相对成交量 ≥ {filter_text})")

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
