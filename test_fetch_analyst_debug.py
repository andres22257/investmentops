"""Test para depurar _fetch_analyst_ratings."""
import os
from investmentops.data_providers.alpha_vantage import AlphaVantageEarningsProvider

os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test directo: AlphaVantageEarningsProvider.fetch_analyst_ratings\n")
print("=" * 60)

try:
    provider = AlphaVantageEarningsProvider()
    result = provider.fetch_analyst_ratings("AAPL")
    print(f"Ticker: {result.ticker}")
    print(f"Source: {result.metadata.source}")
    print(f"Payload keys: {list(result.payload.keys())}")
    
    # Verificar analyst ratings específicos
    if 'AnalystTargetPrice' in result.payload:
        print(f"AnalystTargetPrice: {result.payload['AnalystTargetPrice']}")
    if 'AnalystRatingStrongBuy' in result.payload:
        print(f"AnalystRatingStrongBuy: {result.payload['AnalystRatingStrongBuy']}")
    if 'AnalystRatingBuy' in result.payload:
        print(f"AnalystRatingBuy: {result.payload['AnalystRatingBuy']}")
    
    print("OK: Alpha Vantage provider funciona")
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()