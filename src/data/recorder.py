"""
数据记录模块

负责记录和回放历史数据，支持盘后复盘
"""

import json
import os
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from loguru import logger


@dataclass
class StockSnapshot:
    """股票快照"""
    symbol: str
    current_price: float
    open_price: float
    high_price: float
    low_price: float
    change_percent: float
    volume_usd: float
    timestamp: str
    market_phase: str


@dataclass
class RankingSnapshot:
    """排名快照"""
    rank: int
    symbol: str
    change_percent: float
    volume_usd: float
    current_price: float


@dataclass
class DailyRecord:
    """每日记录"""
    date: str
    pre_market_rankings: List[Dict]
    regular_rankings: List[Dict]
    after_hours_rankings: List[Dict]
    triggered_stocks: List[Dict]
    snapshots: Dict[str, List[Dict]]


class DataRecorder:
    """数据记录器"""

    def __init__(self, config: Dict):
        self.config = config
        self.data_dir = Path('data')
        self.data_dir.mkdir(exist_ok=True)

        # 当前日期
        self.current_date = date.today().isoformat()

        # 当前记录
        self.current_record = DailyRecord(
            date=self.current_date,
            pre_market_rankings=[],
            regular_rankings=[],
            after_hours_rankings=[],
            triggered_stocks=[],
            snapshots={}
        )

        # 加载今日记录（如果存在）
        self._load_today_record()

    def _load_today_record(self):
        """加载今日记录"""
        record_file = self.data_dir / f'{self.current_date}.json'
        if record_file.exists():
            try:
                with open(record_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.current_record = DailyRecord(**data)
                logger.info(f'Loaded today record: {record_file}')
            except Exception as e:
                logger.error(f'Failed to load today record: {e}')

    def _save_record(self):
        """保存记录"""
        record_file = self.data_dir / f'{self.current_date}.json'
        try:
            with open(record_file, 'w', encoding='utf-8') as f:
                json.dump(asdict(self.current_record), f, indent=2, ensure_ascii=False)
            logger.debug(f'Saved record to {record_file}')
        except Exception as e:
            logger.error(f'Failed to save record: {e}')

    def record_snapshot(self, symbol: str, data: Dict, market_phase: str):
        """记录股票快照"""
        snapshot = StockSnapshot(
            symbol=symbol,
            current_price=data.get('current_price', 0),
            open_price=data.get('open_price', 0),
            high_price=data.get('high_price', 0),
            low_price=data.get('low_price', 0),
            change_percent=data.get('change_percent', 0),
            volume_usd=data.get('volume_usd', 0),
            timestamp=datetime.now().isoformat(),
            market_phase=market_phase
        )

        if symbol not in self.current_record.snapshots:
            self.current_record.snapshots[symbol] = []

        self.current_record.snapshots[symbol].append(asdict(snapshot))

        # 限制每个股票的快照数量（最多1000个）
        if len(self.current_record.snapshots[symbol]) > 1000:
            self.current_record.snapshots[symbol] = self.current_record.snapshots[symbol][-1000:]

    def record_rankings(self, rankings: List[Dict], market_phase: str):
        """记录排名数据"""
        if market_phase == 'pre_market':
            self.current_record.pre_market_rankings = rankings
        elif market_phase == 'regular':
            self.current_record.regular_rankings = rankings
        elif market_phase == 'after_hours':
            self.current_record.after_hours_rankings = rankings

        self._save_record()

    def record_triggered_stock(self, symbol: str, data: Dict, strategy_name: str):
        """记录触发策略的股票"""
        triggered = {
            'symbol': symbol,
            'strategy': strategy_name,
            'price': data.get('current_price', 0),
            'change_percent': data.get('change_percent', 0),
            'volume_usd': data.get('volume_usd', 0),
            'timestamp': datetime.now().isoformat()
        }
        self.current_record.triggered_stocks.append(triggered)
        self._save_record()

    def get_today_record(self) -> DailyRecord:
        """获取今日记录"""
        return self.current_record

    def get_historical_dates(self) -> List[str]:
        """获取历史记录日期列表"""
        dates = []
        for file in self.data_dir.glob('*.json'):
            date_str = file.stem
            try:
                # 验证日期格式
                datetime.fromisoformat(date_str)
                dates.append(date_str)
            except ValueError:
                continue
        return sorted(dates, reverse=True)

    def get_record_by_date(self, date_str: str) -> Optional[DailyRecord]:
        """获取指定日期的记录"""
        record_file = self.data_dir / f'{date_str}.json'
        if record_file.exists():
            try:
                with open(record_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return DailyRecord(**data)
            except Exception as e:
                logger.error(f'Failed to load record for {date_str}: {e}')
        return None

    def get_stock_history(self, symbol: str, date_str: Optional[str] = None) -> List[Dict]:
        """获取股票历史数据"""
        if date_str is None:
            date_str = self.current_date

        record = self.get_record_by_date(date_str)
        if record and symbol in record.snapshots:
            return record.snapshots[symbol]
        return []

    def get_triggered_stocks(self, date_str: Optional[str] = None) -> List[Dict]:
        """获取触发策略的股票"""
        if date_str is None:
            date_str = self.current_date

        record = self.get_record_by_date(date_str)
        if record:
            return record.triggered_stocks
        return []

    def cleanup_old_records(self, days_to_keep: int = 30):
        """清理旧记录"""
        dates = self.get_historical_dates()
        if len(dates) > days_to_keep:
            dates_to_delete = dates[days_to_keep:]
            for date_str in dates_to_delete:
                record_file = self.data_dir / f'{date_str}.json'
                if record_file.exists():
                    record_file.unlink()
                    logger.info(f'Deleted old record: {record_file}')


class ReplayManager:
    """回放管理器"""

    def __init__(self, recorder: DataRecorder):
        self.recorder = recorder
        self.current_date: Optional[str] = None
        self.current_record: Optional[DailyRecord] = None

    def load_date(self, date_str: str) -> bool:
        """加载指定日期的数据"""
        self.current_record = self.recorder.get_record_by_date(date_str)
        if self.current_record:
            self.current_date = date_str
            logger.info(f'Loaded replay data for {date_str}')
            return True
        return False

    def get_rankings(self, phase: str) -> List[Dict]:
        """获取指定阶段的排名"""
        if not self.current_record:
            return []

        if phase == 'pre_market':
            return self.current_record.pre_market_rankings
        elif phase == 'regular':
            return self.current_record.regular_rankings
        elif phase == 'after_hours':
            return self.current_record.after_hours_rankings
        return []

    def get_stock_snapshots(self, symbol: str) -> List[Dict]:
        """获取股票快照数据"""
        if not self.current_record:
            return []

        return self.current_record.snapshots.get(symbol, [])

    def get_triggered_stocks(self) -> List[Dict]:
        """获取触发策略的股票"""
        if not self.current_record:
            return []

        return self.current_record.triggered_stocks

    def get_available_dates(self) -> List[str]:
        """获取可用的回放日期"""
        return self.recorder.get_historical_dates()
