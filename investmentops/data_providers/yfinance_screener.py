"""YFinance Screener - Screeners adicionales usando yfinance como fallback.

Este módulo proporciona screeners usando yfinance cuando FMP no está disponible
o tiene rate limits. Incluye screeners por market cap, sector, y métricas técnicas.
"""

from __future__ import annotations

from typing import Any, Optional, List
import yfinance as yf
from investmentops.config import load_config
from investmentops.data_providers.universe_profiles import (
    INVESTMENT_QUERIES,
    INVESTMENT_SCREENERS,
    OPPORTUNITY_QUERIES,
    OPPORTUNITY_SCREENERS,
    SECTOR_SCAN_QUERIES,
    SECTOR_SCAN_SCREENERS,
    TRADING_QUERIES,
    TRADING_SCREENERS,
)


def get_yahooquery_universe(profile: str = "portfolio", limit_per_screener: int = 50) -> List[str]:
    """Obtiene candidatos de YahooQuery usando exclusivamente un perfil."""
    from yahooquery import Screener

    screeners = {
        "portfolio": INVESTMENT_SCREENERS,
        "opportunity": OPPORTUNITY_SCREENERS,
        "sector_scan": SECTOR_SCAN_SCREENERS,
    }.get(profile, TRADING_SCREENERS)
    screener = Screener()
    available = getattr(screener, "available_screeners", None)
    names = [name for name in screeners if not available or name in available]
    collected: List[str] = []
    seen: set[str] = set()
    for name in names:
        try:
            payload = screener.get_screeners([name], count=limit_per_screener)
            quotes = payload.get(name, {}).get("quotes", []) if isinstance(payload, dict) else []
            for item in quotes:
                symbol = str(item.get("symbol") or item.get("ticker") or "").strip().upper()
                if symbol and symbol not in seen:
                    seen.add(symbol)
                    collected.append(symbol)
        except Exception:
            continue
    return collected


def get_yfinance_universe(limit_per_screener: int = 50, profile: str = "portfolio") -> List[str]:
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
    queries = {
        "portfolio": INVESTMENT_QUERIES,
        "opportunity": OPPORTUNITY_QUERIES,
        "sector_scan": SECTOR_SCAN_QUERIES,
    }.get(profile, TRADING_QUERIES)
    for query in queries:
        try:
            result = yf.screen(query, count=limit_per_screener)
            quotes = result.get("quotes", []) if isinstance(result, dict) else []
            for item in quotes:
                symbol = item.get("symbol") if isinstance(item, dict) else None
                if symbol:
                    all_tickers.add(str(symbol).upper())
        except Exception:
            continue
    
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
    
    return sorted(all_tickers)


def get_combined_universe(
    config: dict[str, Any] | None = None,
    limit_per_screener: int = 50,
    profile: str = "portfolio",
    screener_context: dict[str, dict[str, Any]] | None = None,
) -> List[str]:
    """Obtiene un universo aditivo de FMP, yfinance y YahooQuery.

    Cada proveedor aporta candidatos; los duplicados se eliminan al final.
    Alpha Vantage no tiene aquí un screener amplio y se usa después para
    enriquecer candidatos concretos.
    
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

    if profile == "opportunity":
        # Avoid an accidental unbounded request while allowing this profile
        # to be materially broader than portfolio and trading.
        limit_per_screener = max(50, min(int(limit_per_screener), 250))
    elif profile == "sector_scan":
        limit_per_screener = max(0, min(int(limit_per_screener), 20))
    
    sources: list[tuple[str, List[str]]] = []
    try:
        sources.append(("fmp", get_comprehensive_universe(
            config=config, limit_per_screener=limit_per_screener, profile=profile
        )))
    except Exception:
        pass
    try:
        sources.append(("yfinance", get_yfinance_universe(
            limit_per_screener=limit_per_screener, profile=profile
        )))
    except Exception:
        pass
    try:
        sources.append(("yahooquery", get_yahooquery_universe(
            profile=profile, limit_per_screener=limit_per_screener
        )))
    except Exception:
        pass

    combined: list[str] = []
    seen: set[str] = set()
    for source_name, source in sources:
        for ticker in source:
            symbol = str(ticker).strip().upper()
            if symbol and symbol not in seen:
                seen.add(symbol)
                combined.append(symbol)
            if symbol and screener_context is not None:
                context = screener_context.setdefault(
                    symbol, {"screeners": [], "screener_score": 0.0}
                )
                context["screeners"] = list(
                    dict.fromkeys([*context["screeners"], source_name])
                )
                context["screener_score"] = float(context["screener_score"]) + 1.0
    return combined
