"""
Finviz涨幅排行扫描模块

使用Finviz API获取全市场涨幅排行
注意：数据有15分钟延迟
"""

import threading
import time
from datetime import datetime
from typing import Dict, List, Optional, Callable
from loguru import logger

try:
    from finvizfinance.screener.overview import Overview
    HAS_FINVIZ = True
except ImportError:
    HAS_FINVIZ = False
    logger.warning("finvizfinance未安装")


class FinvizScanner:
    """Finviz涨幅排行扫描器"""

    def __init__(self, config: Dict):
        self.config = config
        self.is_running = False
        self._thread = None

        # 数据缓存
        self.market_data: Dict[str, Dict] = {}
        self.last_update: Optional[datetime] = None

        # 回调函数
        self.callbacks: List[Callable] = []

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

    def scan_market(self, top_n: int = 30) -> List[Dict]:
        """扫描市场，获取涨幅前N名"""
        if not HAS_FINVIZ:
            logger.error("finvizfinance未安装")
            return []

        try:
            logger.info("开始Finviz市场扫描...")
            start_time = time.time()

            # 使用Finviz screener获取涨幅排行
            screener = Overview()

            # 设置筛选条件：涨幅超过5%
            filters_dict = {
                'Change': 'Up 5%',
            }

            screener.set_filter(filters_dict=filters_dict)

            # 按涨幅降序排序，只获取前N名
            df = screener.screener_view(order='Change', limit=top_n, ascend=False)

            if df.empty:
                logger.warning("Finviz返回空数据")
                return []

            # 转换为标准格式
            all_data = []
            for _, row in df.iterrows():
                try:
                    symbol = str(row.get('Ticker', ''))
                    if not symbol:
                        continue

                    # 解析涨幅（Finviz返回的是小数，如1.4表示140%）
                    change_raw = row.get('Change', 0)
                    if isinstance(change_raw, str):
                        change_percent = float(change_raw.replace('%', '')) * 100
                    else:
                        change_percent = float(change_raw) * 100

                    # 解析价格
                    price_raw = row.get('Price', 0)
                    current_price = float(price_raw) if price_raw else 0

                    # 解析成交额
                    volume_raw = row.get('Volume', 0)
                    volume = int(float(volume_raw)) if volume_raw else 0
                    volume_usd = volume * current_price

                    data = {
                        'symbol': symbol,
                        'current_price': current_price,
                        'change_percent': change_percent,
                        'volume': volume,
                        'volume_usd': volume_usd,
                        'timestamp': datetime.now()
                    }
                    all_data.append(data)
                except Exception as e:
                    logger.debug(f"处理数据失败: {e}")
                    continue

            # 更新缓存
            self.market_data = {d['symbol']: d for d in all_data}
            self.last_update = datetime.now()

            elapsed = time.time() - start_time
            logger.info(f"Finviz扫描完成，{len(all_data)}只股票，耗时{elapsed:.1f}秒")

            return all_data

        except Exception as e:
            logger.error(f"Finviz扫描失败: {e}")
            return []

    def update_realtime_prices(self, alpaca_client=None):
        """使用Alpaca更新实时价格"""
        if not alpaca_client or not self.market_data:
            return

        try:
            symbols = list(self.market_data.keys())
            if not symbols:
                return

            from alpaca.data.requests import StockSnapshotRequest
            request = StockSnapshotRequest(symbol_or_symbols=symbols)
            snapshots = alpaca_client.get_stock_latest_bar(request)

            for symbol, bar in snapshots.items():
                if symbol in self.market_data:
                    self.market_data[symbol]['current_price'] = float(bar.close)

            logger.debug(f"更新了{len(snapshots)}只股票的实时价格")
        except Exception as e:
            logger.error(f"更新实时价格失败: {e}")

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
        logger.info(f"启动Finviz定期扫描，间隔{interval_seconds}秒")

    def _periodic_scan_loop(self, interval_seconds: int, top_n: int):
        """定期扫描循环"""
        while self.is_running:
            try:
                self.scan_market(top_n)
                self._notify_callbacks(self.market_data)
                time.sleep(interval_seconds)
            except Exception as e:
                logger.error(f"Finviz定期扫描失败: {e}")
                time.sleep(interval_seconds)

    def stop(self):
        """停止扫描"""
        self.is_running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("停止Finviz扫描")
