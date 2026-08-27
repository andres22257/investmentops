"""Sistema centralizado de fallback para estadísticas financieras.

Este módulo implementa un sistema de fallback inteligente para obtener
estadísticas financieras de múltiples proveedores en orden de prioridad:
1. FMP (principal, cuando hay API key y el endpoint está disponible)
2. yfinance (fallback, datos muy completos)
3. Alpha Vantage (último fallback, máxima coverage)

NOTA IMPORTANTE SOBRE FMP:
- Los endpoints "stable" (ej. /stable/grades-consensus) funcionan con el plan gratuito
- Los endpoints estándar (/api/v3/income-statement, etc.) devuelven 403 con el plan gratuito
- Por lo tanto, FMP solo funciona para analyst ratings, no para fundamentales estándar
- yfinance se usa como fallback para fundamentales cuando FMP falla

Objetivo: Minimizar la probabilidad de que una empresa no tenga datos
de una estadística específica.
"""

from __future__ import annotations

from typing import Any

import yfinance as yf

from investmentops.config import load_config
from investmentops.data_providers.alpha_vantage import AlphaVantageEarningsProvider


def _safe_float(val: Any) -> float | None:
    """Convierte un valor a float de forma segura."""
    if val is None:
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def fetch_company_statistics(ticker: str, *, config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Obtiene estadísticas financieras de una empresa con fallback entre proveedores.
    
    Orden de prioridad:
    1. FMP (principal, cuando hay API key)
    2. yfinance (fallback, datos muy completos)
    3. Alpha Vantage (último fallback, máxima coverage)
    
    Parameters
    ----------
    ticker:
        Ticker de la empresa.
    config:
        Configuración del proyecto.
        
    Returns
    -------
    dict[str, Any]
        Diccionario con todas las estadísticas disponibles, combinando datos
        de múltiples proveedores. Cada estadística incluye su fuente.
    """
    cfg = config if config is not None else load_config()
    stats: dict[str, Any] = {}
    
    # 1. Intentar FMP primero (proveedor principal)
    fmp_api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
    if fmp_api_key:
        try:
            import requests
            
            # Intentar obtener datos fundamentales de FMP
            url = f"https://financialmodelingprep.com/api/v3/income-statement/{ticker}?apikey={fmp_api_key}"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 0:
                    income = data[0]
                    stats["revenue"] = {"value": _safe_float(income.get("revenue")), "source": "fmp"}
                    stats["net_income"] = {"value": _safe_float(income.get("netIncome")), "source": "fmp"}
                    if len(data) > 1:
                        previous = data[1]
                        revenue = _safe_float(income.get("revenue"))
                        previous_revenue = _safe_float(previous.get("revenue"))
                        net_income = _safe_float(income.get("netIncome"))
                        previous_net_income = _safe_float(previous.get("netIncome"))
                        if revenue is not None and previous_revenue not in (None, 0):
                            stats["revenue_growth"] = {
                                "value": revenue / previous_revenue - 1,
                                "source": "fmp",
                            }
                        if net_income is not None and previous_net_income not in (None, 0):
                            stats["earnings_growth"] = {
                                "value": net_income / previous_net_income - 1,
                                "source": "fmp",
                            }
            
            # Intentar balance sheet
            url = f"https://financialmodelingprep.com/api/v3/balance-sheet-statement/{ticker}?apikey={fmp_api_key}"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 0:
                    balance = data[0]
                    stats["total_debt"] = {"value": _safe_float(balance.get("totalDebt")), "source": "fmp"}
                    stats["total_assets"] = {"value": _safe_float(balance.get("totalAssets")), "source": "fmp"}
                    stats["total_equity"] = {"value": _safe_float(balance.get("totalStockholdersEquity")), "source": "fmp"}
            
            # Intentar quote para market data
            url = f"https://financialmodelingprep.com/api/v3/quote/{ticker}?apikey={fmp_api_key}"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 0:
                    quote = data[0]
                    stats["current_price"] = {"value": _safe_float(quote.get("price")), "source": "fmp"}
                    stats["market_cap"] = {"value": _safe_float(quote.get("marketCap")), "source": "fmp"}
                    
        except Exception:
            pass  # Fallback a yfinance
    
    # 2. Fallback a yfinance para datos faltantes
    try:
        ticker_obj = yf.Ticker(ticker)
        info = ticker_obj.info
        
        if info:
            # Solo agregar si FMP no tuvo el dato
            if stats.get("current_price", {}).get("value") is None:
                stats["current_price"] = {"value": _safe_float(info.get("currentPrice")), "source": "yfinance"}
            if stats.get("market_cap", {}).get("value") is None:
                stats["market_cap"] = {"value": _safe_float(info.get("marketCap")), "source": "yfinance"}
            if stats.get("forward_pe", {}).get("value") is None:
                stats["forward_pe"] = {"value": _safe_float(info.get("forwardPE")), "source": "yfinance"}
            if stats.get("trailing_pe", {}).get("value") is None:
                stats["trailing_pe"] = {"value": _safe_float(info.get("trailingPE")), "source": "yfinance"}
            if stats.get("price_to_book", {}).get("value") is None:
                stats["price_to_book"] = {"value": _safe_float(info.get("priceToBook")), "source": "yfinance"}
            if stats.get("beta", {}).get("value") is None:
                stats["beta"] = {"value": _safe_float(info.get("beta")), "source": "yfinance"}
            
            # Estadísticas fundamentales
            if stats.get("revenue", {}).get("value") is None:
                stats["revenue"] = {"value": _safe_float(info.get("totalRevenue")), "source": "yfinance"}
            if stats.get("net_income", {}).get("value") is None:
                stats["net_income"] = {"value": _safe_float(info.get("netIncomeToCommon")), "source": "yfinance"}
            if stats.get("total_debt", {}).get("value") is None:
                stats["total_debt"] = {"value": _safe_float(info.get("totalDebt")), "source": "yfinance"}
            if stats.get("total_assets", {}).get("value") is None:
                stats["total_assets"] = {"value": _safe_float(info.get("totalAssets")), "source": "yfinance"}
            if stats.get("total_equity", {}).get("value") is None:
                stats["total_equity"] = {"value": _safe_float(info.get("totalStockholderEquity")), "source": "yfinance"}
            if stats.get("return_on_equity", {}).get("value") is None:
                stats["return_on_equity"] = {"value": _safe_float(info.get("returnOnEquity")), "source": "yfinance"}
            if stats.get("profit_margins", {}).get("value") is None:
                stats["profit_margins"] = {"value": _safe_float(info.get("profitMargins")), "source": "yfinance"}
            if stats.get("operating_margins", {}).get("value") is None:
                stats["operating_margins"] = {"value": _safe_float(info.get("operatingMargins")), "source": "yfinance"}
            
            # Estadísticas de crecimiento
            if stats.get("revenue_growth", {}).get("value") is None:
                stats["revenue_growth"] = {"value": _safe_float(info.get("revenueGrowth")), "source": "yfinance"}
            if stats.get("earnings_growth", {}).get("value") is None:
                stats["earnings_growth"] = {"value": _safe_float(info.get("earningsGrowth")), "source": "yfinance"}
            if stats.get("earnings_quarterly_growth", {}).get("value") is None:
                stats["earnings_quarterly_growth"] = {"value": _safe_float(info.get("earningsQuarterlyGrowth")), "source": "yfinance"}
            if stats.get("revenue_quarterly_growth", {}).get("value") is None:
                stats["revenue_quarterly_growth"] = {"value": _safe_float(info.get("revenueQuarterlyGrowth")), "source": "yfinance"}
            
            # Estadísticas institucionales
            if stats.get("institutional_percent", {}).get("value") is None:
                stats["institutional_percent"] = {"value": _safe_float(info.get("heldPercentInstitutions")), "source": "yfinance"}
            
            # Estadísticas de dividendos
            if stats.get("dividend_yield", {}).get("value") is None:
                stats["dividend_yield"] = {"value": _safe_float(info.get("dividendYield")), "source": "yfinance"}
            if stats.get("dividend_rate", {}).get("value") is None:
                stats["dividend_rate"] = {"value": _safe_float(info.get("dividendRate")), "source": "yfinance"}
            
            # Estadísticas de cash flow
            if stats.get("operating_cashflow", {}).get("value") is None:
                stats["operating_cashflow"] = {"value": _safe_float(info.get("operatingCashflow")), "source": "yfinance"}
            if stats.get("free_cashflow", {}).get("value") is None:
                stats["free_cashflow"] = {"value": _safe_float(info.get("freeCashflow")), "source": "yfinance"}
            
    except Exception:
        pass  # Fallback a Alpha Vantage
    
    # 3. Fallback a Alpha Vantage para datos faltantes
    try:
        av_provider = AlphaVantageEarningsProvider(config=cfg)
        av_data = av_provider.fetch_analyst_ratings(ticker)
        
        if av_data and av_data.payload:
            payload = av_data.payload
            # Solo agregar si yfinance/FMP no tuvieron el dato
            if stats.get("forward_pe", {}).get("value") is None:
                stats["forward_pe"] = {"value": _safe_float(payload.get("PERatio")), "source": "alpha_vantage"}
            if stats.get("return_on_equity", {}).get("value") is None:
                stats["return_on_equity"] = {"value": _safe_float(payload.get("ReturnOnEquityTTM")), "source": "alpha_vantage"}
            if stats.get("profit_margins", {}).get("value") is None:
                stats["profit_margins"] = {"value": _safe_float(payload.get("ProfitMargin")), "source": "alpha_vantage"}
            if stats.get("revenue", {}).get("value") is None:
                stats["revenue"] = {"value": _safe_float(payload.get("RevenueTTM")), "source": "alpha_vantage"}
                
    except Exception:
        pass
    
    # Calcular métricas derivadas si no están disponibles
    if stats.get("revenue", {}).get("value") and stats.get("net_income", {}).get("value"):
        revenue = stats["revenue"]["value"]
        net_income = stats["net_income"]["value"]
        if revenue > 0 and net_income is not None and stats.get("profit_margins", {}).get("value") is None:
            stats["profit_margins"] = {"value": net_income / revenue, "source": "calculated"}

    if stats.get("market_cap", {}).get("value") is not None and stats.get("revenue", {}).get("value"):
        market_cap = stats["market_cap"]["value"]
        revenue = stats["revenue"]["value"]
        if revenue > 0 and stats.get("price_to_sales", {}).get("value") is None:
            stats["price_to_sales"] = {"value": market_cap / revenue, "source": "calculated"}
    
    if stats.get("total_debt", {}).get("value") is not None and stats.get("total_equity", {}).get("value") is not None:
        debt = stats["total_debt"]["value"]
        equity = stats["total_equity"]["value"]
        if equity > 0 and debt is not None and stats.get("debt_to_equity", {}).get("value") is None:
            stats["debt_to_equity"] = {"value": debt / equity, "source": "calculated"}
    
    return stats


def get_statistics_value(stats: dict[str, Any], key: str) -> float | None:
    """Obtiene el valor de una estadística del diccionario de estadísticas.
    
    Parameters
    ----------
    stats:
        Diccionario de estadísticas de fetch_company_statistics.
    key:
        Clave de la estadística a obtener.
        
    Returns
    -------
    Optional[float]
        Valor de la estadística o None si no está disponible.
    """
    stat = stats.get(key, {})
    if isinstance(stat, dict):
        return stat.get("value")
    return None


def get_statistics_source(stats: dict[str, Any], key: str) -> str | None:
    """Obtiene la fuente de una estadística del diccionario de estadísticas.
    
    Parameters
    ----------
    stats:
        Diccionario de estadísticas de fetch_company_statistics.
    key:
        Clave de la estadística a obtener.
        
    Returns
    -------
    Optional[str]
        Fuente de la estadística o None si no está disponible.
    """
    stat = stats.get(key, {})
    if isinstance(stat, dict):
        return stat.get("source")
    return None