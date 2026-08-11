"""Test para verificar si price_statistics se calcula correctamente en portfolio."""

from investmentops.analysis_engines.price_statistics import calculate_price_statistics

print("=== Test de price_statistics para tickers del portafolio ===")

tickers = ["BZ", "FICO", "INCY", "ARGX", "KGC"]

for ticker in tickers:
    print(f"\n{ticker}:")
    try:
        price_stats = calculate_price_statistics(ticker, years=5)
        if price_stats:
            print(f"  buy_signal: {price_stats.buy_signal}")
            print(f"  sell_signal: {price_stats.sell_signal}")
            print(f"  recommended_buy_price: {price_stats.recommended_buy_price}")
            print(f"  recommended_sell_price: {price_stats.recommended_sell_price}")
            print(f"  current_percentile: {price_stats.current_percentile}")
            print(f"  position_classification: {price_stats.position_classification}")
            print(f"  volatility: {price_stats.volatility}")
            print(f"  drawdown: {price_stats.drawdown}")
        else:
            print(f"  price_stats es None")
    except Exception as e:
        print(f"  Error: {type(e).__name__}: {e}")
