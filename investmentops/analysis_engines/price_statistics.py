"""Motor de análisis estadístico de precios históricos.

Este módulo calcula recomendaciones de precio basadas EXCLUSIVAMENTE en el
comportamiento histórico del precio de cada acción. NO intenta calcular valor
intrínseco, fair value fundamental ni hacer DCF.

Responde únicamente:
- ¿A qué precio históricamente tendría sentido considerar una compra?
- ¿A qué precio históricamente tendría sentido considerar una venta?
- ¿Dónde está el precio actual dentro de su distribución histórica?
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf


@dataclass(frozen=True)
class PriceStatisticsResult:
    """Resultado del análisis estadístico de precios.

    Attributes
    ----------
    current_price:
        Precio actual de la acción.
    p10:
        Percentil 10 histórico.
    p25:
        Percentil 25 histórico (precio recomendado de compra).
    p50:
        Percentil 50 histórico (mediana).
    p75:
        Percentil 75 histórico (precio recomendado de venta).
    p90:
        Percentil 90 histórico.
    current_percentile:
        Percentil en el que se encuentra el precio actual.
    position_classification:
        Clasificación de la posición del precio actual (VERY_CHEAP, CHEAP, etc.).
    recommended_buy_price:
        Referencia de compra basada en el P25 de los últimos 12 meses.
    recommended_sell_price:
        Referencia de venta basada en el P75 de los últimos 12 meses.
    buy_signal:
        Señal de compra (STRONG_BUY, BUY, HOLD).
    sell_signal:
        Señal de venta (STRONG_SELL, SELL, HOLD).
    price_confidence:
        Nivel de confianza en las recomendaciones (HIGH, MEDIUM, LOW).
    sma50:
        Media móvil simple de 50 días.
    sma200:
        Media móvil simple de 200 días.
    volatility:
        Volatilidad anualizada.
    drawdown:
        Drawdown actual.
    max_drawdown:
        Drawdown máximo histórico.
    observations:
        Cantidad de observaciones históricas.
    historical_period:
        Período histórico utilizado (fechas de inicio y fin).
    """

    current_price: float | None
    p10: float | None
    p25: float | None
    p50: float | None
    p75: float | None
    p90: float | None
    current_percentile: float | None
    position_classification: str | None
    recommended_buy_price: float | None
    recommended_sell_price: float | None
    buy_signal: str | None
    sell_signal: str | None
    price_confidence: str | None
    sma50: float | None
    sma200: float | None
    volatility: float | None
    drawdown: float | None
    max_drawdown: float | None
    observations: int
    historical_period: tuple[str, str] | None
    daily_change_pct: float | None = None
    weekly_change_pct: float | None = None


def calculate_price_statistics(ticker: str, *, years: int = 5) -> PriceStatisticsResult:
    """Calcula estadísticas de precio histórico para un ticker.

    Parameters
    ----------
    ticker:
        Símbolo de la acción a analizar.
    years:
        Cantidad de años de histórico a utilizar (default: 5).

    Returns
    -------
    PriceStatisticsResult
        Objeto con todas las estadísticas calculadas. Si no hay suficientes
        datos, los valores numéricos serán None y las señales serán HOLD.
    """
    # Obtener histórico de precios
    end_date = datetime.now()
    start_date = end_date - timedelta(days=years * 365)

    try:
        asset = yf.Ticker(ticker)
        hist = asset.history(start=start_date, end=end_date)
    except Exception:
        # Si falla la obtención de datos, devolver resultado vacío
        return _create_empty_result()

    if hist is None or hist.empty:
        return _create_empty_result()

    # Convertir OHLC de la moneda local a USD cuando el listado no cotiza en
    # dólares (EUR para .F, HUF para .BD, etc.). Sin esto, un precio extranjero
    # se reporta como USD y distorsiona percentiles y niveles de compra/venta.
    quote_currency = None
    try:
        info = asset.info
        if isinstance(info, dict):
            quote_currency = info.get("currency") or None
    except Exception:
        quote_currency = None
    if quote_currency and str(quote_currency).strip().upper() != "USD":
        try:
            from investmentops.data_layer.normalization import _fetch_fx_rate

            rate = _fetch_fx_rate(str(quote_currency), "USD")
            if rate and rate > 0:
                hist = hist.copy()
                for column in ("Open", "High", "Low", "Close"):
                    if column in hist.columns:
                        hist[column] = pd.to_numeric(hist[column], errors="coerce") * float(rate)
        except Exception:
            pass

    # Limpiar datos: eliminar NaN y precios no válidos; cierres repetidos en
    # fechas distintas siguen siendo observaciones financieras válidas.
    clean_hist = hist.copy()
    clean_hist = clean_hist.dropna(subset=["Close"])
    clean_hist = clean_hist[clean_hist["Close"] > 0]
    clean_hist = clean_hist.sort_index()

    if len(clean_hist) < 50:  # Mínimo de observaciones para análisis razonable
        return _create_empty_result()

    # Extraer precios de cierre
    prices = clean_hist["Close"].values

    # Calcular percentiles
    p10 = np.percentile(prices, 10)
    p25 = np.percentile(prices, 25)
    p50 = np.percentile(prices, 50)
    p75 = np.percentile(prices, 75)
    p90 = np.percentile(prices, 90)

    # Obtener precio actual
    current_price = None
    try:
        info = asset.info
        if isinstance(info, dict):
            current_price = info.get("currentPrice") or info.get("regularMarketPrice")
            if current_price is not None:
                current_price = float(current_price)
    except Exception:
        pass

    if current_price is not None and quote_currency and str(quote_currency).strip().upper() != "USD":
        try:
            from investmentops.data_layer.normalization import _fetch_fx_rate

            rate = _fetch_fx_rate(str(quote_currency), "USD")
            if rate and rate > 0:
                current_price = current_price * float(rate)
        except Exception:
            pass

    if current_price is None or current_price <= 0:
        current_price = prices[-1]  # Usar el último precio disponible

    # Calcular percentil actual
    current_percentile = (np.sum(prices <= current_price) / len(prices)) * 100

    # Clasificar posición del precio actual
    position_classification = _classify_position(current_percentile)

    # La posición usa cinco años para detectar extremos. Las referencias de
    # entrada/salida usan el último año para no anclarse en etapas antiguas.
    recent_prices = prices[-min(252, len(prices)):]
    recommended_buy_price = np.percentile(recent_prices, 25)
    recommended_sell_price = np.percentile(recent_prices, 75)

    # Calcular señales
    buy_signal = _calculate_buy_signal(current_price, p10, p25)
    sell_signal = _calculate_sell_signal(current_price, p75, p90)

    # Calcular confianza basada en cantidad de observaciones
    price_confidence = _calculate_confidence(len(prices))

    # Calcular SMA50 y SMA200
    sma50 = _calculate_sma(prices, 50)
    sma200 = _calculate_sma(prices, 200)

    # Calcular volatilidad anualizada
    volatility = _calculate_volatility(prices)

    # Calcular drawdown actual y máximo
    drawdown, max_drawdown = _calculate_drawdowns(prices)
    daily_change_pct = _calculate_recent_price_change(prices, current_price, 1)
    weekly_change_pct = _calculate_recent_price_change(prices, current_price, 5)

    return PriceStatisticsResult(
        current_price=current_price,
        p10=float(p10),
        p25=float(p25),
        p50=float(p50),
        p75=float(p75),
        p90=float(p90),
        current_percentile=float(current_percentile),
        position_classification=position_classification,
        recommended_buy_price=float(recommended_buy_price) if recommended_buy_price is not None else None,
        recommended_sell_price=float(recommended_sell_price) if recommended_sell_price is not None else None,
        buy_signal=buy_signal,
        sell_signal=sell_signal,
        price_confidence=price_confidence,
        sma50=float(sma50) if sma50 is not None else None,
        sma200=float(sma200) if sma200 is not None else None,
        volatility=float(volatility) if volatility is not None else None,
        drawdown=float(drawdown) if drawdown is not None else None,
        max_drawdown=float(max_drawdown) if max_drawdown is not None else None,
        observations=len(prices),
        historical_period=(clean_hist.index[0].strftime("%Y-%m-%d"), clean_hist.index[-1].strftime("%Y-%m-%d")),
        daily_change_pct=daily_change_pct,
        weekly_change_pct=weekly_change_pct,
    )


def _create_empty_result() -> PriceStatisticsResult:
    """Crea un resultado vacío cuando no hay datos suficientes."""
    return PriceStatisticsResult(
        current_price=None,
        p10=None,
        p25=None,
        p50=None,
        p75=None,
        p90=None,
        current_percentile=None,
        position_classification=None,
        recommended_buy_price=None,
        recommended_sell_price=None,
        buy_signal="HOLD",
        sell_signal="HOLD",
        price_confidence="LOW",
        sma50=None,
        sma200=None,
        volatility=None,
        drawdown=None,
        max_drawdown=None,
        observations=0,
        historical_period=None,
    )


def _classify_position(percentile: float) -> str:
    """Clasifica la posición del precio actual según su percentil."""
    if percentile <= 10:
        return "VERY_CHEAP"
    elif percentile <= 25:
        return "CHEAP"
    elif percentile <= 50:
        return "BELOW_MEDIAN"
    elif percentile <= 75:
        return "ABOVE_MEDIAN"
    elif percentile <= 90:
        return "EXPENSIVE"
    else:
        return "VERY_EXPENSIVE"


def _calculate_buy_signal(current_price: float, p10: float, p25: float) -> str:
    """Calcula la señal de compra basada en percentiles."""
    if current_price <= p10:
        return "STRONG_BUY"
    elif current_price <= p25:
        return "BUY"
    else:
        return "HOLD"


def _calculate_sell_signal(current_price: float, p75: float, p90: float) -> str:
    """Calcula la señal de venta basada en percentiles."""
    if current_price >= p90:
        return "STRONG_SELL"
    elif current_price >= p75:
        return "SELL"
    else:
        return "HOLD"


def _calculate_confidence(observations: int) -> str:
    """Calcula el nivel de confianza basado en la cantidad de observaciones."""
    if observations >= 1000:
        return "HIGH"
    elif observations >= 500:
        return "MEDIUM"
    else:
        return "LOW"


def _calculate_sma(prices: np.ndarray, period: int) -> float | None:
    """Calcula la media móvil simple para un período dado."""
    if len(prices) < period:
        return None
    return float(np.mean(prices[-period:]))


def _calculate_recent_price_change(
    prices: np.ndarray,
    current_price: float,
    sessions: int,
) -> float | None:
    if sessions < 1 or len(prices) <= sessions:
        return None
    reference_price = prices[-(sessions + 1)]
    if not np.isfinite(reference_price) or reference_price <= 0:
        return None
    historical_change = prices[-1] / reference_price - 1.0
    current_quote_change = current_price / reference_price - 1.0
    return float(min(historical_change, current_quote_change))


def _calculate_volatility(prices: np.ndarray) -> float | None:
    """Calcula la volatilidad anualizada de los retornos diarios."""
    if len(prices) < 2:
        return None

    returns = np.diff(prices) / prices[:-1]
    # Evitar divisiones por cero o valores inválidos
    valid_returns = returns[~np.isnan(returns) & ~np.isinf(returns) & (returns != 0)]

    if len(valid_returns) < 2:
        return None

    std_dev = np.std(valid_returns)
    # Anualizar: asumiendo ~252 días de trading por año
    annualized_volatility = std_dev * np.sqrt(252)
    return float(annualized_volatility)


def _calculate_drawdowns(prices: np.ndarray) -> tuple[float | None, float | None]:
    """Calcula el drawdown actual y el drawdown máximo histórico."""
    if len(prices) < 2:
        return None, None

    # Calcular el máximo acumulado (running maximum)
    running_max = np.maximum.accumulate(prices)

    # Calcular drawdown en cada punto
    drawdowns = (prices - running_max) / running_max

    # Drawdown actual (último valor)
    current_drawdown = drawdowns[-1]

    # Drawdown máximo
    max_drawdown = np.min(drawdowns)

    return float(current_drawdown), float(max_drawdown)
