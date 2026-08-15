"""Test para verificar que las noticias se obtienen correctamente para KGC."""
from investmentops.core.orchestrator import fetch_and_normalize_news
from investmentops.config import load_config

try:
    config = load_config()
    news_list = fetch_and_normalize_news("KGC", config=config)
    
    print(f"Se encontraron {len(news_list)} noticias para KGC")
    
    for i, news in enumerate(news_list[:5]):
        print(f"\nNoticia {i+1}:")
        print(f"  Headline: {news.headline}")
        print(f"  Fecha: {news.published_date}")
        print(f"  Fuente: {news.source}")
        
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()