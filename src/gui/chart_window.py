"""
图表窗口模块

显示日线图和分时线图
"""

import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import pandas as pd
import numpy as np
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QLabel, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QSplitter, QGroupBox, QGridLayout
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QColor
from loguru import logger

try:
    import matplotlib
    matplotlib.use('QtAgg')
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
    import matplotlib.pyplot as plt
    from matplotlib.dates import DateFormatter, HourLocator, MinuteLocator
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    logger.warning("matplotlib未安装，图表功能不可用")

try:
    import yfinance as yf
    HAS_YFINANCE = True
except ImportError:
    HAS_YFINANCE = False


class StockChartCanvas(FigureCanvas):
    """股票图表画布"""

    def __init__(self, parent=None, width=10, height=6, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi)
        self.fig.set_facecolor('#1e1e1e')
        super().__init__(self.fig)
        self.setParent(parent)

        # 创建子图
        self.ax_price = self.fig.add_subplot(211)
        self.ax_volume = self.fig.add_subplot(212, sharex=self.ax_price)

        # 设置样式
        self._setup_axes()

    def _setup_axes(self):
        """设置坐标轴样式"""
        for ax in [self.ax_price, self.ax_volume]:
            ax.set_facecolor('#2d2d2d')
            ax.tick_params(colors='white')
            ax.spines['bottom'].set_color('#3d3d3d')
            ax.spines['top'].set_color('#3d3d3d')
            ax.spines['left'].set_color('#3d3d3d')
            ax.spines['right'].set_color('#3d3d3d')
            ax.xaxis.label.set_color('white')
            ax.yaxis.label.set_color('white')
            ax.title.set_color('white')

        self.fig.tight_layout()

    def plot_daily_chart(self, symbol: str, data: pd.DataFrame):
        """绘制日线图"""
        if data is None or data.empty:
            return

        self.ax_price.clear()
        self.ax_volume.clear()

        # 绘制价格
        dates = data.index
        close_prices = data['Close']
        self.ax_price.plot(dates, close_prices, color='#00ff00', linewidth=1.5)
        self.ax_price.fill_between(dates, close_prices, alpha=0.3, color='#00ff00')

        # 绘制成交量
        volumes = data['Volume']
        colors = ['#00ff00' if data['Close'].iloc[i] >= data['Open'].iloc[i] else '#ff0000'
                  for i in range(len(data))]
        self.ax_volume.bar(dates, volumes, color=colors, alpha=0.7)

        # 设置标题和标签
        self.ax_price.set_title(f'{symbol} - Daily Chart', fontsize=14, fontweight='bold')
        self.ax_price.set_ylabel('Price ($)', fontsize=10)
        self.ax_volume.set_ylabel('Volume', fontsize=10)
        self.ax_volume.set_xlabel('Date', fontsize=10)

        # 格式化日期
        self.ax_volume.xaxis.set_major_formatter(DateFormatter('%Y-%m-%d'))
        self.fig.autofmt_xdate()

        # 网格
        self.ax_price.grid(True, alpha=0.3, color='#3d3d3d')
        self.ax_volume.grid(True, alpha=0.3, color='#3d3d3d')

        self._setup_axes()
        self.draw()

    def plot_intraday_chart(self, symbol: str, data: List[Dict]):
        """绘制分时线图"""
        if not data:
            return

        self.ax_price.clear()
        self.ax_volume.clear()

        # 提取数据
        times = [d.get('timestamp', datetime.now()) for d in data]
        prices = [d.get('current_price', 0) for d in data]
        volumes = [d.get('volume', 0) for d in data]

        # 计算均线
        if len(prices) >= 5:
            ma5 = pd.Series(prices).rolling(window=5).mean()
            self.ax_price.plot(times, ma5, color='#ffff00', linewidth=1, label='MA5', alpha=0.7)

        # 绘制价格
        self.ax_price.plot(times, prices, color='#00ff00', linewidth=1.5)
        self.ax_price.fill_between(times, prices, alpha=0.3, color='#00ff00')

        # 绘制成交量
        colors = ['#00ff00' if i == 0 or prices[i] >= prices[i-1] else '#ff0000'
                  for i in range(len(prices))]
        self.ax_volume.bar(times, volumes, color=colors, alpha=0.7, width=0.0005)

        # 设置标题和标签
        self.ax_price.set_title(f'{symbol} - Intraday Chart', fontsize=14, fontweight='bold')
        self.ax_price.set_ylabel('Price ($)', fontsize=10)
        self.ax_volume.set_ylabel('Volume', fontsize=10)
        self.ax_volume.set_xlabel('Time', fontsize=10)

        # 格式化时间
        self.ax_volume.xaxis.set_major_formatter(DateFormatter('%H:%M'))
        self.fig.autofmt_xdate()

        # 网格
        self.ax_price.grid(True, alpha=0.3, color='#3d3d3d')
        self.ax_volume.grid(True, alpha=0.3, color='#3d3d3d')

        # 图例
        if len(prices) >= 5:
            self.ax_price.legend(loc='upper left', facecolor='#2d2d2d', edgecolor='#3d3d3d',
                               labelcolor='white')

        self._setup_axes()
        self.draw()


class ChartWindow(QMainWindow):
    """图表窗口"""

    def __init__(self, symbol: str, parent=None):
        super().__init__(parent)
        self.symbol = symbol
        self.setWindowTitle(f'{symbol} - Stock Chart')
        self.setGeometry(200, 200, 1000, 700)
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        """设置UI"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        # 设置暗色主题
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e1e;
            }
            QWidget {
                background-color: #1e1e1e;
                color: #ffffff;
            }
        """)

        # 顶部控制栏
        control_layout = QHBoxLayout()

        # 股票代码标签
        symbol_label = QLabel(f'Stock: {self.symbol}')
        symbol_label.setFont(QFont('Arial', 16, QFont.Weight.Bold))
        symbol_label.setStyleSheet('color: #0078d7;')
        control_layout.addWidget(symbol_label)

        control_layout.addStretch()

        # 时间周期选择
        period_label = QLabel('Period:')
        period_label.setStyleSheet('color: #ffffff;')
        control_layout.addWidget(period_label)

        self.period_combo = QComboBox()
        self.period_combo.addItems(['1d', '5d', '1mo', '3mo', '6mo', '1y'])
        self.period_combo.setCurrentText('1mo')
        self.period_combo.setStyleSheet("""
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
        self.period_combo.currentTextChanged.connect(self.on_period_changed)
        control_layout.addWidget(self.period_combo)

        # 刷新按钮
        refresh_btn = QPushButton('Refresh')
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #0078d7;
                color: white;
                border: none;
                padding: 8px 16px;
                font-size: 12px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #006cbd;
            }
        """)
        refresh_btn.clicked.connect(self.load_data)
        control_layout.addWidget(refresh_btn)

        layout.addLayout(control_layout)

        # 图表区域
        if HAS_MATPLOTLIB:
            self.chart_canvas = StockChartCanvas(self, width=10, height=6)
            layout.addWidget(self.chart_canvas)
        else:
            error_label = QLabel('Matplotlib not installed. Charts unavailable.')
            error_label.setStyleSheet('color: #ff0000; font-size: 14px;')
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(error_label)

        # 底部信息栏
        info_layout = QHBoxLayout()

        self.price_label = QLabel('Price: -')
        self.price_label.setStyleSheet('color: #ffffff; font-size: 12px;')
        info_layout.addWidget(self.price_label)

        self.change_label = QLabel('Change: -')
        self.change_label.setStyleSheet('color: #ffffff; font-size: 12px;')
        info_layout.addWidget(self.change_label)

        self.volume_label = QLabel('Volume: -')
        self.volume_label.setStyleSheet('color: #ffffff; font-size: 12px;')
        info_layout.addWidget(self.volume_label)

        info_layout.addStretch()

        layout.addLayout(info_layout)

    def load_data(self):
        """加载数据"""
        if not HAS_YFINANCE:
            return

        try:
            period = self.period_combo.currentText()
            ticker = yf.Ticker(self.symbol)
            data = ticker.history(period=period)

            if not data.empty:
                # 更新图表
                if HAS_MATPLOTLIB:
                    self.chart_canvas.plot_daily_chart(self.symbol, data)

                # 更新信息
                latest = data.iloc[-1]
                self.price_label.setText(f'Price: ${latest["Close"]:.2f}')

                change = latest['Close'] - latest['Open']
                change_pct = (change / latest['Open']) * 100
                self.change_label.setText(f'Change: {change:+.2f} ({change_pct:+.2f}%)')

                if change >= 0:
                    self.change_label.setStyleSheet('color: #00ff00; font-size: 12px;')
                else:
                    self.change_label.setStyleSheet('color: #ff0000; font-size: 12px;')

                self.volume_label.setText(f'Volume: {latest["Volume"]:,}')

        except Exception as e:
            logger.error(f'Failed to load data for {self.symbol}: {e}')

    def on_period_changed(self, period: str):
        """时间周期改变"""
        self.load_data()

    def update_intraday_data(self, data: List[Dict]):
        """更新分时数据"""
        if HAS_MATPLOTLIB and data:
            self.chart_canvas.plot_intraday_chart(self.symbol, data)


class MultiChartWindow(QMainWindow):
    """多图表窗口"""

    def __init__(self, symbols: List[str], parent=None):
        super().__init__(parent)
        self.symbols = symbols
        self.chart_windows: Dict[str, ChartWindow] = {}
        self.setWindowTitle('Stock Charts')
        self.setGeometry(100, 100, 1200, 800)
        self.setup_ui()

    def setup_ui(self):
        """设置UI"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        # 设置暗色主题
        self.setStyleSheet("""
            QMainWindow {
                background-color: #1e1e1e;
            }
            QWidget {
                background-color: #1e1e1e;
                color: #ffffff;
            }
        """)

        # 标题
        title_label = QLabel('Stock Charts Viewer')
        title_label.setFont(QFont('Arial', 18, QFont.Weight.Bold))
        title_label.setStyleSheet('color: #0078d7;')
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)

        # 股票选择
        select_layout = QHBoxLayout()

        symbol_label = QLabel('Select Stock:')
        symbol_label.setStyleSheet('color: #ffffff; font-size: 14px;')
        select_layout.addWidget(symbol_label)

        self.symbol_combo = QComboBox()
        self.symbol_combo.addItems(self.symbols)
        self.symbol_combo.setStyleSheet("""
            QComboBox {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #3d3d3d;
                padding: 8px;
                min-width: 150px;
                font-size: 14px;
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
        select_layout.addWidget(self.symbol_combo)

        open_btn = QPushButton('Open Chart')
        open_btn.setStyleSheet("""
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
        """)
        open_btn.clicked.connect(self.open_chart)
        select_layout.addWidget(open_btn)

        select_layout.addStretch()

        layout.addLayout(select_layout)

        # 说明
        info_label = QLabel('Select a stock and click "Open Chart" to view its chart')
        info_label.setStyleSheet('color: #888888; font-size: 12px;')
        info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(info_label)

        layout.addStretch()

    def open_chart(self):
        """打开图表窗口"""
        symbol = self.symbol_combo.currentText()
        if symbol:
            if symbol not in self.chart_windows:
                chart_window = ChartWindow(symbol, self)
                self.chart_windows[symbol] = chart_window
            self.chart_windows[symbol].show()
            self.chart_windows[symbol].raise_()
