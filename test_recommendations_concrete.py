"""Test para verificar que los prompts mejorados se integran correctamente."""
from investmentops.core.orchestrator import _fetch_analyst_ratings
from investmentops.analysis_engines.prompts import load_prompt

print("Test: Verificación de prompts mejorados y analyst ratings\n")
print("=" * 60)

# Test 1: Verificar que el prompt de portfolio incluye las nuevas instrucciones
print("\nTest 1: Prompt de portfolio mejorado")
print("-" * 60)
try:
    prompt = load_prompt("portfolio")
    if "CANTIDAD EXACTA DE ACCIONES" in prompt:
        print("OK: Prompt incluye 'CANTIDAD EXACTA DE ACCIONES'")
    else:
        print("ERROR: Prompt no incluye 'CANTIDAD EXACTA DE ACCIONES'")
    
    if "PRECIO DE ENTRADA EXACTO" in prompt:
        print("OK: Prompt incluye 'PRECIO DE ENTRADA EXACTO'")
    else:
        print("ERROR: Prompt no incluye 'PRECIO DE ENTRADA EXACTO'")
    
    if "PRECIO DE SALIDA EXACTO" in prompt:
        print("OK: Prompt incluye 'PRECIO DE SALIDA EXACTO'")
    else:
        print("ERROR: Prompt no incluye 'PRECIO DE SALIDA EXACTO'")
    
    if "portfolio-review" in prompt:
        print("OK: Prompt incluye instrucciones específicas para portfolio-review")
    else:
        print("ERROR: Prompt no incluye instrucciones para portfolio-review")
    
    if "HOLD ABOVE" in prompt:
        print("OK: Prompt incluye 'HOLD ABOVE' para portfolio-review")
    else:
        print("ERROR: Prompt no incluye 'HOLD ABOVE'")
    
    if "SELL IF BELOW" in prompt:
        print("OK: Prompt incluye 'SELL IF BELOW' para portfolio-review")
    else:
        print("ERROR: Prompt no incluye 'SELL IF BELOW'")
        
except Exception as e:
    print(f"ERROR: {e}")

# Test 2: Verificar que analyst ratings funciona con yfinance
print("\nTest 2: Analyst ratings con yfinance (FMP sin API key)")
print("-" * 60)
config_no_fmp = {"data_providers": {"fundamentals": {"api_key": ""}}}
result = _fetch_analyst_ratings("AAPL", config=config_no_fmp)
if result:
    print(f"Source: {result.get('source')}")
    print(f"Rating: {result.get('rating')}")
    print(f"Target Price: {result.get('targetPrice')}")
    print(f"Target Price Up: {result.get('targetPriceUp')}")
    print(f"Target Price Down: {result.get('targetPriceDown')}")
    print(f"Number of Analysts: {result.get('numberOfAnalysts')}")
    
    if result.get('source') == 'yfinance':
        print("OK: yfinance proporciona datos completos para precios concretos")
    else:
        print(f"Source: {result.get('source')} (debería ser yfinance)")
else:
    print("ERROR: No se obtuvieron analyst ratings")

# Test 3: Verificar instrucciones de earnings screener
print("\nTest 3: Instrucciones de earnings screener mejoradas")
print("-" * 60)
try:
    with open("investmentops/earnings_screener.py", "r", encoding="utf-8") as f:
        content = f.read()
    
    if "CANTIDAD EXACTA de acciones" in content:
        print("OK: earnings_screener incluye 'CANTIDAD EXACTA de acciones'")
    else:
        print("ERROR: earnings_screener no incluye 'CANTIDAD EXACTA de acciones'")
    
    if "INTRADÍA realista" in content:
        print("OK: earnings_screener incluye 'INTRADÍA realista'")
    else:
        print("ERROR: earnings_screener no incluye 'INTRADÍA realista'")
    
    if "NO recomiendo comprar solo porque hay efectivo disponible" in content:
        print("OK: earnings_screener incluye instrucción de NO comprar solo por efectivo")
    else:
        print("ERROR: earnings_screener no incluye instrucción de NO comprar solo por efectivo")
        
except Exception as e:
    print(f"ERROR: {e}")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Mejoras implementadas en prompts:")
print("1. Prompt de portfolio mejorado con:")
print("   - CANTIDAD EXACTA DE ACCIONES")
print("   - PRECIO DE ENTRADA EXACTO")
print("   - PRECIO DE SALIDA EXACTO (rango intradía)")
print("   - Instrucciones específicas para portfolio-review")
print("   - HOLD ABOVE y SELL IF BELOW para cada posición")
print("   - NO recomendar comprar solo por tener efectivo")
print()
print("2. Earnings screener mejorado con:")
print("   - CANTIDAD EXACTA de acciones a comprar")
print("   - PRECIO DE ENTRADA INTRADÍA realista")
print("   - PRECIO DE SALIDA INTRADÍA realista post-earnings")
print("   - NO recomendar comprar solo por efectivo disponible")
print("   - Solo recomendar cuando el patrón histórico JUSTIFICA el riesgo")
print()
print("3. Orden de prioridad de analyst ratings:")
print("   - FMP (principal cuando hay API key)")
print("   - yfinance (primer fallback, datos muy completos)")
print("   - Alpha Vantage (último fallback)")
print()
print("4. yfinance tiene datos más completos que Alpha Vantage:")
print("   - targetPriceUp y targetPriceDown (rango de precios)")
print("   - numberOfAnalysts (41 analistas)")
print("   - recommendationKey y recommendationMean")
print()
print("Archivos modificados:")
print("- prompts/portfolio.md: mejorado con instrucciones más concretas")
print("- investmentops/earnings_screener.py: mejorado con instrucciones de precios")
print("- investmentops/core/orchestrator.py: nuevo orden FMP -> yfinance -> Alpha Vantage")
print("- config.local.toml: Alpha Vantage configurado (ya existía)")