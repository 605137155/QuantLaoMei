"""
TradingView涨幅排行扫描模块

使用TradingView scanner API获取实时涨幅排行
"""

import threading
import time
import random
import requests
from datetime import datetime
from typing import Dict, List, Optional, Callable
from loguru import logger


class TradingViewScanner:
    """TradingView涨幅排行扫描器"""

    def __init__(self, config: Dict):
        self.config = config
        self.is_running = False
        self._thread = None

        # 数据缓存
        self.market_data: Dict[str, Dict] = {}
        self.last_update: Optional[datetime] = None

        # 回调函数
        self.callbacks: List[Callable] = []

        # 爬取配置
        self.scan_config = config.get('tradingview', {})
        self.interval = self.scan_config.get('interval', 10)  # 默认10秒
        self.random_delay = self.scan_config.get('random_delay', (1, 3))  # 随机延迟
        self.max_retries = self.scan_config.get('max_retries', 3)  # 最大重试次数
        self.backoff_on_429 = self.scan_config.get('backoff_on_429', 60)  # 429错误后等待时间

        # User-Agent轮换
        self.user_agents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15'
        ]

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

    def _get_headers(self) -> Dict[str, str]:
        """获取随机User-Agent的headers"""
        return {
            'User-Agent': random.choice(self.user_agents),
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'Accept-Language': 'en-US,en;q=0.9',
            'Origin': 'https://www.tradingview.com',
            'Referer': 'https://www.tradingview.com/'
        }

    def scan_market(self, top_n: int = 30) -> List[Dict]:
        """扫描市场，获取涨幅前N名"""
        url = 'https://scanner.tradingview.com/america/scan'

        # 请求参数
        payload = {
            'columns': ['name', 'close', 'change', 'change_abs', 'volume', 'market_cap_basic'],
            'filter': [
                {'left': 'change', 'operation': 'greater', 'right': 5},
                {'left': 'is_primary', 'operation': 'equal', 'right': True},
                {'left': 'exchange', 'operation': 'in_range', 'right': ['NYSE', 'NASDAQ', 'AMEX']}
            ],
            'options': {'lang': 'en'},
            'range': [0, top_n],
            'sort': {'sortBy': 'change', 'sortOrder': 'desc'},
            'symbols': {'query': {'types': ['stock', 'dr']}}
        }

        # 重试逻辑
        for attempt in range(self.max_retries):
            try:
                logger.info(f"TradingView扫描尝试 {attempt + 1}/{self.max_retries}...")
                start_time = time.time()

                response = requests.post(
                    url,
                    json=payload,
                    headers=self._get_headers(),
                    timeout=10
                )

                elapsed = time.time() - start_time

                # 处理响应
                if response.status_code == 200:
                    data = response.json()
                    total = data.get('totalCount', 0)
                    symbols = data.get('data', [])

                    # 转换为标准格式
                    all_data = []
                    for item in symbols:
                        try:
                            d = item.get('d', [])
                            if len(d) >= 5:
                                # 解析symbol（去掉交易所前缀）
                                full_symbol = item.get('s', '')
                                symbol = full_symbol.split(':')[-1] if ':' in full_symbol else full_symbol

                                data_entry = {
                                    'symbol': symbol,
                                    'full_symbol': full_symbol,
                                    'name': d[0] if len(d) > 0 else '',
                                    'current_price': float(d[1]) if d[1] else 0,
                                    'change_percent': float(d[2]) if d[2] else 0,
                                    'change_abs': float(d[3]) if d[3] else 0,
                                    'volume': int(float(d[4])) if d[4] else 0,
                                    'market_cap': float(d[5]) if len(d) > 5 and d[5] else 0,
                                    'timestamp': datetime.now()
                                }
                                all_data.append(data_entry)
                        except Exception as e:
                            logger.debug(f"处理数据失败: {e}")
                            continue

                    # 更新缓存
                    self.market_data = {d['symbol']: d for d in all_data}
                    self.last_update = datetime.now()

                    logger.info(f"TradingView扫描完成，{len(all_data)}只股票，耗时{elapsed:.1f}秒")
                    return all_data

                elif response.status_code == 429:
                    # 被限流，等待后重试
                    logger.warning(f"TradingView限流(429)，等待{self.backoff_on_429}秒后重试...")
                    time.sleep(self.backoff_on_429)
                    continue

                else:
                    logger.error(f"TradingView请求失败: {response.status_code}")
                    if attempt < self.max_retries - 1:
                        time.sleep(2)
                    continue

            except Exception as e:
                logger.error(f"TradingView扫描失败: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(2)
                continue

        logger.error("TradingView扫描失败，已达到最大重试次数")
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

    def start_periodic_scan(self, interval_seconds: int = 10, top_n: int = 30):
        """启动定期扫描"""
        self.is_running = True
        self.interval = interval_seconds
        self._thread = threading.Thread(
            target=self._periodic_scan_loop,
            args=(top_n,),
            daemon=True
        )
        self._thread.start()
        logger.info(f"启动TradingView定期扫描，间隔{interval_seconds}秒")

    def _periodic_scan_loop(self, top_n: int):
        """定期扫描循环"""
        while self.is_running:
            try:
                # 执行扫描
                self.scan_market(top_n)
                self._notify_callbacks(self.market_data)

                # 随机延迟
                delay = self.interval + random.uniform(*self.random_delay)
                time.sleep(delay)

            except Exception as e:
                logger.error(f"TradingView定期扫描失败: {e}")
                time.sleep(self.interval)

    def stop(self):
        """停止扫描"""
        self.is_running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("停止TradingView扫描")
