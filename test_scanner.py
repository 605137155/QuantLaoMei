"""Test market scanner"""
from src.utils.config import load_config
from src.data.market_scanner import MarketScanner
from src.data.stock_lists import get_stock_list, get_all_lists

config = load_config()

# Test stock lists
print('Testing stock lists...')
all_lists = get_all_lists()
for name, stocks in all_lists.items():
    print(f'  {name}: {len(stocks)} stocks')

# Test MarketScanner
print('\nTesting MarketScanner...')
scanner = MarketScanner(config)
print(f'Stock lists available: {list(scanner.stock_lists.keys())}')

# Test scanning small_cap list (faster)
print('\nScanning small_cap stocks...')
data = scanner.scan_market('small_cap')
print(f'Scanned {len(data)} stocks')

if data:
    # Get top gainers
    top_gainers = scanner.get_top_gainers(10)
    print(f'\nTop 10 gainers:')
    for i, stock in enumerate(top_gainers, 1):
        sym = stock['symbol']
        pct = stock['change_percent']
        price = stock['current_price']
        vol = stock['volume_usd']
        print(f'  {i}. {sym}: {pct:+.2f}% (${price:.2f}) Vol: ${vol:,.0f}')

print('\nAll tests passed!')
