"""Test para verificar la diversidad del universo de empresas (small/mid/large cap)."""
from investmentops.data_providers.fmp_screener import FMPScreener

print("Test: Diversidad del Universo de Empresas\n")
print("=" * 60)

# Test con el FMP screener que implementé
screener = FMPScreener()

# 1. Small cap (1B-10B)
print("\n1. Small Cap (1B-10B market cap):")
print("-" * 60)
small_caps = screener.stock_screener(
    market_cap_more_than=1_000_000_000,
    market_cap_lower_than=10_000_000_000,
    is_actively_trading=True,
    limit=10
)
print(f"Empresas encontradas: {len(small_caps)}")
if small_caps:
    for company in small_caps[:5]:
        print(f"  - {company.get('symbol')}: ${company.get('marketCap', 0)/1e9:.2f}B ({company.get('sector')})")

# 2. Mid cap (10B-50B)
print("\n2. Mid Cap (10B-50B market cap):")
print("-" * 60)
mid_caps = screener.stock_screener(
    market_cap_more_than=10_000_000_000,
    market_cap_lower_than=50_000_000_000,
    is_actively_trading=True,
    limit=10
)
print(f"Empresas encontradas: {len(mid_caps)}")
if mid_caps:
    for company in mid_caps[:5]:
        print(f"  - {company.get('symbol')}: ${company.get('marketCap', 0)/1e9:.2f}B ({company.get('sector')})")

# 3. Large cap (50B+)
print("\n3. Large Cap (50B+ market cap):")
print("-" * 60)
large_caps = screener.stock_screener(
    market_cap_more_than=50_000_000_000,
    is_actively_trading=True,
    limit=10
)
print(f"Empresas encontradas: {len(large_caps)}")
if large_caps:
    for company in large_caps[:5]:
        print(f"  - {company.get('symbol')}: ${company.get('marketCap', 0)/1e9:.2f}B ({company.get('sector')})")

print("\n" + "=" * 60)
print("CONCLUSIÓN")
print("=" * 60)
print("El FMP screener puede encontrar empresas de diferentes tamaños.")
print("Se debe integrar este screener en el universo de portfolio")
print("para incluir empresas medianas y pequeñas buenas.")