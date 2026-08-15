"""Test para obtener noticias por sector usando yahooquery."""
from yahooquery import Screener
import requests

# Primero, obtener sectores de yahooquery
screener = Screener()
print("Screeners disponibles en yahooquery:")
if hasattr(screener, 'available_screeners'):
    for s in sorted(screener.available_screeners)[:20]:
        print(f"  - {s}")
else:
    print("  No se puede obtener lista de screeners")

# Probar obtener noticias generales del mercado
print("\n\nProbando obtener noticias generales del mercado...\n")
try:
    # Usar una fuente de noticias financieras generales
    url = "https://news.google.com/rss/search?q=mining+stocks&hl=en-US&gl=US&ceid=US:en"
    response = requests.get(url, timeout=10)
    if response.status_code == 200:
        print("[OK] Se pueden obtener noticias de Google News por keywords")
        print("   Estrategia: Usar keywords de sector (ej. 'gold mining', 'technology stocks')")
    else:
        print(f"[ERROR] Status {response.status_code}")
except Exception as e:
    print(f"[ERROR] {e}")

# Probar obtener sector de un ticker específico
print("\n\nProbando obtener sector de KGC usando yfinance...\n")
try:
    import yfinance as yf
    ticker = yf.Ticker("KGC")
    info = ticker.info
    sector = info.get("sector", "N/A")
    industry = info.get("industry", "N/A")
    print(f"Sector: {sector}")
    print(f"Industry: {industry}")
    
    # Intentar obtener noticias
    news = ticker.news
    if news:
        print(f"\nNoticias de KGC ({len(news)} total):")
        for n in news[:3]:
            print(f"  - {n.get('title', 'N/A')[:80]}")
            print(f"    Publisher: {n.get('publisher', 'N/A')}")
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()