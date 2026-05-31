"""
数据采集模块

负责从Finnhub和yfinance获取实时和历史股票数据
"""

import asyncio
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
import finnhub
import yfinance as yf
import pandas as pd
from loguru import logger


class DataCache:
    """数据缓存类"""

    def __init__(self, max_size: int = 1000):
        self.cache: Dict[str, List[Dict]] = {}
        self.max_size = max_size
        self.lock = threading.Lock()

    def add(self, symbol: str, data: Dict):
        """添加数据到缓存"""
        with self.lock:
            if symbol not in self.cache:
                self.cache[symbol] = []
            self.cache[symbol].append(data)
            # 保持缓存大小
            if len(self.cache[symbol]) > self.max_size:
                self.cache[symbol] = self.cache[symbol][-self.max_size:]

    def get(self, symbol: str, minutes: int = 5) -> List[Dict]:
        """获取最近N分钟的数据"""
        with self.lock:
            if symbol not in self.cache:
                return []
            cutoff = datetime.now() - timedelta(minutes=minutes)
            return [
                d for d in self.cache[symbol]
                if d.get('timestamp', datetime.now()) >= cutoff
            ]

    def get_latest(self, symbol: str) -> Optional[Dict]:
        """获取最新数据"""
        with self.lock:
            if symbol not in self.cache or not self.cache[symbol]:
                return None
            return self.cache[symbol][-1]

    def clear(self):
        """清空缓存"""
        with self.lock:
            self.cache.clear()


class FinnhubCollector:
    """Finnhub数据采集器"""

    def __init__(self, api_key: str, symbols: List[str]):
        self.api_key = api_key
        self.symbols = symbols
        self.client = None
        self.cache = DataCache()
        self.callbacks: List[Callable] = []
        self.is_running = False
        self._thread = None

    def connect(self):
        """连接Finnhub API"""
        try:
            self.client = finnhub.Client(api_key=self.api_key)
            logger.info("Finnhub API连接成功")
            return True
        except Exception as e:
            logger.error(f"Finnhub API连接失败: {e}")
            return False

    def add_callback(self, callback: Callable):
        """添加数据更新回调"""
        self.callbacks.append(callback)

    def _notify_callbacks(self, symbol: str, data: Dict):
        """通知所有回调"""
        for callback in self.callbacks:
            try:
                callback(symbol, data)
            except Exception as e:
                logger.error(f"回调执行失败: {e}")

    def get_quote(self, symbol: str) -> Optional[Dict]:
        """获取单个股票行情"""
        try:
            quote = self.client.quote(symbol)
            if quote:
                data = {
                    'symbol': symbol,
                    'current_price': quote.get('c', 0),
                    'open_price': quote.get('o', 0),
                    'high_price': quote.get('h', 0),
                    'low_price': quote.get('l', 0),
                    'prev_close': quote.get('pc', 0),
                    'change': quote.get('d', 0),
                    'change_percent': quote.get('dp', 0),
                    'timestamp': datetime.now(),
                    'volume': 0,  # Finnhub quote不包含成交量
                    'volume_usd': 0
                }
                self.cache.add(symbol, data)
                self._notify_callbacks(symbol, data)
                return data
        except Exception as e:
            logger.error(f"获取{symbol}行情失败: {e}")
        return None

    def get_all_quotes(self) -> Dict[str, Dict]:
        """获取所有股票行情"""
        results = {}
        for symbol in self.symbols:
            quote = self.get_quote(symbol)
            if quote:
                results[symbol] = quote
            time.sleep(0.1)  # 避免API限制
        return results

    def start_realtime(self, interval_seconds: int = 10):
        """启动实时数据采集"""
        self.is_running = True
        self._thread = threading.Thread(
            target=self._realtime_loop,
            args=(interval_seconds,),
            daemon=True
        )
        self._thread.start()
        logger.info(f"启动实时数据采集，间隔{interval_seconds}秒")

    def _realtime_loop(self, interval_seconds: int):
        """实时数据采集循环"""
        while self.is_running:
            try:
                self.get_all_quotes()
                time.sleep(interval_seconds)
            except Exception as e:
                logger.error(f"实时数据采集失败: {e}")
                time.sleep(interval_seconds)

    def stop(self):
        """停止数据采集"""
        self.is_running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("停止数据采集")


class YFinanceCollector:
    """yfinance数据采集器（备用）"""

    def __init__(self, symbols: List[str]):
        self.symbols = symbols
        self.cache = DataCache()

    def get_quote(self, symbol: str) -> Optional[Dict]:
        """获取单个股票行情"""
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            hist = ticker.history(period="1d")

            if hist.empty:
                return None

            current_price = hist['Close'].iloc[-1]
            open_price = hist['Open'].iloc[0]
            volume = hist['Volume'].iloc[-1]

            data = {
                'symbol': symbol,
                'current_price': current_price,
                'open_price': open_price,
                'high_price': hist['High'].max(),
                'low_price': hist['Low'].min(),
                'prev_close': info.get('previousClose', open_price),
                'change': current_price - info.get('previousClose', open_price),
                'change_percent': ((current_price - info.get('previousClose', open_price)) / info.get('previousClose', open_price)) * 100,
                'timestamp': datetime.now(),
                'volume': volume,
                'volume_usd': volume * current_price
            }
            self.cache.add(symbol, data)
            return data
        except Exception as e:
            logger.error(f"yfinance获取{symbol}行情失败: {e}")
        return None

    def get_all_quotes(self) -> Dict[str, Dict]:
        """获取所有股票行情"""
        results = {}
        for symbol in self.symbols:
            quote = self.get_quote(symbol)
            if quote:
                results[symbol] = quote
        return results

    def get_history(self, symbol: str, period: str = "1mo") -> Optional[pd.DataFrame]:
        """获取历史数据"""
        try:
            ticker = yf.Ticker(symbol)
            return ticker.history(period=period)
        except Exception as e:
            logger.error(f"yfinance获取{symbol}历史数据失败: {e}")
        return None


class DataManager:
    """数据管理器"""

    def __init__(self, config: Dict):
        self.config = config
        self.finnhub_collector = None
        self.yfinance_collector = None
        self.alpaca_collector = None
        self.tradingview_scanner = None
        self.finviz_scanner = None
        self.market_scanner = None
        self.cache = DataCache()
        self.callbacks: List[Callable] = []

    def initialize(self):
        """初始化数据源"""
        # 初始化Finnhub
        finnhub_config = self.config.get('data_sources', {}).get('finnhub', {})
        if finnhub_config.get('api_key'):
            self.finnhub_collector = FinnhubCollector(
                api_key=finnhub_config['api_key'],
                symbols=finnhub_config.get('symbols', [])
            )
            if self.finnhub_collector.connect():
                logger.info("Finnhub数据源初始化成功")
            else:
                logger.warning("Finnhub数据源初始化失败，将使用yfinance")

        # 初始化yfinance（备用）
        symbols = finnhub_config.get('symbols', [])
        self.yfinance_collector = YFinanceCollector(symbols)
        logger.info("yfinance数据源初始化成功")

        # 初始化TradingView扫描器（主要数据源）
        try:
            from src.data.tradingview_scanner import TradingViewScanner
            self.tradingview_scanner = TradingViewScanner(self.config)
            logger.info("TradingView扫描器初始化成功")
        except Exception as e:
            logger.warning(f"TradingView扫描器初始化失败: {e}")

        # 初始化Finviz扫描器（备用数据源）
        try:
            from src.data.finviz_scanner import FinvizScanner
            self.finviz_scanner = FinvizScanner(self.config)
            logger.info("Finviz扫描器初始化成功")
        except Exception as e:
            logger.warning(f"Finviz扫描器初始化失败: {e}")

        # 初始化Alpaca（备用数据源）
        try:
            from src.data.alpaca_collector import AlpacaCollector
            self.alpaca_collector = AlpacaCollector(self.config)
            if self.alpaca_collector.data_client:
                logger.info("Alpaca数据源初始化成功")
            else:
                logger.warning("Alpaca API未配置")
        except Exception as e:
            logger.warning(f"Alpaca初始化失败: {e}")

        # 初始化全市场扫描器（备用）
        try:
            from src.data.market_scanner import MarketScanner
            self.market_scanner = MarketScanner(self.config)
            logger.info("全市场扫描器初始化成功")
        except Exception as e:
            logger.warning(f"全市场扫描器初始化失败: {e}")

    def add_callback(self, callback: Callable):
        """添加数据更新回调"""
        self.callbacks.append(callback)
        if self.finnhub_collector:
            self.finnhub_collector.add_callback(callback)

    def start(self, interval_seconds: int = 10):
        """启动数据采集"""
        # 优先使用TradingView（实时，速度快）
        if self.tradingview_scanner:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            self.tradingview_scanner.start_periodic_scan(interval_seconds, top_n)
            logger.info("使用TradingView数据源")
        # 备用：Finviz + Alpaca组合
        elif self.finviz_scanner and self.alpaca_collector and self.alpaca_collector.data_client:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            self.finviz_scanner.start_periodic_scan(interval_seconds, top_n)
            logger.info("使用Finviz+Alpaca组合数据源")
        # 仅Finviz
        elif self.finviz_scanner:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            self.finviz_scanner.start_periodic_scan(interval_seconds * 6, top_n)
            logger.info("使用Finviz数据源")
        # 仅Alpaca
        elif self.alpaca_collector and self.alpaca_collector.data_client:
            top_n = self.config.get('ranking', {}).get('top_n', 30)
            self.alpaca_collector.start_periodic_scan(interval_seconds * 6, top_n)
            logger.info("使用Alpaca数据源")
        elif self.finnhub_collector:
            self.finnhub_collector.start_realtime(interval_seconds)
            logger.info("使用Finnhub数据源")
        else:
            # 如果没有Finnhub，使用yfinance定时采集
            self._start_yfinance_loop(interval_seconds)
            logger.info("使用yfinance数据源")

        # 启动全市场扫描（备用）
        if not self.tradingview_scanner and not self.finviz_scanner and not self.alpaca_collector and self.market_scanner:
            self.market_scanner.start_periodic_scan(interval_seconds * 6)

    def _start_yfinance_loop(self, interval_seconds: int):
        """启动yfinance定时采集"""
        def loop():
            while True:
                try:
                    quotes = self.yfinance_collector.get_all_quotes()
                    for symbol, data in quotes.items():
                        self.cache.add(symbol, data)
                        for callback in self.callbacks:
                            callback(symbol, data)
                    time.sleep(interval_seconds)
                except Exception as e:
                    logger.error(f"yfinance采集失败: {e}")
                    time.sleep(interval_seconds)

        thread = threading.Thread(target=loop, daemon=True)
        thread.start()

    def stop(self):
        """停止数据采集"""
        if self.tradingview_scanner:
            self.tradingview_scanner.stop()
        if self.finviz_scanner:
            self.finviz_scanner.stop()
        if self.alpaca_collector:
            self.alpaca_collector.stop()
        if self.finnhub_collector:
            self.finnhub_collector.stop()
        if self.market_scanner:
            self.market_scanner.stop()

    def get_latest_quotes(self) -> Dict[str, Dict]:
        """获取最新行情"""
        if self.tradingview_scanner and self.tradingview_scanner.market_data:
            return self.tradingview_scanner.market_data
        if self.finviz_scanner and self.finviz_scanner.market_data:
            return self.finviz_scanner.market_data
        if self.alpaca_collector and self.alpaca_collector.market_data:
            return self.alpaca_collector.market_data
        if self.finnhub_collector:
            return self.finnhub_collector.cache.cache
        return self.cache.cache

    def get_market_rankings(self, top_n: int = 30, phase: str = 'regular') -> List[Dict]:
        """获取全市场涨幅排行

        Args:
            top_n: 返回前N名
            phase: 市场阶段 ('pre_market', 'regular', 'after_hours')
        """
        # 优先使用TradingView（支持盘前数据）
        if self.tradingview_scanner:
            return self.tradingview_scanner.get_top_gainers(top_n, phase=phase)
        # 备用：使用Finviz
        if self.finviz_scanner:
            return self.finviz_scanner.get_top_gainers(top_n)
        # 备用：使用Alpaca
        if self.alpaca_collector and self.alpaca_collector.data_client:
            return self.alpaca_collector.get_top_gainers(top_n)
        # 备用：使用yfinance扫描器
        if self.market_scanner:
            return self.market_scanner.get_top_gainers(top_n)
        return []
