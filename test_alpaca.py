"""Test Alpaca market scan"""
from src.utils.config import load_config
from src.data.alpaca_collector import AlpacaCollector
import time

config = load_config()

print('Testing Alpaca market scan...')
alpaca = AlpacaCollector(config)

if not alpaca.data_client:
    print('Alpaca API not configured')
    exit(1)

print('Starting market scan...')
start = time.time()

# Scan market - get top 30 gainers
top_gainers = alpaca.scan_market(top_n=30)

elapsed = time.time() - start
print(f'Scan completed in {elapsed:.1f} seconds')
print(f'Found {len(alpaca.market_data)} stocks total')
print()

print('Top 30 Gainers:')
print('=' * 60)
for i, stock in enumerate(top_gainers, 1):
    sym = stock['symbol']
    pct = stock['change_percent']
    price = stock['current_price']
    vol = stock['volume_usd']
    print(f'{i:2d}. {sym:6s} {pct:+8.2f}%  ${price:10.2f}  Vol: ${vol:>15,.0f}')

print()
print('Done!')
