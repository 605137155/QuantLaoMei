"""
盘前异动检测模块

通过对比连续多次扫描的价格快照，检测短时间内（10~60秒）的突然异动。
"""

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from loguru import logger


@dataclass
class PriceSnapshot:
    """单次扫描的价格快照"""
    timestamp: float        # Unix 时间戳
    price: float            # 当前价格
    volume: int             # 当前成交量
    change_percent: float   # 当日涨幅
    relative_volume: Optional[float] = None  # 相对成交量


@dataclass
class SurgeRecord:
    """异动记录"""
    symbol: str
    price_before: float
    price_after: float
    price_change_pct: float     # 短时间涨幅（%）
    price_change_abs: float     # 短时间涨跌额
    time_diff: float            # 时间差（秒）
    volume_now: int             # 当前成交量
    relative_volume: Optional[float]  # 相对成交量
    timestamp: float


class PriceHistoryTracker:
    """价格历史追踪器

    为每只股票维护一个滚动窗口的价格快照队列。
    每次扫描时调用 record() 记录快照，然后调用 detect_surge() 检测异动。
    """

    def __init__(self, max_snapshots: int = 10):
        """
        Args:
            max_snapshots: 每只股票最多保留的快照数量（默认10个，约100秒历史）
        """
        self.max_snapshots = max_snapshots
        # symbol -> deque of PriceSnapshot
        self._history: Dict[str, deque] = {}

    def record(self, symbol: str, price: float, volume: int,
               change_percent: float, relative_volume: Optional[float] = None):
        """记录一次价格快照

        Args:
            symbol: 股票代码
            price: 当前价格
            volume: 当前成交量
            change_percent: 当日涨幅
            relative_volume: 相对成交量（可选）
        """
        if symbol not in self._history:
            self._history[symbol] = deque(maxlen=self.max_snapshots)

        snapshot = PriceSnapshot(
            timestamp=time.time(),
            price=price,
            volume=volume,
            change_percent=change_percent,
            relative_volume=relative_volume
        )
        self._history[symbol].append(snapshot)

    def detect_surge(self, symbol: str, current_price: float,
                     time_window: float = 30.0,
                     min_change_pct: float = 2.0,
                     min_volume: int = 1000) -> Optional[SurgeRecord]:
        """检测某只股票在指定时间窗口内是否出现突然异动

        Args:
            symbol: 股票代码
            current_price: 当前价格
            time_window: 检测时间窗口（秒），默认30秒
            min_change_pct: 最小涨幅阈值（%），默认2%
            min_volume: 最小成交量阈值

        Returns:
            SurgeRecord 如果检测到异动，否则 None
        """
        history = self._history.get(symbol)
        if not history or len(history) < 2:
            return None

        now = time.time()
        cutoff = now - time_window

        # 找到时间窗口内最早的价格快照
        earliest_in_window = None
        for snap in history:
            if snap.timestamp >= cutoff:
                earliest_in_window = snap
                break

        if earliest_in_window is None:
            return None

        # 计算价格变化
        price_before = earliest_in_window.price
        if price_before <= 0:
            return None

        price_change_abs = current_price - price_before
        price_change_pct = (price_change_abs / price_before) * 100
        time_diff = now - earliest_in_window.timestamp

        # 获取最新的快照信息
        latest = history[-1]

        # 判断是否满足异动条件
        if (abs(price_change_pct) >= min_change_pct and
                latest.volume >= min_volume):
            return SurgeRecord(
                symbol=symbol,
                price_before=price_before,
                price_after=current_price,
                price_change_pct=price_change_pct,
                price_change_abs=price_change_abs,
                time_diff=time_diff,
                volume_now=latest.volume,
                relative_volume=latest.relative_volume,
                timestamp=now
            )

        return None

    def get_history(self, symbol: str) -> List[PriceSnapshot]:
        """获取某只股票的快照历史"""
        return list(self._history.get(symbol, []))

    def clear(self, symbol: Optional[str] = None):
        """清除历史数据"""
        if symbol:
            self._history.pop(symbol, None)
        else:
            self._history.clear()

    def get_tracked_symbols(self) -> List[str]:
        """获取所有正在追踪的股票代码"""
        return list(self._history.keys())
