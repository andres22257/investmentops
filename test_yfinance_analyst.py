"""Test para investigar qué datos de analyst ratings tiene yfinance."""
import yfinance as yf

print("Investigación: yfinance Analyst Ratings\n")
print("=" * 60)

ticker = "AAPL"

try:
    ticker_obj = yf.Ticker(ticker)
    info = ticker_obj.info
    
    print("Claves relacionadas con analyst ratings:")
    analyst_keys = [k for k in info.keys() if 'analyst' in k.lower() or 'target' in k.lower() or 'recommendation' in k.lower()]
    for key in analyst_keys:
        print(f"  {key}: {info[key]}")
    
    print("\nDatos específicos:")
    if 'targetPrice' in info:
        print(f"Target Price: {info['targetPrice']}")
    if 'currentPrice' in info:
        print(f"Current Price: {info['currentPrice']}")
    
    # Verificar si hay más datos de analysts
    print("\nTodas las claves del info:")
    all_keys = list(info.keys())
    print(f"Total claves: {len(all_keys)}")
    print("Claves principales (primeras 30):")
    for key in all_keys[:30]:
        print(f"  {key}")
        
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()