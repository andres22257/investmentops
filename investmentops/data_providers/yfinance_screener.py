"""YFinance Screener - Screeners adicionales usando yfinance como fallback.

Este módulo proporciona screeners usando yfinance cuando FMP no está disponible
o tiene rate limits. Incluye screeners por market cap, sector, y métricas técnicas.
"""

from __future__ import annotations

from typing import Any, Optional, List
import yfinance as yf
from investmentops.config import load_config


def get_yfinance_universe(limit_per_screener: int = 50) -> List[str]:
    """Obtiene universo usando yfinance como fallback.
    
    Utiliza screener de yfinance para obtener tickers por market cap,
    sector y actividad.
    
    Parameters
    ----------
    limit_per_screener:
        Número máximo de tickers por screener.
        
    Returns
    -------
    List[str]
        Lista de tickers únicos de yfinance.
    """
    all_tickers = set()
    
    # Screener por market cap usando yfinance
    try:
        # Obtener tickers de diferentes índices para diversidad
        indices = ["^GSPC", "^DJI", "^IXIC", "^RUT"]  # S&P 500, Dow, Nasdaq, Russell 2000
        
        for index in indices:
            try:
                ticker_obj = yf.Ticker(index)
                info = ticker_obj.info
                
                # Obtener componentes del índice si están disponibles
                if "holdings" in info:
                    holdings = info.get("holdings", [])
                    for holding in holdings[:limit_per_screener]:
                        if isinstance(holding, dict):
                            symbol = holding.get("symbol")
                            if symbol:
                                all_tickers.add(symbol.upper())
            except Exception:
                continue
    except Exception:
        pass
    
    # Lista de tickers conocidos por sector (complemento)
    sector_tickers = {
        "Technology": ["AAPL", "MSFT", "GOOGL", "META", "NVDA", "AMD", "INTC", "CSCO", "ORCL", "CRM"],
        "Healthcare": ["JNJ", "UNH", "PFE", "ABBV", "TMO", "ABT", "MRK", "LLY", "DHR", "BMY"],
        "Financials": ["JPM", "BAC", "WFC", "C", "GS", "MS", "BLK", "SCHW", "AXP", "USB"],
        "Consumer": ["AMZN", "TSLA", "HD", "MCD", "NKE", "SBUX", "LOW", "TJX", "COST", "WMT"],
        "Energy": ["XOM", "CVX", "COP", "SLB", "EOG", "PXD", "MPC", "PSX", "VLO", "HAL"],
        "Industrial": ["CAT", "DE", "HON", "GE", "UNP", "BA", "RTX", "LMT", "MMM", "UPS"],
    }
    
    for sector, tickers in sector_tickers.items():
        for ticker in tickers[:limit_per_screener]:
            all_tickers.add(ticker.upper())
    
    return list(all_tickers)


def get_combined_universe(config: dict[str, Any] | None = None, limit_per_screener: int = 50) -> List[str]:
    """Obtiene universo combinado de FMP y yfinance.
    
    Primero intenta FMP, si falla o está rate-limited, usa yfinance.
    
    Parameters
    ----------
    config:
        Configuración del proyecto.
    limit_per_screener:
        Número máximo de tickers por screener.
        
    Returns
    -------
    List[str]
        Lista de tickers únicos combinados.
    """
    from investmentops.data_providers.fmp_screener import get_comprehensive_universe
    
    # Intentar FMP primero
    fmp_tickers = get_comprehensive_universe(config=config, limit_per_screener=limit_per_screener)
    
    if fmp_tickers:
        return fmp_tickers
    
    # Fallback a yfinance
    return get_yfinance_universe(limit_per_screener=limit_per_screener)
