"""
股票列表模块

提供常用美股股票列表
"""

# S&P 500 主要成分股（按市值排序）
SP500_MAJOR = [
    'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'NVDA', 'META', 'TSLA', 'BRK-B',
    'UNH', 'XOM', 'JNJ', 'JPM', 'V', 'PG', 'MA', 'HD', 'CVX', 'MRK',
    'ABBV', 'LLY', 'PEP', 'KO', 'COST', 'AVGO', 'WMT', 'MCD', 'CSCO',
    'ACN', 'TMO', 'ABT', 'DHR', 'VZ', 'NEE', 'PM', 'TXN', 'UPS', 'RTX',
    'LOW', 'ORCL', 'INTC', 'QCOM', 'HON', 'AMGN', 'SPGI', 'ELV', 'BA',
    'CAT', 'GS', 'BLK', 'ADI', 'MDLZ', 'GILD', 'SYK', 'CB', 'VRTX',
    'ADP', 'CI', 'REGN', 'SBUX', 'MMC', 'PLD', 'ZTS', 'FISV', 'KLAC',
    'SLB', 'EQIX', 'CME', 'APD', 'ITW', 'SHW', 'HUM', 'MCK', 'CL',
    'FDX', 'GD', 'NSC', 'PNC', 'TGT', 'DUK', 'SO', 'ICE', 'EMR',
    'AON', 'COF', 'F', 'GM', 'WBA', 'USB', 'CMG', 'LULU', 'MRNA',
    'ABNB', 'SNPS', 'CDNS', 'MCHP', 'NXPI', 'FTNT', 'PANW', 'CRWD',
    'ZS', 'DDOG', 'NET', 'SNOW', 'PLTR', 'U', 'RBLX', 'HOOD', 'COIN',
    'SQ', 'PYPL', 'SHOP', 'SE', 'MELI', 'MercadoLibre'
]

# 科技股
TECH_STOCKS = [
    'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'NVDA', 'META', 'TSLA', 'AMD',
    'INTC', 'QCOM', 'AVGO', 'TXN', 'MRVL', 'AMAT', 'LRCX', 'KLAC',
    'SNPS', 'CDNS', 'MCHP', 'NXPI', 'ADI', 'ON', 'STM', 'TSM',
    'ASML', 'MU', 'WDC', 'STX', 'HPQ', 'DELL', 'IBM', 'CSCO',
    'ORCL', 'CRM', 'ADBE', 'INTU', 'NOW', 'WDAY', 'VEEV', 'ZS',
    'CRWD', 'PANW', 'FTNT', 'NET', 'DDOG', 'SNOW', 'PLTR', 'U',
    'RBLX', 'HOOD', 'COIN', 'SQ', 'PYPL', 'SHOP', 'SE', 'MELI'
]

# 中概股
CHINESE_STOCKS = [
    'BABA', 'JD', 'PDD', 'BIDU', 'NIO', 'XPEV', 'LI', 'BEKE',
    'TME', 'BILI', 'IQ', 'VNET', 'ZH', 'MNSO', 'YMM', 'TIGR',
    'FUTU', 'DADA', 'KC', 'QFIN', 'FINV', 'LX', 'EH', 'DOYU',
    'API', 'YALA', 'GDS', 'VNET', 'WIFI', 'OCFT', 'BEST',
    'ATHM', 'WB', 'SINA', 'SOHU', 'NTES', 'CYOU', 'TOUR'
]

# 热门小盘股（经常有大幅波动）
SMALL_CAP_ACTIVE = [
    'MARA', 'RIOT', 'CLSK', 'BITF', 'HUT', 'BTBT',
    'SOFI', 'AFRM', 'UPST', 'LMND', 'ROOT', 'OPEN',
    'PTON', 'BYND', 'CVNA', 'RIVN', 'LCID', 'NIO', 'XPEV',
    'LI', 'WKHS', 'HYLN',
    'BLNK', 'CHPT', 'EVGO', 'QS', 'SLDP', 'SES', 'MVST'
]

# 生物科技股
BIOTECH_STOCKS = [
    'MRNA', 'BNTX', 'NVAX', 'SGEN', 'ALNY', 'BGNE', 'VRTX',
    'REGN', 'AMGN', 'GILD', 'BIIB', 'INCY', 'EXEL', 'PCVX',
    'CRSP', 'EDIT', 'NTLA', 'BEAM', 'VERV', 'PRIME', 'RPTX',
    'MRTX', 'DKNG', 'PLTK', 'RBLX', 'U', 'RIVN', 'LCID'
]

# 所有股票列表（去重）
ALL_STOCKS = list(set(
    SP500_MAJOR +
    TECH_STOCKS +
    CHINESE_STOCKS +
    SMALL_CAP_ACTIVE +
    BIOTECH_STOCKS
))


def get_stock_list(list_name: str = 'all') -> list:
    """获取股票列表"""
    lists = {
        'sp500': SP500_MAJOR,
        'tech': TECH_STOCKS,
        'chinese': CHINESE_STOCKS,
        'small_cap': SMALL_CAP_ACTIVE,
        'biotech': BIOTECH_STOCKS,
        'all': ALL_STOCKS
    }
    return lists.get(list_name, ALL_STOCKS)


def get_all_lists() -> dict:
    """获取所有股票列表"""
    return {
        'sp500': SP500_MAJOR,
        'tech': TECH_STOCKS,
        'chinese': CHINESE_STOCKS,
        'small_cap': SMALL_CAP_ACTIVE,
        'biotech': BIOTECH_STOCKS,
        'all': ALL_STOCKS
    }
