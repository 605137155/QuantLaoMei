"""Test with yesterday's close price"""
from src.utils.config import load_config
from src.data.alpaca_collector import AlpacaCollector
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from datetime import datetime, timedelta

config = load_config()

print('Testing with yesterday close...')
alpaca = AlpacaCollector(config)

if not alpaca.data_client:
    print('Alpaca API not configured')
    exit(1)

# 测试股票列表
test_symbols = ['DEVS', 'HUBC', 'PCTTU']

# 获取最近5天的日线数据
request = StockBarsRequest(
    symbol_or_symbols=test_symbols,
    timeframe=TimeFrame.Day,
    start=datetime.now() - timedelta(days=10)
)
bars = alpaca.data_client.get_stock_bars(request)

for symbol in test_symbols:
    if symbol in bars:
        df = bars[symbol]
        print(f'\n{"="*50}')
        print(f'Stock: {symbol}')
        print(f'{"="*50}')

        # 显示历史数据
        print(f'Historical Data:')
        for idx, row in df.iterrows():
            print(f'  {idx.date()}: Open=${row["open"]:.4f}, Close=${row["close"]:.4f}, High=${row["high"]:.4f}, Low=${row["low"]:.4f}, Volume={row["volume"]:,}')

        # 计算涨幅
        if len(df) >= 2:
            yesterday_close = float(df.iloc[-2]['close'])
            today_open = float(df.iloc[-1]['open'])
            today_close = float(df.iloc[-1]['close'])
            today_high = float(df.iloc[-1]['high'])

            print(f'\nCalculation:')
            print(f'  Yesterday Close: ${yesterday_close:.4f}')
            print(f'  Today Open: ${today_open:.4f}')
            print(f'  Today Close: ${today_close:.4f}')
            print(f'  Today High: ${today_high:.4f}')

            # 按昨日收盘价计算
            if yesterday_close > 0:
                change_from_yesterday = ((today_close - yesterday_close) / yesterday_close) * 100
                print(f'\n  Change from Yesterday Close: {change_from_yesterday:+.2f}%')

                # 按今日最高价计算
                max_gain = ((today_high - yesterday_close) / yesterday_close) * 100
                print(f'  Max Gain from Yesterday: {max_gain:+.2f}%')

                # 按今日开盘价计算
                change_from_open = ((today_close - today_open) / today_open) * 100
                print(f'  Change from Today Open: {change_from_open:+.2f}%')

print('\n' + '='*50)
print('Summary - Expected Results:')
print('='*50)
print('DEVS should show +140%')
print('HUBC should show +137.36%')
print('PCTTU should show +137.26%')
print('\nCheck which calculation method matches!')

print('\nDone!')
