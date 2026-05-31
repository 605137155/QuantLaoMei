"""
Alpaca数据采集模块

使用Alpaca-py API获取实时美股数据
"""

import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from loguru import logger

try:
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest, StockLatestBarRequest, StockSnapshotRequest
    from alpaca.data.timeframe import TimeFrame
    from alpaca.trading.client import TradingClient
    from alpaca.trading.requests import GetAssetsRequest
    from alpaca.trading.enums import AssetClass, AssetStatus
    HAS_ALPACA = True
except ImportError:
    HAS_ALPACA = False
    logger.warning("alpaca-py未安装")

try:
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest, StockLatestBarRequest, StockSnapshotRequest
    from alpaca.data.timeframe import TimeFrame
    from alpaca.trading.client import TradingClient
    from alpaca.trading.requests import GetAssetsRequest
    from alpaca.trading.enums import AssetClass, AssetStatus
    HAS_ALPACA = True
except ImportError:
    HAS_ALPACA = False
    logger.warning("alpaca-py未安装")


class AlpacaCollector:
    """Alpaca数据采集器"""

    def __init__(self, config: Dict):
        self.config = config
        self.data_client = None
        self.trading_client = None
        self.is_running = False
        self._thread = None

        # 数据缓存
        self.market_data: Dict[str, Dict] = {}
        self.last_update: Optional[datetime] = None

        # 回调函数
        self.callbacks: List[Callable] = []

        # 初始化API
        self._init_api()

    def _init_api(self):
        """初始化Alpaca API"""
        if not HAS_ALPACA:
            logger.error("alpaca-py未安装")
            return

        alpaca_config = self.config.get('data_sources', {}).get('alpaca', {})
        api_key = alpaca_config.get('api_key', '')
        secret_key = alpaca_config.get('secret_key', '')

        if not api_key or not secret_key or api_key == 'your_alpaca_api_key':
            logger.warning("Alpaca API密钥未配置")
            return

        try:
            # 数据客户端
            self.data_client = StockHistoricalDataClient(api_key, secret_key)
            # 交易客户端（Paper Trading）
            self.trading_client = TradingClient(api_key, secret_key, paper=True)
            logger.info("Alpaca API初始化成功")
        except Exception as e:
            logger.error(f"Alpaca API初始化失败: {e}")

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

    def get_all_assets(self) -> List[str]:
        """获取所有可交易的美股"""
        if not self.trading_client:
            return []

        try:
            request = GetAssetsRequest(
                asset_class=AssetClass.US_EQUITY,
                status=AssetStatus.ACTIVE
            )
            assets = self.trading_client.get_all_assets(request)
            return [asset.symbol for asset in assets if asset.tradable]
        except Exception as e:
            logger.error(f"获取资产列表失败: {e}")
            return []

    def _is_valid_stock(self, symbol: str) -> bool:
        """判断是否是有效的主板股票"""
        # 过滤权证（以W结尾）
        if symbol.endswith('W') or symbol.endswith('WS'):
            return False
        # 过滤特殊符号
        if '.' in symbol or '^' in symbol:
            return False
        # 过滤单位信托
        if symbol.endswith('U') and len(symbol) <= 4:
            return False
        # 过滤SPAC单位
        if symbol.endswith('U') and len(symbol) == 5:
            return False
        return True

    def scan_market(self, top_n: int = 30) -> List[Dict]:
        """扫描市场，获取涨幅前N名（按昨日收盘价到今日收盘价计算）"""
        if not self.data_client:
            logger.error("Alpaca API未初始化")
            return []

        try:
            # 获取所有可交易的股票
            all_symbols = self.get_all_assets()
            logger.info(f"获取到{len(all_symbols)}只可交易股票")

            if not all_symbols:
                return []

            # 过滤出主板股票
            symbols = [s for s in all_symbols if self._is_valid_stock(s)]
            logger.info(f"过滤后剩余{len(symbols)}只主板股票")

            # 先获取历史数据（昨日收盘价）
            yesterday_closes = {}
            try:
                from alpaca.data.requests import StockBarsRequest
                from alpaca.data.timeframe import TimeFrame

                # 分批获取历史数据
                for i in range(0, len(symbols), 200):
                    batch_symbols = symbols[i:i + 200]
                    try:
                        request = StockBarsRequest(
                            symbol_or_symbols=batch_symbols,
                            timeframe=TimeFrame.Day,
                            start=datetime.now() - timedelta(days=5)
                        )
                        bars = self.data_client.get_stock_bars(request)
                        df = bars.df

                        for symbol in batch_symbols:
                            if symbol in df.index.get_level_values(0):
                                stock_data = df.loc[symbol]
                                if len(stock_data) >= 2:
                                    yesterday_closes[symbol] = float(stock_data.iloc[-2]['close'])

                        time.sleep(0.3)
                    except Exception as e:
                        logger.debug(f"获取历史数据失败: {e}")
                        continue

                logger.info(f"获取到{len(yesterday_closes)}只股票的昨日收盘价")
            except Exception as e:
                logger.error(f"获取历史数据失败: {e}")

            # 分批获取当前数据
            batch_size = 200
            all_data = []

            for i in range(0, len(symbols), batch_size):
                batch_symbols = symbols[i:i + batch_size]

                try:
                    # 使用Snapshot获取当前价格
                    request = StockSnapshotRequest(symbol_or_symbols=batch_symbols)
                    snapshots = self.data_client.get_stock_snapshot(request)

                    for symbol, snapshot in snapshots.items():
                        try:
                            # 获取当前价格（最新成交价）
                            current_price = 0
                            if snapshot.latest_trade:
                                current_price = float(snapshot.latest_trade.price)
                            elif snapshot.latest_quote:
                                current_price = (float(snapshot.latest_quote.bid_price) + float(snapshot.latest_quote.ask_price)) / 2

                            if current_price <= 0:
                                continue

                            # 获取今日数据
                            open_price = float(snapshot.daily_bar.open) if snapshot.daily_bar else current_price
                            high_price = float(snapshot.daily_bar.high) if snapshot.daily_bar else current_price
                            low_price = float(snapshot.daily_bar.low) if snapshot.daily_bar else current_price
                            volume = int(snapshot.daily_bar.volume) if snapshot.daily_bar else 0

                            # 计算成交额
                            volume_usd = volume * current_price

                            # 过滤成交额太小的（小于5千美金）
                            if volume_usd < 5000:
                                continue

                            # 获取昨日收盘价
                            prev_close = yesterday_closes.get(symbol, 0)

                            # 如果没有昨日收盘价，使用今日开盘价
                            if prev_close <= 0:
                                prev_close = open_price

                            if prev_close <= 0:
                                continue

                            # 按昨日收盘价到今日收盘价计算涨幅
                            change = current_price - prev_close
                            change_percent = (change / prev_close) * 100 if prev_close > 0 else 0

                            data = {
                                'symbol': symbol,
                                'current_price': current_price,
                                'open_price': open_price,
                                'high_price': high_price,
                                'low_price': low_price,
                                'prev_close': prev_close,
                                'change': change,
                                'change_percent': change_percent,
                                'volume': volume,
                                'volume_usd': volume_usd,
                                'timestamp': datetime.now()
                            }
                            all_data.append(data)
                        except Exception as e:
                            logger.debug(f"处理{symbol}数据失败: {e}")

                    # 避免API限制
                    time.sleep(0.3)

                except Exception as e:
                    logger.error(f"批量获取数据失败: {e}")
                    continue

            # 按涨幅排序
            all_data.sort(key=lambda x: x.get('change_percent', 0), reverse=True)

            # 更新缓存
            self.market_data = {d['symbol']: d for d in all_data}
            self.last_update = datetime.now()

            logger.info(f"市场扫描完成，筛选后{len(all_data)}只有效股票")

            # 返回前N名
            return all_data[:top_n]

        except Exception as e:
            logger.error(f"市场扫描失败: {e}")
            return []

    def get_top_gainers(self, top_n: int = 30) -> List[Dict]:
        """获取涨幅前N名"""
        if not self.market_data:
            return self.scan_market(top_n)

        # 从缓存中获取
        sorted_data = sorted(
            self.market_data.values(),
            key=lambda x: x.get('change_percent', 0),
            reverse=True
        )
        return sorted_data[:top_n]

    def start_periodic_scan(self, interval_seconds: int = 60, top_n: int = 30):
        """启动定期扫描"""
        self.is_running = True
        self._thread = threading.Thread(
            target=self._periodic_scan_loop,
            args=(interval_seconds, top_n),
            daemon=True
        )
        self._thread.start()
        logger.info(f"启动定期市场扫描，间隔{interval_seconds}秒")

    def _periodic_scan_loop(self, interval_seconds: int, top_n: int):
        """定期扫描循环"""
        while self.is_running:
            try:
                self.scan_market(top_n)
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
