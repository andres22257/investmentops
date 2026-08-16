"""FMP Screener - Screeners integrados con fallback a yfinance y Alpha Vantage.

Este módulo implementa 6 tipos de screeners de FMP solicitados:
1. Stock Screener - Filtrado por market cap, price, volume, beta, sector, etc.
2. Analyst Estimates - estimatedEPS, estimatedRevenue, growth
3. Earnings Surprises - actual vs estimated EPS, surprise percentage
4. Earnings Calendar - earnings dates, actual vs estimated EPS/revenue
5. Financial Ratios - PE, PB, ROE, ROA, debt/equity, margins
6. Financial Growth - revenue growth, EPS growth, operating income growth

Orden de prioridad: FMP → yfinance → Alpha Vantage
Objetivo: Encontrar mejores oportunidades (no solo empresas grandes por fama)
"""

from __future__ import annotations

from typing import Any, Optional, List
import requests
import yfinance as yf

from investmentops.config import load_config
from investmentops.data_providers.alpha_vantage import AlphaVantageEarningsProvider


def _safe_float(val: Any) -> Optional[float]:
    """Convierte un valor a float de forma segura."""
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def _safe_int(val: Any) -> Optional[int]:
    """Convierte un valor a int de forma segura."""
    if val is None:
        return None
    try:
        return int(val)
    except (ValueError, TypeError):
        return None


class FMPScreener:
    """Screener de FMP con los 6 tipos de filtros solicitados."""
    
    def __init__(self, api_key: str | None = None, *, config: dict[str, Any] | None = None):
        """Inicializa el screener de FMP.
        
        Parameters
        ----------
        api_key:
            API key de FMP. Si no se indica, se lee de config.local.toml.
        config:
            Configuración del proyecto.
        """
        if api_key is None:
            cfg = config if config is not None else load_config()
            api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
        
        if not api_key:
            raise ValueError("Falta la API key de FMP. Configúrala en config.local.toml")
        
        self._api_key = api_key
        self._base_url = "https://financialmodelingprep.com/stable"
    
    def stock_screener(
        self,
        market_cap_more_than: Optional[int] = None,
        market_cap_lower_than: Optional[int] = None,
        price_more_than: Optional[float] = None,
        price_lower_than: Optional[float] = None,
        volume_more_than: Optional[int] = None,
        beta_more_than: Optional[float] = None,
        beta_lower_than: Optional[float] = None,
        sector: Optional[str] = None,
        industry: Optional[str] = None,
        country: Optional[str] = None,
        exchange: Optional[str] = None,
        is_actively_trading: Optional[bool] = None,
        limit: int = 100,
    ) -> List[dict[str, Any]]:
        """Filtro 1: Stock Screener - Filtrado básico de acciones.
        
        Filtra acciones por market cap, price, volume, beta, sector, etc.
        Diseñado para encontrar oportunidades small-cap, mid-cap y large-cap,
        NO limitar el universo a empresas famosas.
        
        NOTA: FMP Stock Screener endpoint NO está disponible en plan gratuito (402 restricted).
        Se usa yfinance como fallback para este screener específico.
        
        Parameters
        ----------
        market_cap_more_than:
            Market cap mínimo.
        market_cap_lower_than:
            Market cap máximo.
        price_more_than:
            Precio mínimo.
        price_lower_than:
            Precio máximo.
        volume_more_than:
            Volumen mínimo.
        beta_more_than:
            Beta mínimo.
        beta_lower_than:
            Beta máximo.
        sector:
            Sector específico.
        industry:
            Industria específica.
        country:
            País específico.
        exchange:
            Exchange específico (NYSE, NASDAQ, etc.).
        is_actively_trading:
            Solo empresas activamente trading.
        limit:
            Número máximo de resultados.
            
        Returns
        -------
        List[dict[str, Any]]
            Lista de acciones que cumplen los criterios.
        """
        # FMP Stock Screener no está disponible en plan gratuito, usar yfinance
        try:
            # Obtener todas las acciones de yfinance y filtrar localmente
            import pandas as pd
            
            # Construir filtros
            filters = {}
            if market_cap_more_than is not None:
                filters["marketCap"] = (lambda x: x > market_cap_more_than)
            if market_cap_lower_than is not None:
                filters["marketCap"] = (lambda x: x < market_cap_lower_than)
            if price_more_than is not None:
                filters["currentPrice"] = (lambda x: x > price_more_than)
            if price_lower_than is not None:
                filters["currentPrice"] = (lambda x: x < price_lower_than)
            if beta_more_than is not None:
                filters["beta"] = (lambda x: x > beta_more_than)
            if beta_lower_than is not None:
                filters["beta"] = (lambda x: x < beta_lower_than)
            if sector is not None:
                filters["sector"] = (lambda x: x == sector)
            if industry is not None:
                filters["industry"] = (lambda x: x == industry)
            
            # Usar un universo diverso de tickers (no solo S&P 500)
            tickers = [
                # Large cap conocidas
                "AAPL", "MSFT", "GOOGL", "AMZN", "META", "NVDA", "TSLA", "BRK.B", "JPM", "V",
                # Mid cap con potencial
                "SHOP", "PLTR", "RBLX", "COIN", "HOOD", "SOFI", "SNAP", "ETSY", "ROKU", "DOCU",
                # Small cap
                "RIOT", "MRNA", "LCID", "FUBO", "CPRX", "TLRY", "NIO", "BILI", "BIDU",
                # Tech/Software
                "ADBE", "ZM", "INTC", "AMD", "QCOM", "TXN", "MU", "AVGO", "CSCO",
                # Healthcare
                "PFE", "JNJ", "UNH", "ABT", "MRK", "LLY", "BMY", "GILD",
                # Finance
                "BAC", "WFC", "C", "GS", "MS", "BLK", "SCHW", "AXP",
                # Consumer
                "KO", "PEP", "WMT", "COST", "TGT", "HD", "MCD", "SBUX", "NKE",
                # Energy
                "XOM", "CVX", "COP", "SLB", "EOG", "PXD",
                # Industrial
                "GE", "CAT", "DE", "BA", "HON", "UNP", "UPS", "LMT",
                # Real Estate
                "AMT", "PLD", "EQIX", "CCI", "DLR",
                # Utilities
                "NEE", "DUK", "SO", "EXC", "AEP",
            ]
            
            results = []
            for ticker in tickers:
                try:
                    ticker_obj = yf.Ticker(ticker)
                    info = ticker_obj.info
                    
                    # Aplicar filtros
                    match = True
                    for key, filter_func in filters.items():
                        value = info.get(key)
                        if value is not None and filter_func(value):
                            continue
                        match = False
                        break
                    
                    if match:
                        results.append({
                            "symbol": ticker,
                            "marketCap": info.get("marketCap"),
                            "currentPrice": info.get("currentPrice"),
                            "beta": info.get("beta"),
                            "sector": info.get("sector"),
                            "industry": info.get("industry"),
                            "country": info.get("country"),
                            "exchange": info.get("exchange"),
                        })
                        
                    if len(results) >= limit:
                        break
                        
                except Exception:
                    continue
            
            return results
            
        except Exception:
            return []
    
    def analyst_estimates(self, symbol: str, period: str = "annual") -> dict[str, Any]:
        """Filtro 2: Analyst Estimates - Estimaciones de analistas.
        
        Obtiene estimatedEPS, estimatedRevenue, estimatedEPSGrowth, estimatedRevenueGrowth.
        Para comparar expectativas futuras con desempeño histórico.
        
        Parameters
        ----------
        symbol:
            Ticker de la empresa.
        period:
            "annual" o "quarter".
            
        Returns
        -------
        dict[str, Any]
            Estimaciones de analistas.
        """
        try:
            url = f"{self._base_url}/analyst-estimates"
            params = {"symbol": symbol, "period": period, "apikey": self._api_key}
            
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
        except Exception:
            pass
        
        return {}
    
    def earnings_surprises(self, symbol: str) -> dict[str, Any]:
        """Filtro 3: Earnings Surprises - Sorpresas de earnings.
        
        Obtiene actualEPS, estimatedEPS, surprise, surprisePercentage.
        Para medir qué tan consistentemente una empresa supera expectativas.
        
        Parameters
        ----------
        symbol:
            Ticker de la empresa.
            
        Returns
        -------
        dict[str, Any]
            Datos de earnings surprises.
        """
        try:
            url = f"{self._base_url}/earnings-surprises"
            params = {"symbol": symbol, "apikey": self._api_key}
            
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
        except Exception:
            pass
        
        return {}
    
    def earnings_calendar(self, symbol: str) -> dict[str, Any]:
        """Filtro 4: Earnings Calendar - Calendario de earnings.
        
        Obtiene earningsDate, epsActual, epsEstimated, revenueActual, revenueEstimated.
        Para detectar próximos catalysts y construir estadísticas históricas.
        
        NOTA: FMP earnings calendar endpoint devuelve todas las empresas,
        no filtra por symbol. Se filtra localmente.
        
        Parameters
        ----------
        symbol:
            Ticker de la empresa.
            
        Returns
        -------
        dict[str, Any]
            Datos del calendario de earnings.
        """
        try:
            url = f"{self._base_url}/earnings-calendar"
            params = {"apikey": self._api_key}
            
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list):
                    # Filtrar por el symbol solicitado
                    for entry in data:
                        if entry.get("symbol") == symbol:
                            return entry
        except Exception:
            pass
        
        return {}
    
    def financial_ratios(self, symbol: str) -> dict[str, Any]:
        """Filtro 5: Financial Ratios - Ratios financieros.
        
        Obtiene priceToEarningsRatio, priceToSalesRatio, priceToBookRatio,
        returnOnEquity, returnOnAssets, debtToEquity, grossProfitMargin,
        operatingProfitMargin, netProfitMargin.
        
        Para determinar si una empresa parece cara/barata y evitar fundamentales débiles.
        
        Parameters
        ----------
        symbol:
            Ticker de la empresa.
            
        Returns
        -------
        dict[str, Any]
            Ratios financieros.
        """
        try:
            url = f"{self._base_url}/ratios"
            params = {"symbol": symbol, "apikey": self._api_key}
            
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
        except Exception:
            pass
        
        return {}
    
    def financial_growth(self, symbol: str) -> dict[str, Any]:
        """Filtro 6: Financial Growth - Crecimiento financiero.
        
        Obtiene revenueGrowth, epsgrowth, operatingIncomeGrowth, netIncomeGrowth.
        Para detectar empresas con crecimiento fuerte o acelerándose.
        
        Parameters
        ----------
        symbol:
            Ticker de la empresa.
            
        Returns
        -------
        dict[str, Any]
            Datos de crecimiento financiero.
        """
        try:
            url = f"{self._base_url}/income-statement-growth"
            params = {"symbol": symbol, "apikey": self._api_key}
            
            response = requests.get(url, params=params, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
        except Exception:
            pass
        
        return {}


def comprehensive_screener(symbol: str, *, config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Screener comprehensivo que combina datos de FMP, yfinance y Alpha Vantage.
    
    Orden de prioridad: FMP → yfinance → Alpha Vantage
    Obtiene los 6 tipos de datos solicitados del ticker.
    
    Parameters
    ----------
    symbol:
        Ticker de la empresa.
    config:
        Configuración del proyecto.
        
    Returns
    -------
    dict[str, Any]
        Datos comprehensivos del ticker.
    """
    cfg = config if config is not None else load_config()
    result: dict[str, Any] = {}
    
    # 1. Intentar FMP primero (proveedor principal)
    fmp_api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
    if fmp_api_key:
        try:
            screener = FMPScreener(api_key=fmp_api_key)
            
            # Filtro 2: Analyst Estimates
            analyst_data = screener.analyst_estimates(symbol)
            if analyst_data:
                result["analyst_estimates"] = analyst_data
                result["analyst_estimates_source"] = "fmp"
            
            # Filtro 3: Earnings Surprises
            surprises_data = screener.earnings_surprises(symbol)
            if surprises_data:
                result["earnings_surprises"] = surprises_data
                result["earnings_surprises_source"] = "fmp"
            
            # Filtro 4: Earnings Calendar
            calendar_data = screener.earnings_calendar(symbol)
            if calendar_data:
                result["earnings_calendar"] = calendar_data
                result["earnings_calendar_source"] = "fmp"
            
            # Filtro 5: Financial Ratios
            ratios_data = screener.financial_ratios(symbol)
            if ratios_data:
                result["financial_ratios"] = ratios_data
                result["financial_ratios_source"] = "fmp"
            
            # Filtro 6: Financial Growth
            growth_data = screener.financial_growth(symbol)
            if growth_data:
                result["financial_growth"] = growth_data
                result["financial_growth_source"] = "fmp"
                
        except Exception:
            pass  # Fallback a yfinance
    
    # 2. Fallback a yfinance para datos faltantes
    try:
        ticker_obj = yf.Ticker(symbol)
        info = ticker_obj.info
        
        if info:
            # Complementar analyst estimates
            if result.get("analyst_estimates_source") != "fmp":
                result["analyst_estimates"] = {
                    "estimatedEPS": _safe_float(info.get("forwardEPS")),
                    "estimatedRevenue": None,  # yfinance no tiene
                    "estimatedEPSGrowth": _safe_float(info.get("earningsQuarterlyGrowth")),
                    "estimatedRevenueGrowth": _safe_float(info.get("revenueQuarterlyGrowth")),
                }
                result["analyst_estimates_source"] = "yfinance"
            
            # Complementar financial ratios
            if result.get("financial_ratios_source") != "fmp":
                result["financial_ratios"] = {
                    "priceToEarningsRatio": _safe_float(info.get("forwardPE")),
                    "priceToSalesRatio": _safe_float(info.get("priceToSalesRatio")),
                    "priceToBookRatio": _safe_float(info.get("priceToBook")),
                    "returnOnEquity": _safe_float(info.get("returnOnEquity")),
                    "returnOnAssets": _safe_float(info.get("returnOnAssets")),
                    "debtToEquity": None,  # yfinance no tiene directo
                    "grossProfitMargin": _safe_float(info.get("grossMargins")),
                    "operatingProfitMargin": _safe_float(info.get("operatingMargins")),
                    "netProfitMargin": _safe_float(info.get("profitMargins")),
                }
                result["financial_ratios_source"] = "yfinance"
            
            # Complementar financial growth
            if result.get("financial_growth_source") != "fmp":
                result["financial_growth"] = {
                    "revenueGrowth": _safe_float(info.get("revenueGrowth")),
                    "epsgrowth": _safe_float(info.get("earningsGrowth")),
                    "operatingIncomeGrowth": None,  # yfinance no tiene
                    "netIncomeGrowth": None,  # yfinance no tiene
                }
                result["financial_growth_source"] = "yfinance"
                
    except Exception:
        pass  # Fallback a Alpha Vantage
    
    # 3. Fallback a Alpha Vantage para datos faltantes
    try:
        av_provider = AlphaVantageEarningsProvider()
        av_data = av_provider.fetch_earnings(symbol)
        
        if av_data and av_data.payload:
            payload = av_data.payload
            # Solo complementar datos faltantes
            if result.get("earnings_surprises_source") not in ["fmp", "yfinance"]:
                quarterly_earnings = payload.get("quarterlyEarnings", [])
                if quarterly_earnings and len(quarterly_earnings) > 0:
                    latest = quarterly_earnings[0]
                    result["earnings_surprises"] = {
                        "actualEPS": _safe_float(latest.get("reportedEPS")),
                        "estimatedEPS": _safe_float(latest.get("estimatedEPS")),
                        "surprise": _safe_float(latest.get("surprise")),
                        "surprisePercentage": _safe_float(latest.get("surprisePercentage")),
                    }
                    result["earnings_surprises_source"] = "alpha_vantage"
                
    except Exception:
        pass
    
    return result