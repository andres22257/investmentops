"""Test para probar la implementacion de noticias por sector."""
from investmentops.core.orchestrator import _fetch_sector_news

print("Probando noticias de sector para KGC...\n")
sector_news = _fetch_sector_news("KGC", max_news=5)

print(f"Se encontraron {len(sector_news)} noticias del sector\n")

for i, news in enumerate(sector_news, 1):
    print(f"Noticia {i}:")
    print(f"  Titulo: {news.get('title', 'N/A')[:80]}")
    print(f"  Fuente: {news.get('source', 'N/A')}")
    print(f"  Fecha: {news.get('published_date', 'N/A')}")
    print(f"  Link: {news.get('link', 'N/A')[:80]}")
    print()