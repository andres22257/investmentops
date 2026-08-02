from investmentops.config import load_config
from investmentops.data_providers.yfinance import YahooFinanceFundamentalsProvider

cfg = load_config()
print('config providers', cfg.get('data_providers',{}).get('fundamentals',{}).get('provider'))
provider = YahooFinanceFundamentalsProvider(config=cfg)
raw = provider.fetch('EC')
print('raw metadata', raw.metadata)
print('raw keys', list(raw.payload.keys()))
print('income_statement head', raw.payload.get('income_statement',[])[:1])
print('balance_sheet head', raw.payload.get('balance_sheet_statement',[])[:1])
print('quote head', raw.payload.get('quote',[])[:1])
