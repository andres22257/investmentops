"""Test para encontrar las mejores oportunidades usando los 6 screeners de FMP.

Este test demuestra cómo usar los screeners para encontrar empresas con potencial
que no son solo las grandes famosas (NVIDIA, Apple, etc.) sino empresas reales
con fundamentales sólidos y crecimiento.
"""
import os
from investmentops.data_providers.fmp_screener import FMPScreener, comprehensive_screener

os.environ["ALPHA_VANTAGE_API_KEY"] = "A8Z0UXO0NEOK5XYF"

print("Test: Encontrar las Mejores Oportunidades con 6 Screeners\n")
print("=" * 60)

# Paso 1: Filtrar empresas con potencial (1B-50B market cap)
print("\nPaso 1: Filtrar empresas con potencial (Small-Mid Cap)")
print("-" * 60)
screener = FMPScreener()
potential_companies = screener.stock_screener(
    market_cap_more_than=1_000_000_000,
    market_cap_lower_than=50_000_000_000,
    is_actively_trading=True,
    limit=15
)

print(f"Empresas con potencial encontradas: {len(potential_companies)}")
for company in potential_companies[:10]:
    print(f"  - {company.get('symbol')}: ${company.get('marketCap', 0)/1e9:.2f}B ({company.get('sector')})")

# Paso 2: Analizar fundamentales de las mejores empresas
print("\nPaso 2: Analizar fundamentales de las mejores empresas")
print("-" * 60)

top_tickers = [c.get('symbol') for c in potential_companies[:5]]
print(f"Analizando: {', '.join(top_tickers)}")

opportunities = []
for ticker in top_tickers:
    print(f"\nAnalizando {ticker}:")
    
    # Obtener datos comprehensivos
    data = comprehensive_screener(ticker)
    
    # Extraer métricas clave
    analyst_data = data.get("analyst_estimates", {})
    ratios_data = data.get("financial_ratios", {})
    growth_data = data.get("financial_growth", {})
    
    # Calcular score de oportunidad
    score = 0
    reasons = []
    
    # Growth score
    revenue_growth = growth_data.get("growthRevenue", 0)
    eps_growth = growth_data.get("growthEPS", 0)
    if revenue_growth > 0.10:  # >10% revenue growth
        score += 2
        reasons.append(f"Strong revenue growth: {revenue_growth*100:.1f}%")
    if eps_growth > 0.15:  # >15% EPS growth
        score += 2
        reasons.append(f"Strong EPS growth: {eps_growth*100:.1f}%")
    
    # Valuation score
    pe_ratio = ratios_data.get("priceToEarningsRatio", 0)
    if 10 < pe_ratio < 30:  # Reasonable valuation
        score += 1
        reasons.append(f"Reasonable PE: {pe_ratio:.1f}")
    
    # Profitability score
    net_margin = ratios_data.get("netProfitMargin", 0)
    if net_margin > 0.10:  # >10% net margin
        score += 1
        reasons.append(f"Healthy margin: {net_margin*100:.1f}%")
    
    # ROE score
    roe = ratios_data.get("returnOnEquity", 0)
    if roe > 0.15:  # >15% ROE
        score += 1
        reasons.append(f"Strong ROE: {roe*100:.1f}%")
    
    # Analyst expectations
    if analyst_data:
        num_analysts = analyst_data.get("numAnalystsEps", 0)
        if num_analysts > 5:
            score += 1
            reasons.append(f"Analyst coverage: {num_analysts} analysts")
    
    opportunities.append({
        "ticker": ticker,
        "score": score,
        "reasons": reasons,
        "revenue_growth": revenue_growth,
        "eps_growth": eps_growth,
        "pe_ratio": pe_ratio,
        "net_margin": net_margin,
        "roe": roe,
    })
    
    print(f"  Score: {score}/7")
    for reason in reasons:
        print(f"    - {reason}")

# Paso 3: Ranking de oportunidades
print("\nPaso 3: Ranking de mejores oportunidades")
print("-" * 60)
opportunities.sort(key=lambda x: x["score"], reverse=True)

print("Top 3 mejores oportunidades:")
for i, opp in enumerate(opportunities[:3], 1):
    print(f"\n{i}. {opp['ticker']} (Score: {opp['score']}/7)")
    print(f"   Revenue Growth: {opp['revenue_growth']*100:.1f}%")
    print(f"   EPS Growth: {opp['eps_growth']*100:.1f}%")
    print(f"   PE Ratio: {opp['pe_ratio']:.1f}")
    print(f"   Net Margin: {opp['net_margin']*100:.1f}%")
    print(f"   ROE: {opp['roe']*100:.1f}%")
    print(f"   Razones:")
    for reason in opp['reasons']:
        print(f"     - {reason}")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Sistema de 6 Screeners FMP funcionando:")
print("1. Stock Screener - Encuentra empresas con potencial (no solo grandes)")
print("2. Analyst Estimates - Expectativas futuras vs histórico")
print("3. Earnings Surprises - Consistencia en superar expectativas")
print("4. Earnings Calendar - Próximos catalysts")
print("5. Financial Ratios - Valuación y calidad de fundamentales")
print("6. Financial Growth - Tendencias de crecimiento")
print()
print("Resultado: Las mejores oportunidades se identifican combinando:")
print("- Potencial de crecimiento (no empresas estancadas)")
print("- Valuación razonable (no pagar de más)")
print("- Fundamentales sólidos (márgenes, ROE)")
print("- Cobertura de analistas (interés institucional)")
print()
print("FMP se usa como principal, yfinance como fallback, Alpha Vantage como último.")