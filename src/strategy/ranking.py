"""
涨幅排行榜模块

负责计算和维护涨幅前N名的股票列表
"""

from datetime import datetime, time
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from loguru import logger


@dataclass
class StockRanking:
    """股票排名数据"""
    rank: int
    symbol: str
    current_price: float
    change_percent: float
    volume_usd: float
    market_phase: str  # pre_market, regular, after_hours
    timestamp: datetime
    change_5m: Optional[float] = None  # 近5分钟涨幅（%）
    open_price: Optional[float] = None  # 当日开盘价


class MarketPhaseDetector:
    """市场阶段检测器"""

    def __init__(self, config: Dict):
        self.config = config
        self.phases = config.get('market_phases', {})

    def get_current_phase(self) -> str:
        """获取当前市场阶段"""
        now = datetime.now()
        current_time = now.time()

        # 检查盘前
        pre_market = self.phases.get('pre_market', {})
        if pre_market.get('enabled', True):
            start = self._parse_time(pre_market.get('start_time', '04:00'))
            end = self._parse_time(pre_market.get('end_time', '09:30'))
            if start <= current_time < end:
                return 'pre_market'

        # 检查盘中
        regular = self.phases.get('regular', {})
        if regular.get('enabled', True):
            start = self._parse_time(regular.get('start_time', '09:30'))
            end = self._parse_time(regular.get('end_time', '16:00'))
            if start <= current_time < end:
                return 'regular'

        # 检查盘后
        after_hours = self.phases.get('after_hours', {})
        if after_hours.get('enabled', True):
            start = self._parse_time(after_hours.get('start_time', '16:00'))
            end = self._parse_time(after_hours.get('end_time', '20:00'))
            if start <= current_time < end:
                return 'after_hours'

        return 'closed'

    def get_phase_name(self, phase: str) -> str:
        """获取阶段中文名称"""
        phase_names = {
            'pre_market': '盘前',
            'regular': '盘中',
            'after_hours': '盘后',
            'closed': '休市'
        }
        return phase_names.get(phase, '未知')

    def _parse_time(self, time_str: str) -> time:
        """解析时间字符串"""
        hour, minute = map(int, time_str.split(':'))
        return time(hour, minute)


class RankingManager:
    """涨幅排行榜管理器"""

    def __init__(self, config: Dict):
        self.config = config
        self.ranking_config = config.get('ranking', {})
        self.top_n = self.ranking_config.get('top_n', 30)
        self.phase_detector = MarketPhaseDetector(config)

        # 存储各阶段的排名数据
        self.rankings: Dict[str, List[StockRanking]] = {
            'pre_market': [],
            'regular': [],
            'after_hours': []
        }

        # 当前最新数据
        self.current_data: Dict[str, Dict] = {}

    def update_data(self, symbol: str, data: Dict):
        """更新股票数据"""
        self.current_data[symbol] = data

    def get_rankings(self, phase: Optional[str] = None) -> List[StockRanking]:
        """获取涨幅排行榜"""
        if phase is None:
            phase = self.phase_detector.get_current_phase()

        if phase == 'closed':
            # 休市时返回最近的阶段数据
            if self.rankings['after_hours']:
                return self.rankings['after_hours']
            elif self.rankings['regular']:
                return self.rankings['regular']
            else:
                return self.rankings['pre_market']

        # 计算当前阶段的排名
        rankings = self._calculate_rankings(phase)

        # 更新存储
        self.rankings[phase] = rankings

        return rankings

    def _calculate_rankings(self, phase: str) -> List[StockRanking]:
        """计算涨幅排名"""
        rankings = []

        for symbol, data in self.current_data.items():
            change_percent = data.get('change_percent', 0)
            current_price = data.get('current_price', 0)
            volume_usd = data.get('volume_usd', 0)

            ranking = StockRanking(
                rank=0,  # 稍后设置
                symbol=symbol,
                current_price=current_price,
                change_percent=change_percent,
                volume_usd=volume_usd,
                market_phase=phase,
                timestamp=datetime.now()
            )
            rankings.append(ranking)

        # 按涨幅降序排序
        rankings.sort(key=lambda x: x.change_percent, reverse=True)

        # 设置排名
        for i, ranking in enumerate(rankings):
            ranking.rank = i + 1

        # 返回前N名
        return rankings[:self.top_n]

    def get_all_phase_rankings(self) -> Dict[str, List[StockRanking]]:
        """获取所有阶段的排名"""
        result = {}
        for phase in ['pre_market', 'regular', 'after_hours']:
            result[phase] = self.get_rankings(phase)
        return result

    def get_stock_rank(self, symbol: str, phase: Optional[str] = None) -> Optional[int]:
        """获取单个股票的排名"""
        rankings = self.get_rankings(phase)
        for ranking in rankings:
            if ranking.symbol == symbol:
                return ranking.rank
        return None

    def get_top_gainers(self, phase: Optional[str] = None, count: int = 10) -> List[StockRanking]:
        """获取涨幅最大的股票"""
        rankings = self.get_rankings(phase)
        return rankings[:count]

    def get_top_losers(self, phase: Optional[str] = None, count: int = 10) -> List[StockRanking]:
        """获取跌幅最大的股票"""
        rankings = self.get_rankings(phase)
        return rankings[-count:] if len(rankings) >= count else rankings

    def clear_phase_data(self, phase: str):
        """清除指定阶段的数据"""
        if phase in self.rankings:
            self.rankings[phase] = []

    def clear_all_data(self):
        """清除所有数据"""
        self.rankings = {
            'pre_market': [],
            'regular': [],
            'after_hours': []
        }
        self.current_data.clear()
