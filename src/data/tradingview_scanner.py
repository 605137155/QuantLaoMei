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

        # 数据缓存（涨幅排行）
        self.market_data: Dict[str, Dict] = {}
        self.last_update: Optional[datetime] = None

        # 数据缓存（异常成交量排行，独立缓存）
        self.volume_data: Dict[str, Dict] = {}
        self.volume_last_update: Optional[datetime] = None

        # 数据缓存（盘前涨幅排行，独立缓存）
        self.premarket_data: Dict[str, Dict] = {}
        self.premarket_last_update: Optional[datetime] = None

        # 数据缓存（盘前异动排行，独立缓存）
        self.surge_data: Dict[str, Dict] = {}
        self.surge_last_update: Optional[datetime] = None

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
            'columns': [
                'name', 'close', 'change', 'change_abs', 'volume', 'market_cap_basic',
                'premarket_close', 'premarket_change', 'premarket_change_abs', 'premarket_volume',
                'change|5', 'relative_volume_10d_calc', 'average_volume_10d_calc', 'open'
            ],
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
                                    # 盘前数据（盘前时段外可能为 None）
                                    'premarket_price': float(d[6]) if len(d) > 6 and d[6] else None,
                                    'premarket_change': float(d[7]) if len(d) > 7 and d[7] else None,
                                    'premarket_change_abs': float(d[8]) if len(d) > 8 and d[8] else None,
                                    'premarket_volume': int(float(d[9])) if len(d) > 9 and d[9] else 0,
                                    # 近5分钟涨幅
                                    'change_5m': float(d[10]) if len(d) > 10 and d[10] is not None else None,
                                    # 相对成交量（当前/10日均量，>1表示放量）
                                    'relative_volume': float(d[11]) if len(d) > 11 and d[11] is not None else None,
                                    # 10日平均成交量
                                    'avg_volume_10d': int(float(d[12])) if len(d) > 12 and d[12] else 0,
                                    # 当日开盘价
                                    'open_price': float(d[13]) if len(d) > 13 and d[13] else None,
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

    def scan_premarket(self, top_n: int = 30, min_premarket_change: float = 5.0) -> List[Dict]:
        """专门扫描盘前涨幅排行

        使用 premarket_change 过滤和排序，不依赖 change（当日涨幅）。
        解决盘前阶段 change 字段不准确的问题。

        Args:
            top_n: 返回前N名
            min_premarket_change: 盘前涨幅最低阈值（%），默认 5%
        """
        url = 'https://scanner.tradingview.com/america/scan'

        payload = {
            'columns': [
                'name', 'close', 'change', 'change_abs', 'volume', 'market_cap_basic',
                'premarket_close', 'premarket_change', 'premarket_change_abs', 'premarket_volume',
                'open'
            ],
            'filter': [
                {'left': 'premarket_change', 'operation': 'greater', 'right': min_premarket_change},
                {'left': 'is_primary', 'operation': 'equal', 'right': True},
                {'left': 'exchange', 'operation': 'in_range', 'right': ['NYSE', 'NASDAQ', 'AMEX']}
            ],
            'options': {'lang': 'en'},
            'range': [0, top_n],
            'sort': {'sortBy': 'premarket_change', 'sortOrder': 'desc'},
            'symbols': {'query': {'types': ['stock', 'dr']}}
        }

        for attempt in range(self.max_retries):
            try:
                logger.info(f"TradingView盘前扫描尝试 {attempt + 1}/{self.max_retries}...")
                start_time = time.time()

                response = requests.post(
                    url,
                    json=payload,
                    headers=self._get_headers(),
                    timeout=10
                )

                elapsed = time.time() - start_time

                if response.status_code == 200:
                    data = response.json()
                    symbols = data.get('data', [])

                    all_data = []
                    for item in symbols:
                        try:
                            d = item.get('d', [])
                            if len(d) >= 5:
                                full_symbol = item.get('s', '')
                                symbol = full_symbol.split(':')[-1] if ':' in full_symbol else full_symbol

                                data_entry = {
                                    'symbol': symbol,
                                    'full_symbol': full_symbol,
                                    'name': d[0] if len(d) > 0 else '',
                                    'current_price': float(d[6]) if len(d) > 6 and d[6] else float(d[1]) if d[1] else 0,  # 优先用 premarket_close
                                    'change_percent': float(d[7]) if len(d) > 7 and d[7] else float(d[2]) if d[2] else 0,  # 优先用 premarket_change
                                    'change_abs': float(d[8]) if len(d) > 8 and d[8] else float(d[3]) if d[3] else 0,
                                    'volume': int(float(d[9])) if len(d) > 9 and d[9] else int(float(d[4])) if d[4] else 0,  # 优先用 premarket_volume
                                    'market_cap': float(d[5]) if len(d) > 5 and d[5] else 0,
                                    'premarket_price': float(d[6]) if len(d) > 6 and d[6] else None,
                                    'premarket_change': float(d[7]) if len(d) > 7 and d[7] else None,
                                    'premarket_change_abs': float(d[8]) if len(d) > 8 and d[8] else None,
                                    'premarket_volume': int(float(d[9])) if len(d) > 9 and d[9] else 0,
                                    'open_price': float(d[10]) if len(d) > 10 and d[10] else None,
                                    'timestamp': datetime.now()
                                }
                                all_data.append(data_entry)
                        except Exception as e:
                            logger.debug(f"处理盘前数据失败: {e}")
                            continue

                    self.premarket_data = {d['symbol']: d for d in all_data}
                    self.premarket_last_update = datetime.now()

                    logger.info(f"TradingView盘前扫描完成，{len(all_data)}只股票（盘前涨幅>{min_premarket_change}%），耗时{elapsed:.1f}秒")
                    return all_data

                elif response.status_code == 429:
                    logger.warning(f"TradingView限流(429)，等待{self.backoff_on_429}秒后重试...")
                    time.sleep(self.backoff_on_429)
                    continue

                else:
                    logger.error(f"TradingView盘前请求失败: {response.status_code}")
                    if attempt < self.max_retries - 1:
                        time.sleep(2)
                    continue

            except Exception as e:
                logger.error(f"TradingView盘前扫描失败: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(2)
                    continue

        logger.error("TradingView盘前扫描失败，已达到最大重试次数")
        return []

    def get_premarket_top_gainers(self, top_n: int = 30) -> List[Dict]:
        """获取盘前涨幅前N名（从专用缓存）"""
        if not self.premarket_data:
            return self.scan_premarket(top_n)

        sorted_data = sorted(
            self.premarket_data.values(),
            key=lambda x: x.get('premarket_change', 0) or 0,
            reverse=True
        )
        return sorted_data[:top_n]

    def scan_volume_surge(self, top_n: int = 30) -> List[Dict]:
        """独立扫描异常成交量排行（不受涨幅过滤限制）

        按 relative_volume_10d_calc 降序排列，不设涨幅门槛。
        """
        url = 'https://scanner.tradingview.com/america/scan'

        payload = {
            'columns': [
                'name', 'close', 'change', 'change_abs', 'volume', 'market_cap_basic',
                'relative_volume_10d_calc', 'average_volume_10d_calc', 'open'
            ],
            'filter': [
                {'left': 'relative_volume_10d_calc', 'operation': 'greater', 'right': 1.5},
                {'left': 'is_primary', 'operation': 'equal', 'right': True},
                {'left': 'exchange', 'operation': 'in_range', 'right': ['NYSE', 'NASDAQ', 'AMEX']},
                {'left': 'volume', 'operation': 'greater', 'right': 10000}
            ],
            'options': {'lang': 'en'},
            'range': [0, top_n],
            'sort': {'sortBy': 'relative_volume_10d_calc', 'sortOrder': 'desc'},
            'symbols': {'query': {'types': ['stock', 'dr']}}
        }

        for attempt in range(self.max_retries):
            try:
                logger.info(f"TradingView异常成交量扫描尝试 {attempt + 1}/{self.max_retries}...")
                start_time = time.time()

                response = requests.post(
                    url,
                    json=payload,
                    headers=self._get_headers(),
                    timeout=10
                )

                elapsed = time.time() - start_time

                if response.status_code == 200:
                    data = response.json()
                    symbols = data.get('data', [])

                    all_data = []
                    for item in symbols:
                        try:
                            d = item.get('d', [])
                            if len(d) >= 6:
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
                                    'relative_volume': float(d[6]) if len(d) > 6 and d[6] is not None else None,
                                    'avg_volume_10d': int(float(d[7])) if len(d) > 7 and d[7] else 0,
                                    'open_price': float(d[8]) if len(d) > 8 and d[8] else None,
                                    'timestamp': datetime.now()
                                }
                                all_data.append(data_entry)
                        except Exception as e:
                            logger.debug(f"处理异常成交量数据失败: {e}")
                            continue

                    self.volume_data = {d['symbol']: d for d in all_data}
                    self.volume_last_update = datetime.now()

                    logger.info(f"TradingView异常成交量扫描完成，{len(all_data)}只股票，耗时{elapsed:.1f}秒")
                    return all_data

                elif response.status_code == 429:
                    logger.warning(f"TradingView限流(429)，等待{self.backoff_on_429}秒后重试...")
                    time.sleep(self.backoff_on_429)
                    continue

                else:
                    logger.error(f"TradingView异常成交量请求失败: {response.status_code}")
                    if attempt < self.max_retries - 1:
                        time.sleep(2)
                    continue

            except Exception as e:
                logger.error(f"TradingView异常成交量扫描失败: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(2)
                continue

        logger.error("TradingView异常成交量扫描失败，已达到最大重试次数")
        return []

    def scan_premarket_surge(self, top_n: int = 30, min_change: float = 15.0) -> List[Dict]:
        """扫描盘前异动（涨幅超过阈值的股票）

        直接由 TradingView API 筛选，不做本地计算。
        盘前时段 TradingView 的 change 字段即为盘前涨幅。

        Args:
            top_n: 返回前N名
            min_change: 最小涨幅阈值（%），默认 15%
        """
        url = 'https://scanner.tradingview.com/america/scan'

        payload = {
            'columns': [
                'name', 'close', 'change', 'change_abs', 'volume', 'market_cap_basic',
                'open', 'relative_volume_10d_calc'
            ],
            'filter': [
                {'left': 'change', 'operation': 'greater', 'right': min_change},
                {'left': 'is_primary', 'operation': 'equal', 'right': True},
                {'left': 'exchange', 'operation': 'in_range', 'right': ['NYSE', 'NASDAQ', 'AMEX']},
                {'left': 'volume', 'operation': 'greater', 'right': 1000}
            ],
            'options': {'lang': 'en'},
            'range': [0, top_n],
            'sort': {'sortBy': 'change', 'sortOrder': 'desc'},
            'symbols': {'query': {'types': ['stock', 'dr']}}
        }

        for attempt in range(self.max_retries):
            try:
                logger.info(f"TradingView盘前异动扫描尝试 {attempt + 1}/{self.max_retries}...")
                start_time = time.time()

                response = requests.post(
                    url,
                    json=payload,
                    headers=self._get_headers(),
                    timeout=10
                )

                elapsed = time.time() - start_time

                if response.status_code == 200:
                    data = response.json()
                    symbols = data.get('data', [])

                    all_data = []
                    for item in symbols:
                        try:
                            d = item.get('d', [])
                            if len(d) >= 5:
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
                                    'open_price': float(d[6]) if len(d) > 6 and d[6] else None,
                                    'relative_volume': float(d[7]) if len(d) > 7 and d[7] is not None else None,
                                    'timestamp': datetime.now()
                                }
                                all_data.append(data_entry)
                        except Exception as e:
                            logger.debug(f"处理盘前异动数据失败: {e}")
                            continue

                    self.surge_data = {d['symbol']: d for d in all_data}
                    self.surge_last_update = datetime.now()

                    logger.info(f"TradingView盘前异动扫描完成，{len(all_data)}只股票（涨幅>{min_change}%），耗时{elapsed:.1f}秒")
                    return all_data

                elif response.status_code == 429:
                    logger.warning(f"TradingView限流(429)，等待{self.backoff_on_429}秒后重试...")
                    time.sleep(self.backoff_on_429)
                    continue

                else:
                    logger.error(f"TradingView盘前异动请求失败: {response.status_code}")
                    if attempt < self.max_retries - 1:
                        time.sleep(2)
                    continue

            except Exception as e:
                logger.error(f"TradingView盘前异动扫描失败: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(2)
                continue

        logger.error("TradingView盘前异动扫描失败，已达到最大重试次数")
        return []

    def get_premarket_surge(self, top_n: int = 30, min_change: float = 15.0) -> List[Dict]:
        """从已有 market_data 中筛选涨幅超过阈值的股票（盘前异动）

        不发额外请求，直接从上次 scan_market 的结果中筛选。

        Args:
            top_n: 返回前N名
            min_change: 最小涨幅阈值（%），默认 15%

        Returns:
            按涨幅降序排列的异动股票列表
        """
        if not self.market_data:
            return []

        # 从 market_data 中筛选涨幅 >= min_change 的股票
        filtered = [
            v for v in self.market_data.values()
            if (v.get('change_percent', 0) or 0) >= min_change
        ]
        sorted_data = sorted(
            filtered,
            key=lambda x: x.get('change_percent', 0),
            reverse=True
        )
        return sorted_data[:top_n]

    def get_top_gainers(self, top_n: int = 30, phase: str = 'regular') -> List[Dict]:
        """获取涨幅前N名

        Args:
            top_n: 返回前N名
            phase: 市场阶段 ('pre_market', 'regular', 'after_hours')
                   pre_market 时按 premarket_change 排序，否则按 change_percent 排序
        """
        if not self.market_data:
            return self.scan_market(top_n)

        # 根据阶段选择排序字段
        if phase == 'pre_market':
            sort_key = 'premarket_change'
            # 盘前：过滤掉没有盘前数据的股票
            filtered = {
                k: v for k, v in self.market_data.items()
                if v.get('premarket_price') is not None and v.get('premarket_change') is not None
            }
        else:
            sort_key = 'change_percent'
            filtered = self.market_data

        # 从缓存中获取
        sorted_data = sorted(
            filtered.values(),
            key=lambda x: x.get(sort_key) or 0,
            reverse=True
        )
        return sorted_data[:top_n]

    def get_top_volume_surge(self, top_n: int = 30) -> List[Dict]:
        """获取相对成交量最高的股票（异常放量排行）

        Returns:
            按 relative_volume 降序排列的股票列表
        """
        if not self.volume_data:
            return self.scan_volume_surge(top_n)

        # 从独立缓存中获取，已按 relative_volume 排序
        sorted_data = sorted(
            self.volume_data.values(),
            key=lambda x: x.get('relative_volume', 0),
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
        volume_scan_counter = 0
        premarket_scan_counter = 0
        while self.is_running:
            try:
                # 执行涨幅扫描（一次请求拿到所有数据）
                self.scan_market(top_n)
                self._notify_callbacks(self.market_data)

                # 每轮额外执行盘前扫描（盘前阶段）
                premarket_scan_counter += 1
                if premarket_scan_counter >= 2:
                    premarket_scan_counter = 0
                    time.sleep(1)
                    self.scan_premarket(top_n, min_premarket_change=5.0)

                # 每3轮额外执行一次异常成交量扫描（独立请求）
                volume_scan_counter += 1
                if volume_scan_counter >= 3:
                    volume_scan_counter = 0
                    time.sleep(1)
                    self.scan_volume_surge(top_n)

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
