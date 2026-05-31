"""
全市场扫描模块

负责获取全市场股票数据并计算涨幅排行
"""

import threading
import time
from datetime import datetime
from typing import Dict, List, Optional, Callable
import yfinance as yf
import pandas as pd
from loguru import logger


class MarketScanner:
    """全市场扫描器"""

    def __init__(self, config: Dict):
        self.config = config
        self.callbacks: List[Callable] = []
        self.is_running = False
        self._thread = None

        # 缓存全市场数据
        self.market_data: Dict[str, Dict] = {}
        self.last_update: Optional[datetime] = None

        # 使用预定义的股票列表
        from src.data.stock_lists import get_stock_list, get_all_lists
        self.stock_lists = get_all_lists()

    def add_callback(self, callback: Callable):
        """添加数据更新回调"""
        self.callbacks.append(callback)

    def _notify_callbacks(self, data: Dict[str, Dict]):
        """通知所有回调"""
        for callback in self.callbacks:
            try:
                callback(data)
            except Exception as e:
                logger.error(f"回调执行失败: {e}")

    def scan_market(self, stock_list: str = 'sp500') -> Dict[str, Dict]:
        """扫描市场数据"""
        symbols = self.stock_lists.get(stock_list, self.stock_lists['sp500'])

        try:
            # 使用yfinance批量获取数据
            # 分批处理，避免请求过大
            batch_size = 50
            all_data = {}

            for i in range(0, len(symbols), batch_size):
                batch_symbols = symbols[i:i + batch_size]

                try:
                    # 批量下载数据
                    data = yf.download(
                        batch_symbols,
                        period="1d",
                        group_by='ticker',
                        progress=False,
                        threads=True
                    )

                    # 处理每个股票的数据
                    for symbol in batch_symbols:
                        try:
                            if len(batch_symbols) == 1:
                                # 单个股票的情况
                                ticker_data = data
                            else:
                                # 多个股票的情况
                                ticker_data = data[symbol] if symbol in data.columns.get_level_values(0) else None

                            if ticker_data is not None and not ticker_data.empty:
                                latest = ticker_data.iloc[-1]
                                open_price = ticker_data.iloc[0]['Open']
                                current_price = latest['Close']
                                volume = latest['Volume']

                                # 计算涨幅
                                change = current_price - open_price
                                change_percent = (change / open_price) * 100 if open_price > 0 else 0

                                all_data[symbol] = {
                                    'symbol': symbol,
                                    'current_price': float(current_price),
                                    'open_price': float(open_price),
                                    'high_price': float(latest['High']),
                                    'low_price': float(latest['Low']),
                                    'change': float(change),
                                    'change_percent': float(change_percent),
                                    'volume': int(volume),
                                    'volume_usd': float(volume * current_price),
                                    'timestamp': datetime.now()
                                }
                        except Exception as e:
                            logger.debug(f"处理{symbol}数据失败: {e}")
                            continue

                except Exception as e:
                    logger.error(f"批量获取数据失败: {e}")
                    continue

                # 避免请求过快
                time.sleep(0.5)

            self.market_data = all_data
            self.last_update = datetime.now()

            logger.info(f"市场扫描完成，获取到{len(all_data)}只股票数据")
            return all_data

        except Exception as e:
            logger.error(f"市场扫描失败: {e}")
            return {}

    def get_top_gainers(self, top_n: int = 30, stock_list: str = 'sp500') -> List[Dict]:
        """获取涨幅前N名"""
        if not self.market_data:
            self.scan_market(stock_list)

        # 按涨幅排序
        sorted_stocks = sorted(
            self.market_data.values(),
            key=lambda x: x.get('change_percent', 0),
            reverse=True
        )

        # 返回前N名
        return sorted_stocks[:top_n]

    def get_top_losers(self, top_n: int = 30, stock_list: str = 'sp500') -> List[Dict]:
        """获取跌幅前N名"""
        if not self.market_data:
            self.scan_market(stock_list)

        # 按涨幅排序（升序）
        sorted_stocks = sorted(
            self.market_data.values(),
            key=lambda x: x.get('change_percent', 0)
        )

        # 返回前N名
        return sorted_stocks[:top_n]

    def get_stock_data(self, symbol: str) -> Optional[Dict]:
        """获取单个股票数据"""
        return self.market_data.get(symbol)

    def start_periodic_scan(self, interval_seconds: int = 60, stock_list: str = 'sp500'):
        """启动定期扫描"""
        self.is_running = True
        self._thread = threading.Thread(
            target=self._periodic_scan_loop,
            args=(interval_seconds, stock_list),
            daemon=True
        )
        self._thread.start()
        logger.info(f"启动定期市场扫描，间隔{interval_seconds}秒")

    def _periodic_scan_loop(self, interval_seconds: int, stock_list: str):
        """定期扫描循环"""
        while self.is_running:
            try:
                self.scan_market(stock_list)
                self._notify_callbacks(self.market_data)
                time.sleep(interval_seconds)
            except Exception as e:
                logger.error(f"定期扫描失败: {e}")
                time.sleep(interval_seconds)

    def stop(self):
        """停止扫描"""
        self.is_running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("停止市场扫描")


class RealTimeMarketScanner:
    """实时市场扫描器（使用Finnhub WebSocket）"""

    def __init__(self, config: Dict):
        self.config = config
        self.api_key = config.get('data_sources', {}).get('finnhub', {}).get('api_key', '')
        self.callbacks: List[Callable] = []
        self.is_running = False
        self._thread = None

        # 缓存数据
        self.market_data: Dict[str, Dict] = {}

        # 股票列表
        self.symbols: List[str] = []

    def set_symbols(self, symbols: List[str]):
        """设置监控股票列表"""
        self.symbols = symbols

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

    def start(self, interval_seconds: int = 10):
        """启动实时扫描"""
        if not self.api_key:
            logger.error("Finnhub API密钥未配置")
            return

        self.is_running = True
        self._thread = threading.Thread(
            target=self._realtime_loop,
            args=(interval_seconds,),
            daemon=True
        )
        self._thread.start()
        logger.info(f"启动实时市场扫描，间隔{interval_seconds}秒")

    def _realtime_loop(self, interval_seconds: int):
        """实时扫描循环"""
        import finnhub

        try:
            client = finnhub.Client(api_key=self.api_key)

            while self.is_running:
                for symbol in self.symbols:
                    try:
                        quote = client.quote(symbol)
                        if quote:
                            data = {
                                'symbol': symbol,
                                'current_price': quote.get('c', 0),
                                'open_price': quote.get('o', 0),
                                'high_price': quote.get('h', 0),
                                'low_price': quote.get('l', 0),
                                'change': quote.get('d', 0),
                                'change_percent': quote.get('dp', 0),
                                'timestamp': datetime.now()
                            }
                            self.market_data[symbol] = data
                            self._notify_callbacks(symbol, data)
                    except Exception as e:
                        logger.debug(f"获取{symbol}行情失败: {e}")

                    # 避免API限制
                    time.sleep(0.1)

                time.sleep(interval_seconds)

        except Exception as e:
            logger.error(f"实时扫描失败: {e}")

    def stop(self):
        """停止扫描"""
        self.is_running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("停止实时市场扫描")

    def get_market_data(self) -> Dict[str, Dict]:
        """获取市场数据"""
        return self.market_data
