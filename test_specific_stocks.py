"""Test specific stocks data"""
from src.utils.config import load_config
from src.data.alpaca_collector import AlpacaCollector
from alpaca.data.requests import StockSnapshotRequest, StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from datetime import datetime, timedelta

config = load_config()

print('Testing specific stocks...')
alpaca = AlpacaCollector(config)

if not alpaca.data_client:
    print('Alpaca API not configured')
    exit(1)

# 测试股票列表
test_symbols = ['DEVS', 'HUBC', 'PCTTU', 'AAPL', 'NVDA']

print('\nGetting snapshot data...')
request = StockSnapshotRequest(symbol_or_symbols=test_symbols)
snapshots = alpaca.data_client.get_stock_snapshot(request)

for symbol, snapshot in snapshots.items():
    print(f'\n{"="*50}')
    print(f'Stock: {symbol}')
    print(f'{"="*50}')

    # 当前价格
    if snapshot.latest_trade:
        current_price = float(snapshot.latest_trade.price)
        print(f'Latest Trade Price: ${current_price:.2f}')
    elif snapshot.latest_quote:
        bid = float(snapshot.latest_quote.bid_price)
        ask = float(snapshot.latest_quote.ask_price)
        current_price = (bid + ask) / 2
        print(f'Latest Quote: bid=${bid:.2f}, ask=${ask:.2f}, mid=${current_price:.2f}')

    # 日线数据
    if snapshot.daily_bar:
        daily = snapshot.daily_bar
        print(f'Daily Bar:')
        print(f'  Open: ${float(daily.open):.2f}')
        print(f'  High: ${float(daily.high):.2f}')
        print(f'  Low: ${float(daily.low):.2f}')
        print(f'  Close: ${float(daily.close):.2f}')
        print(f'  Volume: {int(daily.volume):,}')

        # 计算各种涨幅
        open_price = float(daily.open)
        close_price = float(daily.close)
        high_price = float(daily.high)

        # 按开盘价计算的涨幅
        if open_price > 0:
            change_from_open = ((close_price - open_price) / open_price) * 100
            print(f'  Change from Open: {change_from_open:+.2f}%')

        # 按最高价计算的涨幅
        if open_price > 0:
            change_from_high = ((high_price - open_price) / open_price) * 100
            print(f'  Max Intraday Gain: {change_from_high:+.2f}%')

    # 分钟线数据
    if snapshot.minute_bar:
        minute = snapshot.minute_bar
        print(f'Minute Bar:')
        print(f'  Open: ${float(minute.open):.2f}')
        print(f'  Close: ${float(minute.close):.2f}')
        print(f'  Volume: {int(minute.volume):,}')

print('\n' + '='*50)
print('Now getting historical bars for DEVS...')
print('='*50)

# 获取历史数据
try:
    request = StockBarsRequest(
        symbol_or_symbols=['DEVS'],
        timeframe=TimeFrame.Day,
        start=datetime.now() - timedelta(days=5)
    )
    bars = alpaca.data_client.get_stock_bars(request)

    if 'DEVS' in bars:
        df = bars['DEVS']
        print(f'\nDEVS Historical Data:')
        for idx, row in df.iterrows():
            print(f'  {idx}: Open=${row["open"]:.2f}, Close=${row["close"]:.2f}, High=${row["high"]:.2f}, Volume={row["volume"]:,}')
except Exception as e:
    print(f'Error getting historical data: {e}')

print('\nDone!')
