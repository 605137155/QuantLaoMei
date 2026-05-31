"""
策略引擎模块

负责检测股票是否触发特定策略
"""

from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from loguru import logger


@dataclass
class StrategySignal:
    """策略信号"""
    symbol: str
    strategy_name: str
    timestamp: datetime
    price: float
    change_percent: float
    volume_usd: float
    message: str


class BaseStrategy(ABC):
    """策略基类"""

    def __init__(self, name: str, config: Dict):
        self.name = name
        self.config = config
        self.signals: List[StrategySignal] = []

    @abstractmethod
    def check(self, symbol: str, data: Dict, history: List[Dict]) -> Optional[StrategySignal]:
        """检查是否触发策略"""
        pass

    def add_signal(self, signal: StrategySignal):
        """添加信号"""
        self.signals.append(signal)
        logger.info(f"策略信号: {signal.symbol} - {signal.strategy_name} - {signal.message}")


class SuddenRiseStrategy(BaseStrategy):
    """突然上涨策略"""

    def __init__(self, config: Dict):
        super().__init__("sudden_rise", config)
        self.threshold_percent = config.get('threshold_percent', 3)
        self.time_window_minutes = config.get('time_window_minutes', 5)

    def check(self, symbol: str, data: Dict, history: List[Dict]) -> Optional[StrategySignal]:
        """检查是否突然上涨"""
        if not history or len(history) < 2:
            return None

        current_price = data.get('current_price', 0)
        change_percent = data.get('change_percent', 0)

        # 检查涨幅是否超过阈值
        if change_percent < self.threshold_percent:
            return None

        # 检查是否在时间窗口内
        current_time = datetime.now()
        window_start = current_time - timedelta(minutes=self.time_window_minutes)

        # 检查历史数据中是否有低点
        recent_history = [
            h for h in history
            if h.get('timestamp', current_time) >= window_start
        ]

        if not recent_history:
            return None

        # 计算从窗口内最低点的涨幅
        min_price = min(h.get('current_price', current_price) for h in recent_history)
        rise_from_low = ((current_price - min_price) / min_price) * 100

        if rise_from_low >= self.threshold_percent:
            signal = StrategySignal(
                symbol=symbol,
                strategy_name=self.name,
                timestamp=current_time,
                price=current_price,
                change_percent=rise_from_low,
                volume_usd=data.get('volume_usd', 0),
                message=f"{symbol} 突然上涨 {rise_from_low:.2f}%"
            )
            self.add_signal(signal)
            return signal

        return None


class VolumeSurgeStrategy(BaseStrategy):
    """成交量放大策略"""

    def __init__(self, config: Dict):
        super().__init__("volume_surge", config)
        self.min_volume_usd = config.get('min_volume_usd', 50000)
        self.volume_multiplier = config.get('volume_multiplier', 2)

    def check(self, symbol: str, data: Dict, history: List[Dict]) -> Optional[StrategySignal]:
        """检查成交量是否放大"""
        current_volume_usd = data.get('volume_usd', 0)

        # 检查成交额是否超过最小阈值
        if current_volume_usd < self.min_volume_usd:
            return None

        # 计算平均成交额
        if not history or len(history) < 5:
            return None

        avg_volume_usd = sum(h.get('volume_usd', 0) for h in history[-10:]) / min(len(history), 10)

        # 检查成交额是否是平均的倍数
        if avg_volume_usd > 0 and current_volume_usd >= avg_volume_usd * self.volume_multiplier:
            signal = StrategySignal(
                symbol=symbol,
                strategy_name=self.name,
                timestamp=datetime.now(),
                price=data.get('current_price', 0),
                change_percent=data.get('change_percent', 0),
                volume_usd=current_volume_usd,
                message=f"{symbol} 成交量放大，成交额 ${current_volume_usd:,.0f}"
            )
            self.add_signal(signal)
            return signal

        return None


class CombinedStrategy(BaseStrategy):
    """组合策略"""

    def __init__(self, name: str, config: Dict, strategies: List[BaseStrategy]):
        super().__init__(name, config)
        self.strategies = strategies
        self.logic = config.get('logic', 'AND')

    def check(self, symbol: str, data: Dict, history: List[Dict]) -> Optional[StrategySignal]:
        """检查组合策略"""
        signals = []
        for strategy in self.strategies:
            signal = strategy.check(symbol, data, history)
            if signal:
                signals.append(signal)

        if not signals:
            return None

        # AND逻辑：所有策略都触发
        if self.logic == 'AND' and len(signals) == len(self.strategies):
            # 合并信号
            combined_message = " + ".join(s.message for s in signals)
            signal = StrategySignal(
                symbol=symbol,
                strategy_name=self.name,
                timestamp=datetime.now(),
                price=data.get('current_price', 0),
                change_percent=data.get('change_percent', 0),
                volume_usd=data.get('volume_usd', 0),
                message=f"{symbol} 触发组合策略: {combined_message}"
            )
            self.add_signal(signal)
            return signal

        # OR逻辑：任一策略触发
        if self.logic == 'OR' and signals:
            combined_message = " + ".join(s.message for s in signals)
            signal = StrategySignal(
                symbol=symbol,
                strategy_name=self.name,
                timestamp=datetime.now(),
                price=data.get('current_price', 0),
                change_percent=data.get('change_percent', 0),
                volume_usd=data.get('volume_usd', 0),
                message=f"{symbol} 触发组合策略: {combined_message}"
            )
            self.add_signal(signal)
            return signal

        return None


class StrategyEngine:
    """策略引擎"""

    def __init__(self, config: Dict):
        self.config = config
        self.strategies: Dict[str, BaseStrategy] = {}
        self.callbacks: List[Callable] = []
        self._initialize_strategies()

    def _initialize_strategies(self):
        """初始化策略"""
        strategies_config = self.config.get('strategies', {})

        # 初始化基础策略
        if 'sudden_rise' in strategies_config:
            self.strategies['sudden_rise'] = SuddenRiseStrategy(strategies_config['sudden_rise'])

        if 'volume_surge' in strategies_config:
            self.strategies['volume_surge'] = VolumeSurgeStrategy(strategies_config['volume_surge'])

        # 初始化组合策略
        combined_config = self.config.get('combined_strategies', {})
        for name, cfg in combined_config.items():
            conditions = cfg.get('conditions', [])
            sub_strategies = [self.strategies[c] for c in conditions if c in self.strategies]
            if sub_strategies:
                self.strategies[name] = CombinedStrategy(name, cfg, sub_strategies)

        logger.info(f"初始化策略: {list(self.strategies.keys())}")

    def add_callback(self, callback: Callable):
        """添加信号回调"""
        self.callbacks.append(callback)

    def _notify_callbacks(self, signal: StrategySignal):
        """通知所有回调"""
        for callback in self.callbacks:
            try:
                callback(signal)
            except Exception as e:
                logger.error(f"策略回调执行失败: {e}")

    def check_all(self, symbol: str, data: Dict, history: List[Dict]) -> List[StrategySignal]:
        """检查所有策略"""
        signals = []
        for name, strategy in self.strategies.items():
            try:
                signal = strategy.check(symbol, data, history)
                if signal:
                    signals.append(signal)
                    self._notify_callbacks(signal)
            except Exception as e:
                logger.error(f"策略{name}检查失败: {e}")
        return signals

    def get_strategy(self, name: str) -> Optional[BaseStrategy]:
        """获取策略"""
        return self.strategies.get(name)

    def get_all_signals(self) -> List[StrategySignal]:
        """获取所有信号"""
        all_signals = []
        for strategy in self.strategies.values():
            all_signals.extend(strategy.signals)
        return sorted(all_signals, key=lambda s: s.timestamp, reverse=True)
