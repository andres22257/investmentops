from __future__ import annotations

import math
import warnings
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

from investmentops.ai_providers.factory import build_ai_provider
from investmentops.ai_providers.selection import resolve_agent_provider
from investmentops.analysis_engines.prompts import load_prompt
from investmentops.data_layer.portfolio import load_portfolio_profile
from investmentops.sec_edgar import recent_sec_filing_date
from investmentops.config import load_config


@dataclass
class EarningsOpportunityCandidate:
    ticker: str
    company_name: str
    earnings_date: date | None
    days_to_earnings: int | None
    score: float
    classification: str
    eps_beat_rate: float | None
    revenue_beat_rate: float | None
    avg_eps_surprise: float | None
    avg_revenue_surprise: float | None
    avg_next_day_return: float | None
    positive_next_day_rate: float | None
    revenue_growth: float | None
    eps_growth: float | None
    momentum: float | None
    volatility: float | None
    sector: str | None = None
    market_cap: float | None = None
    suggested_exit_price: float | None = None
    suggested_entry_price: float | None = None
    median_eps_surprise: float | None = None
    median_revenue_surprise: float | None = None
    num_eps_beats: int | None = None
    num_eps_misses: int | None = None
    num_revenue_beats: int | None = None
    num_revenue_misses: int | None = None
    max_eps_surprise: float | None = None
    max_revenue_surprise: float | None = None
    expectation_difficulty: str | None = None
    sec_filing_date: date | None = None
    sec_filing_days: int | None = None
    beat_probability: float | None = None
    # Enhanced metrics for better trading analysis
    num_earnings_observations: int | None = None  # Total historical earnings data points
    last_eps_surprise: float | None = None  # Most recent EPS surprise
    last_revenue_surprise: float | None = None  # Most recent revenue surprise
    eps_surprise_std: float | None = None  # Standard deviation of EPS surprises
    revenue_surprise_std: float | None = None  # Standard deviation of revenue surprises
    eps_beat_confidence: float | None = None  # Confidence score based on sample size
    revenue_beat_confidence: float | None = None  # Confidence score based on sample size
    # Enhanced post-earnings reaction metrics
    median_next_day_return: float | None = None
    best_next_day_return: float | None = None
    worst_next_day_return: float | None = None
    next_day_return_std: float | None = None
    avg_2day_return: float | None = None
    avg_3day_return: float | None = None
    avg_5day_return: float | None = None
    avg_positive_return_magnitude: float | None = None  # Avg gain when positive
    avg_negative_return_magnitude: float | None = None  # Avg loss when negative
    earnings_reaction_volatility: float | None = None  # Volatility of earnings reactions
    surprise_to_reaction_correlation: float | None = None  # Correlation between surprise and price reaction
    # Trend and consistency metrics
    eps_beat_streak_4: int | None = None  # Consecutive beats in last 4 quarters
    eps_beat_streak_8: int | None = None  # Consecutive beats in last 8 quarters
    eps_beat_streak_12: int | None = None  # Consecutive beats in last 12 quarters
    revenue_beat_streak_4: int | None = None
    revenue_beat_streak_8: int | None = None
    eps_trend_4: float | None = None  # EPS surprise trend last 4 quarters
    eps_trend_8: float | None = None  # EPS surprise trend last 8 quarters
    revenue_trend_4: float | None = None  # Revenue surprise trend last 4 quarters
    revenue_trend_8: float | None = None  # Revenue surprise trend last 8 quarters
    # Current estimates from calendar
    current_eps_estimate: float | None = None
    current_eps_estimate_high: float | None = None
    current_eps_estimate_low: float | None = None
    current_revenue_estimate: float | None = None
    current_revenue_estimate_high: float | None = None
    current_revenue_estimate_low: float | None = None
    # Overall confidence in analysis
    analysis_confidence: float | None = None  # Overall confidence (0-1) based on data availability
    # NEW: Technical indicators for short-term trading
    rsi_14: float | None = None  # RSI 14-periods
    rsi_signal: str | None = None  # "overbought", "oversold", "neutral"
    ema_9: float | None = None  # 9-period EMA
    ema_21: float | None = None  # 21-period EMA
    ema_signal: str | None = None  # "bullish", "bearish", "neutral"
    bollinger_upper: float | None = None  # Upper Bollinger Band
    bollinger_lower: float | None = None  # Lower Bollinger Band
    bollinger_position: str | None = None  # "above_upper", "between", "below_lower"
    rvol: float | None = None  # Relative Volume (current / average 14-30 days)
    rvol_signal: str | None = None  # "high", "normal", "low"
    bid_ask_ratio: float | None = None  # Bid/Ask ratio (order flow)
    order_flow_signal: str | None = None  # "strong_buy", "buy", "sell", "strong_sell"
    current_price: float | None = None  # Current price for technical analysis
    # NEW: Professional trading metrics (short squeeze, options, sector correlation)
    short_interest: float | None = None  # Short Interest percentage
    short_interest_signal: str | None = None  # "high", "normal", "low"
    days_to_cover: float | None = None  # Days to cover short positions
    put_call_ratio: float | None = None  # Put/Call ratio (options sentiment)
    put_call_signal: str | None = None  # "bullish", "bearish", "neutral"
    implied_volatility: float | None = None  # Implied Volatility (IV)
    iv_signal: str | None = None  # "high", "normal", "low"
    sector_etf_correlation: float | None = None  # Correlation with sector ETF
    sector_etf_ticker: str | None = None  # Main sector ETF ticker
    sector_etf_momentum: float | None = None  # Momentum of sector ETF
    # NEW: News sentiment analysis
    news_sentiment_score: float | None = None  # Sentiment score (-1 to 1)
    news_sentiment_label: str | None = None  # "very_positive", "positive", "neutral", "negative", "very_negative"
    recent_news_count: int | None = None  # Number of recent news items
    recent_news_items: list[dict[str, Any]] | None = None  # Actual news items for AI analysis


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None
    return None


def _normalize_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime().date()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return datetime.fromisoformat(text.split("T", 1)[0]).date()
        except ValueError:
            try:
                return datetime.strptime(text, "%Y-%m-%d").date()
            except ValueError:
                return None
    return None


def calculate_earnings_proximity(
    earnings_date: date | None,
    reference_date: date | None = None,
) -> int | None:
    if earnings_date is None:
        return None
    if reference_date is None:
        reference_date = datetime.now(timezone.utc).date()
    delta = (earnings_date - reference_date).days
    return max(0, delta)


def _beat_rate(actual: Sequence[float | None], expected: Sequence[float | None]) -> float | None:
    valid_pairs = []
    for actual_value, expected_value in zip(actual, expected):
        if actual_value is None or expected_value is None:
            continue
        if expected_value == 0:
            continue
        valid_pairs.append((actual_value, expected_value))
    if not valid_pairs:
        return None
    beats = sum(1 for actual_value, expected_value in valid_pairs if actual_value > expected_value)
    return beats / len(valid_pairs)


def calculate_eps_beat_rate(actual: Sequence[float | None], expected: Sequence[float | None]) -> float | None:
    return _beat_rate(actual, expected)


def calculate_revenue_beat_rate(actual: Sequence[float | None], expected: Sequence[float | None]) -> float | None:
    return _beat_rate(actual, expected)


def calculate_average_surprise(surprises: Sequence[float]) -> float | None:
    if not surprises:
        return None
    return sum(float(v) for v in surprises) / len(surprises)


def calculate_next_day_return(prices: Sequence[float], index: int) -> float | None:
    if not prices or index < 0 or index + 1 >= len(prices):
        return None
    previous = float(prices[index])
    next_value = float(prices[index + 1])
    if previous == 0:
        return None
    return round((next_value / previous) - 1.0, 12)


def calculate_positive_return_rate(returns: Sequence[float]) -> float:
    if not returns:
        return 0.0
    positives = sum(1 for value in returns if value is not None and value > 0)
    return positives / len(returns)


def calculate_pre_earnings_momentum(returns: Sequence[float]) -> float | None:
    if not returns:
        return None
    values = [float(v) for v in returns if v is not None]
    if not values:
        return None
    return sum(values) / len(values)


def _safe_mean(values: Sequence[float | None]) -> float | None:
    cleaned = [float(v) for v in values if v is not None]
    if not cleaned:
        return None
    return sum(cleaned) / len(cleaned)


def _safe_pstdev(values: Sequence[float | None]) -> float | None:
    cleaned = [float(v) for v in values if v is not None]
    if len(cleaned) < 2:
        return None
    return pstdev(cleaned)


# NEW: Technical indicator calculation functions for short-term trading
def _calculate_rsi(prices: pd.Series, period: int = 14) -> float | None:
    """Calculate RSI (Relative Strength Index) for given period."""
    if len(prices) < period + 1:
        return None
    
    delta = prices.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    
    return rsi.iloc[-1] if not pd.isna(rsi.iloc[-1]) else None


def _calculate_ema(prices: pd.Series, period: int) -> float | None:
    """Calculate Exponential Moving Average for given period."""
    if len(prices) < period:
        return None
    
    try:
        ema = prices.ewm(span=period, adjust=False).mean()
        return ema.iloc[-1] if not pd.isna(ema.iloc[-1]) else None
    except Exception:
        return None


def _calculate_bollinger_bands(prices: pd.Series, period: int = 20, std_dev: float = 2.0) -> tuple[float | None, float | None]:
    """Calculate Bollinger Bands (upper, lower)."""
    if len(prices) < period:
        return None, None
    
    sma = prices.rolling(window=period).mean()
    std = prices.rolling(window=period).std()
    
    upper = sma + (std * std_dev)
    lower = sma - (std * std_dev)
    
    return upper.iloc[-1] if not pd.isna(upper.iloc[-1]) else None, \
           lower.iloc[-1] if not pd.isna(lower.iloc[-1]) else None


def _calculate_rvol(current_volume: float, historical_volumes: pd.Series, period: int = 20) -> float | None:
    """Calculate Relative Volume (current / average over period)."""
    if len(historical_volumes) < period or current_volume == 0:
        return None
    
    avg_volume = historical_volumes.tail(period).mean()
    if avg_volume == 0:
        return None
    
    return current_volume / avg_volume


def _interpret_rsi(rsi: float) -> str:
    """Interpret RSI value for trading signals."""
    if rsi > 75:
        return "overbought_extreme"
    elif rsi > 70:
        return "overbought"
    elif rsi < 25:
        return "oversold_extreme"
    elif rsi < 30:
        return "oversold"
    else:
        return "neutral"


def _interpret_ema_signal(price: float, ema_9: float, ema_21: float) -> str:
    """Interpret EMA position for trend signal."""
    if price > ema_9 > ema_21:
        return "bullish_strong"
    elif price > ema_9:
        return "bullish"
    elif price < ema_9 < ema_21:
        return "bearish_strong"
    elif price < ema_9:
        return "bearish"
    else:
        return "neutral"


def _interpret_bollinger_position(price: float, upper: float, lower: float) -> str:
    """Interpret price position relative to Bollinger Bands."""
    if price > upper:
        return "above_upper"
    elif price < lower:
        return "below_lower"
    else:
        return "between"


def _interpret_rvol(rvol: float) -> str:
    """Interpret Relative Volume for trading signals."""
    if rvol > 3.0:
        return "very_high"
    elif rvol > 2.0:
        return "high"
    elif rvol > 1.0:
        return "normal"
    else:
        return "low"


def _interpret_order_flow(bid_ask_ratio: float) -> str:
    """Interpret Bid/Ask ratio for order flow signal."""
    if bid_ask_ratio > 1.5:
        return "strong_buy"
    elif bid_ask_ratio > 1.0:
        return "buy"
    elif bid_ask_ratio > 0.67:
        return "sell"
    else:
        return "strong_sell"


def _extract_earnings_dates(asset: Any) -> list[date]:
    dates: list[date] = []
    candidate_maps: list[Any] = []
    for field in (
        "calendar",
        "earnings_calendar",
        "earnings_history",
        "quarterly_earnings",
    ):
        value = getattr(asset, field, None)
        if value is not None:
            candidate_maps.append(value)

    for value in candidate_maps:
        if isinstance(value, dict):
            for key in ("Earnings Date", "earningsDate", "earnings_date", "date"):
                if key in value:
                    extracted = _normalize_date(value.get(key))
                    if extracted is not None:
                        dates.append(extracted)
            for item in value.values():
                if isinstance(item, (list, tuple)):
                    for entry in item:
                        if isinstance(entry, dict):
                            for key in ("date", "period", "reportDate"):
                                extracted = _normalize_date(entry.get(key))
                                if extracted is not None:
                                    dates.append(extracted)
        elif isinstance(value, (list, tuple)):
            for item in value:
                if isinstance(item, dict):
                    for key in ("date", "period", "reportDate", "Earnings Date", "earningsDate"):
                        extracted = _normalize_date(item.get(key))
                        if extracted is not None:
                            dates.append(extracted)
        elif hasattr(value, "to_dict"):
            try:
                as_dict = value.to_dict()
                if isinstance(as_dict, dict):
                    for item in as_dict.values():
                        if isinstance(item, (list, tuple)):
                            for entry in item:
                                if isinstance(entry, dict):
                                    extracted = _normalize_date(entry.get("date"))
                                    if extracted is not None:
                                        dates.append(extracted)
            except Exception:
                pass

    if hasattr(asset, "calendar") and isinstance(asset.calendar, dict):
        entries = asset.calendar.get("Earnings Date")
        if isinstance(entries, (list, tuple)):
            for value in entries:
                extracted = _normalize_date(value)
                if extracted is not None:
                    dates.append(extracted)
        elif entries is not None:
            extracted = _normalize_date(entries)
            if extracted is not None:
                dates.append(extracted)

    try:
        if hasattr(asset, "earnings_dates") and isinstance(asset.earnings_dates, (list, tuple)):
            for value in asset.earnings_dates:
                extracted = _normalize_date(value)
                if extracted is not None:
                    dates.append(extracted)
    except (KeyError, Exception):
        # yfinance may fail to get earnings_dates for some tickers
        pass

    unique_dates: list[date] = []
    seen: set[date] = set()
    for entry in dates:
        if entry not in seen:
            seen.add(entry)
            unique_dates.append(entry)
    return sorted(unique_dates)


def _extract_current_price(info: dict[str, Any]) -> float | None:
    for key in (
        "currentPrice",
        "regularMarketPrice",
        "price",
        "ask",
        "bid",
        "previousClose",
        "regularMarketPreviousClose",
    ):
        value = _to_float(info.get(key))
        if value is not None:
            return value
    return None


def _estimate_suggested_exit_price(
    current_price: float | None,
    *,
    avg_next_day_return: float | None,
    positive_next_day_rate: float | None,
    momentum: float | None,
    volatility: float | None = None,
    earnings_reaction_volatility: float | None = None,
    market_cap: float | None = None,
) -> float | None:
    """Estima precio de salida basado en datos históricos reales, no genéricos.
    
    Usa la volatilidad REAL post-earnings para ajustar el target, no un rango fijo.
    Si el stock típicamente se mueve ±1%, no genera targets de +20%.
    """
    if current_price is None or current_price <= 0:
        if market_cap is not None and market_cap > 0:
            current_price = max(1.0, market_cap / 100_000_000.0)
        else:
            return None

    # Usar volatilidad post-earnings real si está disponible
    real_volatility = earnings_reaction_volatility or volatility or 0.02
    
    # Calcular el target basado en retornos históricos reales
    tail = 0.0
    if avg_next_day_return is not None:
        tail += max(0.0, avg_next_day_return)
    if positive_next_day_rate is not None:
        tail += max(0.0, positive_next_day_rate) * 0.10
    if momentum is not None:
        tail += max(0.0, momentum) * 0.50

    # Limitar el target al rango histórico real
    # Si volatilidad es 1%, no proponer target de 20%
    # Si volatilidad es 15%, proponer targets más agresivos
    max_realistic_return = min(0.25, max(0.05, real_volatility * 1.5))
    tail = min(max_realistic_return, max(0.01, tail))
    
    # Base multiple conservadora + ajuste por datos históricos
    target_multiple = 1.05 + tail  # Started from 1.05 instead of 1.08 for conservatism
    target_multiple = min(1.25, target_multiple)  # Cap at 25% gain to avoid excessive optimism
    
    return round(current_price * target_multiple, 2)


def _estimate_suggested_entry_price(
    current_price: float | None,
    *,
    volatility: float | None,
    momentum: float | None,
    eps_beat_rate: float | None,
    revenue_beat_rate: float | None,
    market_cap: float | None = None,
) -> float | None:
    """Calcula un precio de entrada estratégico para trading alrededor de earnings.
    
    Entry price es un descuento agresivo del precio actual para evitar sobrevaloración.
    El objetivo es "raspar un poco el precio" para comprar con margen de seguridad.
    """
    if current_price is None or current_price <= 0:
        if market_cap is not None and market_cap > 0:
            current_price = max(1.0, market_cap / 100_000_000.0)
        else:
            return None

    # Descuento base más agresivo para evitar sobrevaloración
    discount = 0.10  # 10% descuento base (era 5%)
    
    # Aumentar descuento si hay volatilidad (permite entrar más barato)
    if volatility is not None:
        discount += min(0.20, volatility * 0.8)  # Más sensible a volatilidad
    
    # Momentum negativo = mejor oportunidad de entrar más barato
    if momentum is not None and momentum < 0:
        discount += min(0.15, abs(momentum) * 0.8)
    
    # Si beats muy altos, podemos ser un poco menos agresivos pero seguir bajo precio actual
    if eps_beat_rate is not None and eps_beat_rate > 0.8:
        discount -= 0.03
    if revenue_beat_rate is not None and revenue_beat_rate > 0.8:
        discount -= 0.03

    # Descuento más agresivo: mínimo 5%, máximo 35% (era 2%-25%)
    discount = max(0.05, min(0.35, discount))
    
    entry_price = current_price * (1.0 - discount)
    return round(entry_price, 2)


def _compute_surprise_statistics(
    actual_values: Sequence[float | None],
    expected_values: Sequence[float | None],
) -> dict[str, float | None]:
    """Calcula estadísticas completas de surprises: promedio, mediana, magnitud.
    
    Returns:
        Dict con keys: avg_surprise, median_surprise, max_surprise, min_surprise, std_surprise
    """
    # Use enhanced function for consistency
    enhanced_stats = _compute_enhanced_surprise_stats(actual_values, expected_values)
    
    # Map enhanced stats to original format for backward compatibility
    return {
        "avg_surprise": enhanced_stats.get("avg"),
        "median_surprise": enhanced_stats.get("median"),
        "max_surprise": enhanced_stats.get("max") or max([s for s in _calculate_surprise_series(actual_values, expected_values)]) if actual_values and expected_values else None,
        "min_surprise": min([s for s in _calculate_surprise_series(actual_values, expected_values)]) if actual_values and expected_values else None,
        "std_surprise": enhanced_stats.get("std"),
    }


def _compute_beats_vs_misses(
    actual_values: Sequence[float | None],
    expected_values: Sequence[float | None],
) -> dict[str, int]:
    """Cuenta beats y misses específicamente.
    
    Returns:
        Dict con keys: num_beats, num_misses, total_comparisons
    """
    beats = 0
    misses = 0
    for actual, expected in zip(actual_values, expected_values):
        if actual is None or expected is None or expected == 0:
            continue
        if actual > expected:
            beats += 1
        else:
            misses += 1
    
    return {
        "num_beats": beats,
        "num_misses": misses,
        "total_comparisons": beats + misses,
    }


def _classify_expectation_difficulty(
    historical_growth: float | None,
    current_estimate_growth: float | None,
) -> str:
    """Clasifica si la expectativa actual es fácil, normal o difícil de alcanzar.
    
    Compara el histórico de crecimiento (promedio) con la expectativa actual.
    
    Returns:
        'LOW' (fácil), 'NORMAL', 'HIGH' (difícil), o 'INSUFFICIENT_DATA'
    """
    if historical_growth is None or current_estimate_growth is None:
        return "INSUFFICIENT_DATA"
    
    # Comparar: si estimate > histórico, es más exigente
    diff = current_estimate_growth - historical_growth
    
    # Si la expectativa es significativamente mayor que el histórico
    if diff > 0.05:  # +5pp más de lo normal
        return "HIGH"
    # Si la expectativa es similar a histórico
    elif diff >= -0.05:  # -5pp o mejor
        return "NORMAL"
    # Si la expectativa es significativamente menor
    else:
        return "LOW"


def _collect_earnings_surprises(asset: Any, ticker: str | None = None) -> tuple[list[float], list[float], list[float], list[float]]:
    """Colecta datos de earnings surprises desde yfinance con fallback a SEC EDGAR."""
    eps_actual: list[float] = []
    eps_expected: list[float] = []
    rev_actual: list[float] = []
    rev_expected: list[float] = []

    history = getattr(asset, "earnings_history", None)
    if isinstance(history, pd.DataFrame):
        rows = history.to_dict(orient="records")
    elif isinstance(history, (list, tuple)):
        rows = list(history)
    else:
        rows = []

    for row in rows:
        if not isinstance(row, dict):
            continue
        actual_eps = _to_float(row.get("epsActual"))
        expected_eps = _to_float(row.get("epsEstimate"))
        actual_rev = _to_float(row.get("revenueActual"))
        expected_rev = _to_float(row.get("revenueEstimate"))
        if actual_eps is not None:
            eps_actual.append(actual_eps)
        if expected_eps is not None:
            eps_expected.append(expected_eps)
        if actual_rev is not None:
            rev_actual.append(actual_rev)
        if expected_rev is not None:
            rev_expected.append(expected_rev)

    if not eps_actual and hasattr(asset, "quarterly_earnings"):
        q = asset.quarterly_earnings
        if isinstance(q, pd.DataFrame):
            q = q.to_dict(orient="records")
        for row in q or []:
            if not isinstance(row, dict):
                continue
            actual_eps = _to_float(row.get("reportedEPS"))
            expected_eps = _to_float(row.get("estimatedEPS"))
            actual_rev = _to_float(row.get("reportedRevenue"))
            expected_rev = _to_float(row.get("estimatedRevenue"))
            if actual_eps is not None:
                eps_actual.append(actual_eps)
            if expected_eps is not None:
                eps_expected.append(expected_eps)
            if actual_rev is not None:
                rev_actual.append(actual_rev)
            if expected_rev is not None:
                rev_expected.append(expected_rev)

    # Fallback a SEC EDGAR si no hay datos de revenue desde yfinance
    if not rev_actual and ticker:
        try:
            from investmentops.sec_earnings_extraction import fetch_historical_earnings_from_sec
            sec_earnings = fetch_historical_earnings_from_sec(str(ticker), limit=8)
            
            if sec_earnings:
                # Procesar filings SEC para obtener comparativas de revenue (actual período vs anterior)
                prev_revenue = None
                for filing in sec_earnings:
                    current_revenue = filing.get('revenue')
                    if current_revenue is not None:
                        # Si tenemos ambos, calcular "surprise" como cambio porcentual
                        if prev_revenue is not None and prev_revenue > 0:
                            # Usar el cambio como proxy de expectativa vs actual
                            # (de forma heurística: asumimos que el cambio reportado fue "expected")
                            rev_actual.append(current_revenue)
                            rev_expected.append(prev_revenue)
                        prev_revenue = current_revenue
        except Exception:
            # Si SEC EDGAR falla, seguir sin esos datos
            pass

    return eps_actual, eps_expected, rev_actual, rev_expected


def _calculate_surprise_series(actual: list[float], expected: list[float]) -> list[float]:
    """Calcula la serie de surprises porcentuales."""
    surprises = []
    for act, exp in zip(actual, expected):
        if act is not None and exp is not None and exp != 0:
            surprises.append((act / exp) - 1.0)
    return surprises


def _calculate_beat_streak(surprises: list[float], periods: int) -> int:
    """Calcula el número de beats consecutivos en los últimos N períodos."""
    if not surprises or len(surprises) < periods:
        return 0
    
    recent_surprises = surprises[-periods:]  # Last N periods
    streak = 0
    for surprise in reversed(recent_surprises):  # Check from most recent backwards
        if surprise > 0:
            streak += 1
        else:
            break
    return streak


def _calculate_trend(surprises: list[float], periods: int) -> float | None:
    """Calcula la tendencia (pendiente) de surprises en los últimos N períodos."""
    if not surprises or len(surprises) < periods:
        return None
    
    recent_surprises = surprises[-periods:]
    # Simple linear regression to get trend
    import numpy as np
    x = np.arange(len(recent_surprises))
    y = np.array(recent_surprises)
    
    try:
        # Calculate slope using least squares
        slope = np.polyfit(x, y, 1)[0]
        return float(slope)
    except:
        return None


def _extract_current_estimates(asset: Any) -> dict[str, float | None]:
    """Extrae estimaciones actuales del calendar de Yahoo Finance."""
    estimates = {}
    
    calendar = getattr(asset, "calendar", None)
    if isinstance(calendar, dict):
        estimates["eps_estimate"] = _to_float(calendar.get("Earnings Average"))
        estimates["eps_estimate_high"] = _to_float(calendar.get("Earnings High"))
        estimates["eps_estimate_low"] = _to_float(calendar.get("Earnings Low"))
        estimates["revenue_estimate"] = _to_float(calendar.get("Revenue Average"))
        estimates["revenue_estimate_high"] = _to_float(calendar.get("Revenue High"))
        estimates["revenue_estimate_low"] = _to_float(calendar.get("Revenue Low"))
    
    return estimates


def _calculate_overall_confidence(
    num_earnings_obs: int | None,
    eps_beat_confidence: float | None,
    revenue_beat_confidence: float | None,
    has_eps_estimates: bool,
    has_revenue_estimates: bool,
    has_post_earnings_data: bool,
) -> float:
    """Calcula confianza general del análisis basada en disponibilidad de datos."""
    confidence_score = 0.0
    max_score = 5.0  # Maximum possible score
    
    # 1. Number of earnings observations (most important)
    if num_earnings_obs is not None:
        if num_earnings_obs >= 12:
            confidence_score += 1.0
        elif num_earnings_obs >= 8:
            confidence_score += 0.8
        elif num_earnings_obs >= 4:
            confidence_score += 0.5
        elif num_earnings_obs >= 2:
            confidence_score += 0.2
        elif num_earnings_obs >= 2:
            confidence_score += 0.2
    
    # 2. EPS beat confidence
    if eps_beat_confidence is not None:
        confidence_score += eps_beat_confidence * 0.5
    
    # 3. Revenue beat confidence
    if revenue_beat_confidence is not None:
        confidence_score += revenue_beat_confidence * 0.3
    
    # 4. Current estimates availability
    if has_eps_estimates:
        confidence_score += 0.5
    if has_revenue_estimates:
        confidence_score += 0.3
    
    # 5. Post-earnings reaction data
    if has_post_earnings_data:
        confidence_score += 0.5
    
    return min(1.0, confidence_score / max_score)


def _estimate_beat_probability(
    *,
    eps_beat_rate: float | None,
    revenue_beat_rate: float | None,
    avg_eps_surprise: float | None,
    avg_revenue_surprise: float | None,
    expectation_difficulty: str | None,
) -> float | None:
    """Calcula una probabilidad proxy de superar objetivos.

    Se usa principalmente para ordenar el screener por los candidatos más
    cercanos a su filing y con mayor historial de beats, sin depender de
    un dato de guidance real de SEC.
    """
    eps_component = 0.5 if eps_beat_rate is None else float(eps_beat_rate)
    revenue_component = 0.5 if revenue_beat_rate is None else float(revenue_beat_rate)
    surprise_component = 0.0
    if avg_eps_surprise is not None:
        surprise_component += max(0.0, float(avg_eps_surprise))
    if avg_revenue_surprise is not None:
        surprise_component += max(0.0, float(avg_revenue_surprise))
    surprise_component = min(0.25, surprise_component)

    difficulty_bias = 0.0
    if expectation_difficulty == "HIGH":
        difficulty_bias = -0.08
    elif expectation_difficulty == "LOW":
        difficulty_bias = 0.06
    elif expectation_difficulty == "NORMAL":
        difficulty_bias = 0.0

    probability = (0.6 * eps_component + 0.4 * revenue_component) + surprise_component + difficulty_bias
    probability = max(0.0, min(1.0, probability))
    return probability if (eps_beat_rate is not None or revenue_beat_rate is not None) else None


def _compute_beat_confidence(num_beats: int, num_misses: int) -> float:
    """Calcula un score de confianza basado en el tamaño de muestra.
    
    Returns a value between 0 and 1 indicating confidence in the beat rate:
    - < 5 observations: very low confidence (0.1-0.3)
    - 5-9 observations: low confidence (0.3-0.5)
    - 10-19 observations: medium confidence (0.5-0.7)
    - 20+ observations: high confidence (0.7-1.0)
    """
    total = num_beats + num_misses
    if total == 0:
        return 0.0
    if total < 5:
        return 0.2 + (total / 5) * 0.1  # 0.2-0.3
    elif total < 10:
        return 0.3 + ((total - 5) / 5) * 0.2  # 0.3-0.5
    elif total < 20:
        return 0.5 + ((total - 10) / 10) * 0.2  # 0.5-0.7
    else:
        return min(1.0, 0.7 + ((total - 20) / 20) * 0.3)  # 0.7-1.0


def _compute_enhanced_surprise_stats(actual: list[float], expected: list[float]) -> dict[str, float | None]:
    """Calcula estadísticas mejoradas de surprises."""
    surprises = []
    for act, exp in zip(actual, expected):
        if act is not None and exp is not None and exp != 0:
            surprises.append((act / exp) - 1.0)
    
    if not surprises:
        return {
            "avg": None,
            "median": None,
            "std": None,
            "last": None,
            "max": None,
            "count": 0
        }
    
    import math
    cleaned = [float(s) for s in surprises if math.isfinite(s)]
    if not cleaned:
        return {
            "avg": None,
            "median": None, 
            "std": None,
            "last": None,
            "max": None,
            "count": 0
        }
    
    sorted_surprises = sorted(cleaned)
    return {
        "avg": mean(cleaned),
        "median": sorted_surprises[len(sorted_surprises) // 2],
        "std": pstdev(cleaned) if len(cleaned) >= 2 else None,
        "last": cleaned[-1] if cleaned else None,
        "max": max(cleaned) if cleaned else None,
        "count": len(cleaned)
    }


def _compute_enhanced_post_earnings_metrics(
    history: pd.DataFrame,
    earnings_dates: Sequence[date] | None = None,
) -> dict[str, float | None]:
    """Calcula reacciones posteriores usando fechas reales de earnings.

    Si no se proporcionan fechas, conserva el cálculo diario genérico para
    compatibilidad con consumidores que solo tienen una serie de precios.
    """
    if history is None or history.empty:
        return {}
    
    closes = pd.to_numeric(history["Close"], errors="coerce").dropna()
    if len(closes) < 6:  # Need at least 6 days for 5-day returns
        return {}
    
    if earnings_dates:
        index_dates = pd.DatetimeIndex(history.index)
        if index_dates.tz is not None:
            index_dates = index_dates.tz_localize(None)
        index_dates = index_dates.normalize()
        event_indices = [
            next(
                (index for index, session_date in enumerate(index_dates) if session_date.date() >= event_date),
                None,
            )
            for event_date in earnings_dates
        ]
        event_indices = [index for index in event_indices if index is not None]

        def event_returns(horizon: int) -> pd.Series:
            values = [
                (closes.iloc[index + horizon] / closes.iloc[index]) - 1.0
                for index in event_indices
                if closes.iloc[index] != 0 and index + horizon < len(closes)
            ]
            return pd.Series(values, dtype="float64")

        returns_1d = event_returns(1)
        returns_2d = event_returns(2)
        returns_3d = event_returns(3)
        returns_5d = event_returns(5)
    else:
        returns_1d = closes.pct_change().dropna()
        returns_2d = closes.pct_change(2).dropna()
        returns_3d = closes.pct_change(3).dropna()
        returns_5d = closes.pct_change(5).dropna()
    
    metrics = {}
    
    # 1-day return metrics
    if len(returns_1d) > 0:
        metrics["avg_1d"] = float(returns_1d.mean())
        metrics["median_1d"] = float(returns_1d.median())
        metrics["best_1d"] = float(returns_1d.max())
        metrics["worst_1d"] = float(returns_1d.min())
        metrics["std_1d"] = float(returns_1d.std()) if len(returns_1d) >= 2 else None
        metrics["positive_rate"] = float((returns_1d > 0).sum() / len(returns_1d))
        
        # Separate positive and negative returns
        positive_returns = returns_1d[returns_1d > 0]
        negative_returns = returns_1d[returns_1d < 0]
        
        metrics["avg_positive_magnitude"] = float(positive_returns.mean()) if len(positive_returns) > 0 else None
        metrics["avg_negative_magnitude"] = float(abs(negative_returns.mean())) if len(negative_returns) > 0 else None
    
    # Multi-day return metrics
    if len(returns_2d) > 0:
        metrics["avg_2d"] = float(returns_2d.mean())
    if len(returns_3d) > 0:
        metrics["avg_3d"] = float(returns_3d.mean())
    if len(returns_5d) > 0:
        metrics["avg_5d"] = float(returns_5d.mean())
    
    # Volatility of reactions (using std of 1-day returns as proxy)
    if "std_1d" in metrics and metrics["std_1d"] is not None:
        metrics["reaction_volatility"] = metrics["std_1d"]
    
    return metrics


def _compute_surprise_reaction_correlation(
    eps_surprises: list[float],
    revenue_surprises: list[float], 
    post_earnings_returns: list[float]
) -> float | None:
    """Calcula correlación entre surprises y reacciones post-earnings."""
    import numpy as np
    
    # Need aligned data points
    min_len = min(len(eps_surprises), len(revenue_surprises), len(post_earnings_returns))
    if min_len < 3:  # Need at least 3 data points for meaningful correlation
        return None
    
    eps_aligned = eps_surprises[-min_len:]
    rev_aligned = revenue_surprises[-min_len:]
    returns_aligned = post_earnings_returns[-min_len:]
    
    # Calculate combined surprise (weighted average of EPS and revenue surprises)
    combined_surprises = []
    for eps, rev in zip(eps_aligned, rev_aligned):
        if eps is not None and rev is not None:
            combined_surprises.append(0.6 * eps + 0.4 * rev)  # Weight towards EPS
        elif eps is not None:
            combined_surprises.append(eps)
        elif rev is not None:
            combined_surprises.append(rev)
    
    if len(combined_surprises) < 3 or len(returns_aligned) < 3:
        return None
    
    try:
        correlation = np.corrcoef(combined_surprises, returns_aligned)[0, 1]
        return float(correlation) if not math.isnan(correlation) else None
    except:
        return None


def _compute_post_earnings_return_vectors(history: pd.DataFrame) -> tuple[list[float], float | None]:
    if history is None or history.empty:
        return [], None

    closes = pd.to_numeric(history["Close"], errors="coerce").dropna().tolist()
    if len(closes) < 2:
        return [], None

    returns = []
    for index in range(len(closes) - 1):
        previous = closes[index]
        current = closes[index + 1]
        if previous == 0:
            continue
        returns.append((current / previous) - 1.0)
    if not returns:
        return [], None
    return returns, calculate_positive_return_rate(returns)


def _growth_from_financials(asset: Any) -> tuple[float | None, float | None]:
    revenue_growth = None
    eps_growth = None

    for frame_name in ("quarterly_financials", "financials", "quarterly_income_stmt"):
        frame = getattr(asset, frame_name, None)
        if frame is None:
            continue
        if isinstance(frame, pd.DataFrame):
            df = frame.copy()
        else:
            try:
                df = pd.DataFrame(frame)
            except Exception:
                df = None
        if df is None or df.empty:
            continue

        revenue_series = []
        eps_series = []
        for col in df.columns:
            revenue = _to_float(df[col].get("Total Revenue"))
            if revenue is None:
                revenue = _to_float(df[col].get("totalRevenue"))
            if revenue is not None:
                revenue_series.append(float(revenue))
            net_income = _to_float(df[col].get("Net Income"))
            if net_income is None:
                net_income = _to_float(df[col].get("netIncome"))
            if net_income is not None:
                eps_series.append(float(net_income))

        if len(revenue_series) >= 2:
            newest = revenue_series[0]
            previous = revenue_series[1] if len(revenue_series) > 1 else newest
            if previous and previous != 0:
                revenue_growth = (newest / previous) - 1.0
        if len(eps_series) >= 2:
            newest_eps = eps_series[0]
            previous_eps = eps_series[1] if len(eps_series) > 1 else newest_eps
            if previous_eps and previous_eps != 0:
                eps_growth = (newest_eps / previous_eps) - 1.0
        break

    return revenue_growth, eps_growth


@dataclass
class ScoreBreakdown:
    """Desglose transparente del score de earnings opportunity."""
    total_score: float
    components: dict[str, dict[str, float]]  # nombre -> {value, weight, contribution}
    missing_metrics: list[str]  # métricas que no estaban disponibles
    used_metrics: list[str]  # métricas que se usaron


def calculate_earnings_opportunity_score(
    *,
    days_to_earnings: int | None,
    eps_beat_rate: float | None,
    revenue_beat_rate: float | None,
    avg_next_day_return: float | None,
    positive_next_day_rate: float | None,
    revenue_growth: float | None,
    eps_growth: float | None,
    momentum: float | None,
    risk: float | None,
    # Enhanced parameters
    eps_beat_confidence: float | None = None,
    revenue_beat_confidence: float | None = None,
    avg_eps_surprise: float | None = None,
    avg_revenue_surprise: float | None = None,
    median_eps_surprise: float | None = None,
    median_revenue_surprise: float | None = None,
    median_next_day_return: float | None = None,
    next_day_return_std: float | None = None,
    earnings_reaction_volatility: float | None = None,
    surprise_to_reaction_correlation: float | None = None,
    num_earnings_observations: int | None = None,
    # Trend and consistency parameters
    eps_beat_streak_4: int | None = None,
    eps_beat_streak_8: int | None = None,
    eps_trend_4: float | None = None,
    eps_trend_8: float | None = None,
    revenue_trend_4: float | None = None,
    revenue_trend_8: float | None = None,
    # Current estimates
    current_eps_estimate: float | None = None,
    current_revenue_estimate: float | None = None,
    # NEW: Technical indicators for short-term trading
    rsi_14: float | None = None,
    rsi_signal: str | None = None,
    ema_9: float | None = None,
    ema_21: float | None = None,
    ema_signal: str | None = None,
    bollinger_upper: float | None = None,
    bollinger_lower: float | None = None,
    bollinger_position: str | None = None,
    rvol: float | None = None,
    rvol_signal: str | None = None,
    bid_ask_ratio: float | None = None,
    order_flow_signal: str | None = None,
    current_price: float | None = None,
    # NEW: Professional trading metrics
    short_interest: float | None = None,
    short_interest_signal: str | None = None,
    days_to_cover: float | None = None,
    put_call_ratio: float | None = None,
    put_call_signal: str | None = None,
    implied_volatility: float | None = None,
    iv_signal: str | None = None,
    sector_etf_correlation: float | None = None,
    sector_etf_ticker: str | None = None,
    sector_etf_momentum: float | None = None,
    # NEW: News sentiment analysis
    news_sentiment_score: float | None = None,
    news_sentiment_label: str | None = None,
    recent_news_count: int | None = None,
    recent_news_items: list[dict[str, Any]] | None = None,
    return_breakdown: bool = False,
) -> float | tuple[float, ScoreBreakdown]:
    """Puntúa la conveniencia de operar alrededor del próximo earnings para TRADING CORTO PLAZO.

    El score prioriza para trading de earnings en este orden:
    A. Indicadores técnicos actuales (RSI, EMA, Bollinger, RVOL, Order Flow) - ALTA PRIORIDAD
    B. Métricas profesionales de trading (Short Interest, Days to Cover, Put/Call Ratio, IV, Sector Correlation) - ALTA PRIORIDAD
    C. Probabilidad histórica de superar EPS/revenue estimates (ajustada por confianza)
    D. Tendencia de las sorpresas (no momentum de precio)
    E. Magnitud histórica de las sorpresas
    F. Reacción histórica posterior a earnings
    G. Crecimiento y aceleración del negocio
    H. Riesgo/volatilidad del evento
    I. Momentum actual (mínimo peso, no debe dominar)

    NO penaliza por métricas faltantes - calcula score solo con datos disponibles.
    Small/mid caps pueden alcanzar scores altos si sus datos lo justifican.
    """
    components: list[tuple[str, float, float]] = []  # (nombre, valor, peso)
    missing: list[str] = []
    used: list[str] = []
    
    def add_component(name: str, value: float, weight: float):
        components.append((name, value, weight))
        used.append(name)
    
    def mark_missing(name: str):
        missing.append(name)

    # A. Indicadores técnicos actuales (ALTA PRIORIDAD para trading corto plazo - 60% del score)
    # RSI: Oportunidad de entrada cuando está en sobreventa (RSI < 40)
    if rsi_14 is not None:
        if rsi_14 < 40:
            # Oversold = buena oportunidad de entrada
            rsi_score = min(1.0, (40 - rsi_14) / 30.0)  # 0-30 RSI range
            add_component("rsi_oversold", rsi_score, 0.15)
        elif rsi_14 > 70:
            # Overbought = mala oportunidad de entrada (pero buena para short)
            rsi_score = 0.0  # Penalizar fuertemente
            add_component("rsi_overbought", rsi_score, 0.15)
        else:
            # Neutral RSI = aceptable
            rsi_score = 0.5
            add_component("rsi_neutral", rsi_score, 0.10)
    else:
        mark_missing("rsi_14")

    # EMA Signal: Bullish cuando EMA 9 > EMA 21
    if ema_signal == "bullish":
        add_component("ema_bullish", 1.0, 0.12)
    elif ema_signal == "bearish":
        add_component("ema_bearish", 0.0, 0.12)
    else:
        add_component("ema_neutral", 0.5, 0.08)

    # Bollinger Position: Opportunity when near lower band (below_lower)
    if bollinger_position == "below_lower":
        add_component("bollinger_oversold", 1.0, 0.14)
    elif bollinger_position == "above_upper":
        add_component("bollinger_overbought", 0.0, 0.14)
    else:
        add_component("bollinger_neutral", 0.5, 0.10)

    # RVOL: High volume is good for trading liquidity
    if rvol_signal == "high":
        add_component("rvol_high", 1.0, 0.10)
    elif rvol_signal == "low":
        add_component("rvol_low", 0.0, 0.10)
    else:
        add_component("rvol_normal", 0.5, 0.08)

    # Order Flow: Strong buy signal is very positive
    if order_flow_signal == "strong_buy":
        add_component("order_flow_strong_buy", 1.0, 0.12)
    elif order_flow_signal == "buy":
        add_component("order_flow_buy", 0.8, 0.10)
    elif order_flow_signal == "sell":
        add_component("order_flow_sell", 0.2, 0.06)
    elif order_flow_signal == "strong_sell":
        add_component("order_flow_strong_sell", 0.0, 0.12)
    else:
        mark_missing("order_flow_signal")

    # B. Métricas profesionales de trading (ALTA PRIORIDAD para trading corto plazo - 20-25% del score)
    # Short Interest: High short interest = potential for short squeeze = positive
    if short_interest_signal == "high":
        add_component("short_interest_high", 1.0, 0.10)
    elif short_interest_signal == "elevated":
        add_component("short_interest_elevated", 0.8, 0.08)
    elif short_interest_signal == "normal":
        add_component("short_interest_normal", 0.5, 0.06)
    elif short_interest_signal == "low":
        add_component("short_interest_low", 0.3, 0.04)
    else:
        mark_missing("short_interest_signal")

    # Days to Cover: High days to cover = extends short squeeze = positive
    if days_to_cover is not None:
        if days_to_cover > 5:
            add_component("days_to_cover_high", 1.0, 0.08)
        elif days_to_cover > 3:
            add_component("days_to_cover_elevated", 0.8, 0.06)
        elif days_to_cover > 1:
            add_component("days_to_cover_normal", 0.5, 0.04)
        else:
            add_component("days_to_cover_low", 0.3, 0.03)
    else:
        mark_missing("days_to_cover")

    # Put/Call Ratio: Low ratio = bullish sentiment = positive
    if put_call_signal == "bullish":
        add_component("put_call_bullish", 1.0, 0.08)
    elif put_call_signal == "neutral":
        add_component("put_call_neutral", 0.5, 0.06)
    elif put_call_signal == "bearish":
        add_component("put_call_bearish", 0.2, 0.06)
    else:
        mark_missing("put_call_signal")

    # Implied Volatility: Moderate IV = good, very high IV = IV crush risk = negative
    if iv_signal == "high":
        add_component("iv_high", 0.3, 0.06)  # IV crush risk
    elif iv_signal == "normal":
        add_component("iv_normal", 0.7, 0.06)
    elif iv_signal == "low":
        add_component("iv_low", 0.5, 0.04)
    else:
        mark_missing("iv_signal")

    # Sector ETF Correlation: High correlation + positive momentum = positive
    if sector_etf_correlation is not None and sector_etf_momentum is not None:
        if abs(sector_etf_correlation) > 0.7:  # High correlation
            if sector_etf_momentum > 0:
                add_component("sector_correlation_positive", 1.0, 0.08)
            else:
                add_component("sector_correlation_negative", 0.2, 0.08)
        elif abs(sector_etf_correlation) > 0.4:  # Moderate correlation
            if sector_etf_momentum > 0:
                add_component("sector_correlation_moderate_positive", 0.7, 0.06)
            else:
                add_component("sector_correlation_moderate_negative", 0.4, 0.06)
        else:
            # Low correlation = neutral sector influence
            add_component("sector_correlation_low", 0.5, 0.04)
    else:
        mark_missing("sector_etf_correlation")

    # C. News Sentiment Analysis - PRIORIDAD MEDIA para trading (catalyst adicional - 8-10% del score)
    # Noticias muy positivas pueden ser catalysts poderosos para trading
    if news_sentiment_score is not None:
        if news_sentiment_label == "very_positive":
            # Noticias exageradamente positivas = catalyst muy fuerte
            add_component("news_very_positive", 1.0, 0.10)
        elif news_sentiment_label == "positive":
            # Noticias positivas = catalyst bueno
            add_component("news_positive", 0.8, 0.08)
        elif news_sentiment_label == "neutral":
            # Noticias neutrales = sin impacto
            add_component("news_neutral", 0.5, 0.04)
        elif news_sentiment_label == "negative":
            # Noticias negativas = catalyst negativo
            add_component("news_negative", 0.2, 0.04)
        elif news_sentiment_label == "very_negative":
            # Noticias muy negativas = catalyst muy negativo
            add_component("news_very_negative", 0.0, 0.10)
        else:
            mark_missing("news_sentiment_label")
    else:
        mark_missing("news_sentiment_score")

    # News count: More news = more attention/volume = positive for trading
    if recent_news_count is not None:
        if recent_news_count >= 5:
            add_component("news_count_high", 1.0, 0.03)
        elif recent_news_count >= 3:
            add_component("news_count_medium", 0.7, 0.02)
        elif recent_news_count >= 1:
            add_component("news_count_low", 0.5, 0.01)
        else:
            add_component("news_count_none", 0.3, 0.01)
    else:
        mark_missing("recent_news_count")

    # D. Probabilidad histórica de superar expectativas (ajustada por confianza) - PRIORIDAD MEDIA para trading (catalyst adicional, NO dominante - 10-12% del score)
    # NUEVO: Más estricto - requiere beats >= 70% para obtener puntos
    if eps_beat_rate is not None and eps_beat_confidence is not None:
        # Combine beat rate with confidence - 100% beat rate with low confidence gets penalized
        # NUEVO: Penalizar beats < 70%
        if eps_beat_rate >= 0.70:
            adjusted_eps_beat = eps_beat_rate * (0.5 + 0.5 * eps_beat_confidence)
            score_val = max(0.0, min(1.0, adjusted_eps_beat))
            add_component("eps_beat_rate", score_val, 0.08)
        else:
            # Penalizar si beats < 70%
            score_val = max(0.0, min(1.0, eps_beat_rate * 0.5))  # Reducir puntos a la mitad
            add_component("eps_beat_rate_low", score_val, 0.04)  # Peso reducido
    else:
        mark_missing("eps_beat_rate")

    if revenue_beat_rate is not None and revenue_beat_confidence is not None:
        # NUEVO: Penalizar beats < 70%
        if revenue_beat_rate >= 0.70:
            adjusted_rev_beat = revenue_beat_rate * (0.5 + 0.5 * revenue_beat_confidence)
            score_val = max(0.0, min(1.0, adjusted_rev_beat))
            add_component("revenue_beat_rate", score_val, 0.06)
        else:
            # Penalizar si beats < 70%
            score_val = max(0.0, min(1.0, revenue_beat_rate * 0.5))  # Reducir puntos a la mitad
            add_component("revenue_beat_rate_low", score_val, 0.03)  # Peso reducido
    else:
        mark_missing("revenue_beat_rate")

    # D. Tendencia de las sorpresas (no momentum de precio) - PRIORIDAD BAJA para trading (2-3% del score)
    if eps_trend_4 is not None:
        # Positive trend in surprises means company is improving
        trend_score = max(0.0, min(1.0, (eps_trend_4 + 0.02) / 0.10))
        add_component("eps_trend_4", trend_score, 0.03)
    else:
        mark_missing("eps_trend_4")

    if revenue_trend_4 is not None:
        trend_score = max(0.0, min(1.0, (revenue_trend_4 + 0.02) / 0.10))
        add_component("revenue_trend_4", trend_score, 0.02)
    else:
        mark_missing("revenue_trend_4")

    # Consistency streaks - PRIORIDAD BAJA (1-2% del score)
    if eps_beat_streak_4 is not None and eps_beat_streak_4 >= 2:
        streak_score = min(1.0, eps_beat_streak_4 / 4.0)
        add_component("eps_beat_streak_4", streak_score, 0.02)
    else:
        mark_missing("eps_beat_streak_4")

    # E. Magnitud de las sorpresas - PRIORIDAD BAJA para trading (2-3% del score)
    eps_surprise = median_eps_surprise if median_eps_surprise is not None else avg_eps_surprise
    rev_surprise = median_revenue_surprise if median_revenue_surprise is not None else avg_revenue_surprise

    if eps_surprise is not None:
        # Normalize surprises: -5% to +15% range mapped to 0-1
        normalized_eps = max(0.0, min(1.0, (eps_surprise + 0.05) / 0.20))
        add_component("eps_surprise", normalized_eps, 0.03)
    else:
        mark_missing("eps_surprise")

    if rev_surprise is not None:
        normalized_rev = max(0.0, min(1.0, (rev_surprise + 0.05) / 0.20))
        add_component("revenue_surprise", normalized_rev, 0.02)
    else:
        mark_missing("revenue_surprise")

    # F. Reacción histórica posterior a earnings - PRIORIDAD MEDIA para trading (catalyst adicional - 5-6% del score)
    # Priorizar Median Next Day sobre Avg Next Day para evitar inflación por outliers
    post_earnings = median_next_day_return if median_next_day_return is not None else avg_next_day_return
    if post_earnings is not None:
        # Adjust return by volatility - high volatility with good returns is less reliable
        volatility_penalty = 0.0
        if earnings_reaction_volatility is not None:
            # Penalize high volatility: if vol > 3%, reduce score
            if earnings_reaction_volatility > 0.03:
                volatility_penalty = min(0.3, (earnings_reaction_volatility - 0.03) * 5)

        normalized_return = max(0.0, min(1.0, (post_earnings + 0.08) / 0.16))
        adjusted_return = max(0.0, normalized_return - volatility_penalty)
        add_component("post_earnings_return", adjusted_return, 0.06)
    else:
        mark_missing("post_earnings_return")

    # Consistency of positive reactions (Positive Rate) - PRIORIDAD BAJA (2-3% del score)
    if positive_next_day_rate is not None:
        add_component("positive_next_day_rate", max(0.0, min(1.0, positive_next_day_rate)), 0.03)
    else:
        mark_missing("positive_next_day_rate")

    # Sample size confidence (Obs) - reducir score si pocas observaciones
    # NUEVO: Más estricto - requiere >= 8 obs para buena confianza - PRIORIDAD BAJA (2% del score)
    if num_earnings_observations is not None:
        # Penalize small sample sizes: < 8 obs = very low confidence
        if num_earnings_observations < 4:
            sample_confidence = 0.2  # Muy baja confianza (antes: 0.3)
        elif num_earnings_observations < 8:
            sample_confidence = 0.4  # Baja confianza (antes: 0.5)
        elif num_earnings_observations < 12:
            sample_confidence = 0.7  # Media confianza
        else:
            sample_confidence = 1.0  # Alta confianza
        add_component("sample_size_confidence", sample_confidence, 0.02)  # Peso reducido (antes: 0.08)
    else:
        mark_missing("sample_size_confidence")

    # Correlation surprise-reacción (bonus por evidencia de causalidad) - PRIORIDAD MUY BAJA (1% del score)
    if surprise_to_reaction_correlation is not None and surprise_to_reaction_correlation > 0.3:
        # Positive correlation gets bonus up to 0.15
        correlation_bonus = min(0.15, (surprise_to_reaction_correlation - 0.3) * 0.3)
        add_component("surprise_reaction_correlation", correlation_bonus, 0.01)
    else:
        mark_missing("surprise_reaction_correlation")

    # G. Crecimiento y aceleración del negocio - PRIORIDAD BAJA para trading (contexto secundario - 3-4% del score)
    # NUEVO: Más estricto - requiere growth >= 10% para obtener puntos
    if revenue_growth is not None:
        if revenue_growth >= 0.10:  # >= 10%
            normalized_rev_growth = max(0.0, min(1.0, (revenue_growth + 0.10) / 0.30))
            add_component("revenue_growth", normalized_rev_growth, 0.03)  # Peso reducido (antes: 0.08)
        else:
            # Penalizar si growth < 10%
            normalized_rev_growth = max(0.0, min(1.0, revenue_growth * 0.5))
            add_component("revenue_growth_low", normalized_rev_growth, 0.02)  # Peso reducido
    else:
        mark_missing("revenue_growth")

    if eps_growth is not None:
        if eps_growth >= 0.10:  # >= 10%
            normalized_eps_growth = max(0.0, min(1.0, (eps_growth + 0.10) / 0.30))
            add_component("eps_growth", normalized_eps_growth, 0.02)  # Peso reducido (antes: 0.07)
        else:
            # Penalizar si growth < 10%
            normalized_eps_growth = max(0.0, min(1.0, eps_growth * 0.5))
            add_component("eps_growth_low", normalized_eps_growth, 0.01)  # Peso reducido
    else:
        mark_missing("eps_growth")

    # H. Riesgo/volatilidad del evento - PRIORIDAD BAJA (aplicado como penalización al final)
    if risk is not None:
        # Higher risk reduces score (but not eliminate opportunity)
        risk_component = max(0.0, min(1.0, risk))
        # This is applied as a penalty at the end, not as a component
    else:
        mark_missing("risk")

    # I. Momentum actual - PRIORIDAD MEDIA para trading (5-8% del score)
    # Momentum actual es importante para trading - indica la dirección del movimiento
    if momentum is not None:
        normalized_momentum = max(0.0, min(1.0, (momentum + 0.05) / 0.10))
        add_component("momentum", normalized_momentum, 0.06)
    else:
        mark_missing("momentum")

    # Proximidad del earnings (logístico, no predictivo) - PRIORIDAD BAJA (2% del score)
    if days_to_earnings is not None and days_to_earnings <= 30:
        prox = max(0.0, min(1.0, (30 - days_to_earnings) / 30.0))
        add_component("days_to_earnings", prox, 0.02)
    else:
        mark_missing("days_to_earnings")

    if not components:
        return (0.0, ScoreBreakdown(0.0, {}, missing, [])) if return_breakdown else 0.0

    # Require minimum evidence for meaningful score
    has_earnings_evidence = any(
        metric is not None
        for metric in (eps_beat_rate, revenue_beat_rate, post_earnings, positive_next_day_rate)
    )
    if not has_earnings_evidence:
        return (0.0, ScoreBreakdown(0.0, {}, missing, [])) if return_breakdown else 0.0

    # Calculate weighted score - renormalize weights based on available components
    total_weight = sum(weight for _, _, weight in components)
    weighted_sum = sum(value * weight for _, value, weight in components)
    base = weighted_sum / total_weight * 100.0

    # Apply risk penalty at the end
    if risk is not None:
        risk_component = max(0.0, min(1.0, risk))
        base -= 10.0 * risk_component  # Reduced from 15% to 10% penalty
    
    final_score = max(0.0, min(100.0, base))
    
    if return_breakdown:
        # Build breakdown structure
        components_dict = {}
        for name, value, weight in components:
            contribution = value * weight / total_weight * 100.0
            components_dict[name] = {
                "value": round(value, 3),
                "weight": round(weight, 3),
                "contribution": round(contribution, 2)
            }
        
        breakdown = ScoreBreakdown(
            total_score=round(final_score, 1),
            components=components_dict,
            missing_metrics=missing,
            used_metrics=used
        )
        return final_score, breakdown
    
    return final_score


def classify_earnings_opportunity(score: float) -> str:
    """Clasifica la oportunidad de earnings con umbrales más estrictos."""
    if score >= 85:
        return "STRONG_OPPORTUNITY"  # Solo scores excepcionales (antes: 80)
    if score >= 70:
        return "OPPORTUNITY"  # Alto pero no excepcional (antes: 65)
    if score >= 50:
        return "WATCH"  # Potencial pero requiere más análisis (antes: 45)
    return "LOW_OPPORTUNITY"  # No recomendable para trading


def analyze_ticker_earnings_opportunity(
    ticker: str,
    *,
    reference_date: date | None = None,
) -> EarningsOpportunityCandidate | None:
    if not ticker or not str(ticker).strip():
        return None
    normalized = str(ticker).strip().upper()
    try:
        asset = yf.Ticker(normalized)
        info = getattr(asset, "info", None) or {}
        if not info and not hasattr(asset, "history"):
            return None
    except Exception:
        return None

    company_name = str(info.get("shortName") or info.get("longName") or normalized)
    sector = info.get("sector") or ""
    market_cap = _to_float(info.get("marketCap"))
    current_price = _extract_current_price(info)
    if current_price is None:
        history = getattr(asset, "history", None)
        if callable(history):
            try:
                history = history(period="5d", interval="1d")
            except Exception:
                history = None
        if isinstance(history, pd.DataFrame) and not history.empty:
            closes = pd.to_numeric(history["Close"], errors="coerce").dropna()
            if not closes.empty:
                current_price = float(closes.iloc[-1])
    
    # Fallback: si yfinance no tiene datos básicos, intentar con FMP
    if not company_name or company_name == normalized or not sector or market_cap is None or current_price is None:
        try:
            from investmentops.core.orchestrator import _fetch_fmp_basic_data
            fmp_data = _fetch_fmp_basic_data(normalized)
            if fmp_data:
                if not company_name or company_name == normalized:
                    company_name = fmp_data.get("company_name") or company_name
                if not sector:
                    sector = fmp_data.get("sector") or sector
                if market_cap is None:
                    market_cap = _to_float(fmp_data.get("market_cap"))
                if current_price is None:
                    current_price = _to_float(fmp_data.get("current_price"))
        except Exception:
            pass

    # NEW: Enhanced fallback using 3 providers (FMP -> yfinance -> Alpha Vantage)
    # Try to get analyst ratings and target prices from FMP first
    analyst_ratings = None
    target_price = None
    try:
        from investmentops.core.orchestrator import _fetch_analyst_ratings
        analyst_ratings = _fetch_analyst_ratings(normalized)
        if analyst_ratings:
            target_price = analyst_ratings.get("target_mean_price")
    except Exception:
        pass

    # Try to get earnings calendar/history from FMP for better data
    earnings_dates_fmp = None
    try:
        from investmentops.data_providers.fmp_screener import FMPScreener
        fmp_screener = FMPScreener()
        earnings_fmp = fmp_screener.get_earnings_calendar(normalized)
        if earnings_fmp:
            earnings_dates_fmp = earnings_fmp
    except Exception:
        pass

    earnings_dates = _extract_earnings_dates(asset)
    if not earnings_dates:
        return None

    reference = reference_date or datetime.now(timezone.utc).date()
    # For trading, we only want companies with upcoming earnings (not past ones)
    upcoming = [entry for entry in earnings_dates if entry >= reference]
    if not upcoming:
        return None  # Skip companies with no upcoming earnings
    
    # Prioritize earnings within the next 30 days for trading relevance
    near_future = [entry for entry in upcoming if (entry - reference).days <= 30]
    earnings_date = min(near_future) if near_future else min(upcoming)
    days_to_earnings = calculate_earnings_proximity(earnings_date, reference)

    eps_actual, eps_expected, rev_actual, rev_expected = _collect_earnings_surprises(asset, ticker=normalized)
    eps_beat_rate = calculate_eps_beat_rate(eps_actual, eps_expected)
    revenue_beat_rate = calculate_revenue_beat_rate(rev_actual, rev_expected)

    # Calcular estadísticas detalladas de surprises con funciones mejoradas
    eps_surprise_stats = _compute_enhanced_surprise_stats(eps_actual, eps_expected)
    revenue_surprise_stats = _compute_enhanced_surprise_stats(rev_actual, rev_expected)
    
    eps_beats_misses = _compute_beats_vs_misses(eps_actual, eps_expected)
    revenue_beats_misses = _compute_beats_vs_misses(rev_actual, rev_expected)

    avg_eps_surprise = eps_surprise_stats.get("avg")
    median_eps_surprise = eps_surprise_stats.get("median")
    max_eps_surprise = eps_surprise_stats.get("max")  # Will be calculated from enhanced stats
    last_eps_surprise = eps_surprise_stats.get("last")
    eps_surprise_std = eps_surprise_stats.get("std")
    num_earnings_observations = eps_surprise_stats.get("count")
    
    avg_revenue_surprise = revenue_surprise_stats.get("avg")
    median_revenue_surprise = revenue_surprise_stats.get("median")
    max_revenue_surprise = revenue_surprise_stats.get("max")  # Will be calculated from enhanced stats
    last_revenue_surprise = revenue_surprise_stats.get("last")
    revenue_surprise_std = revenue_surprise_stats.get("std")
    
    # Calculate confidence scores based on sample size
    eps_beat_confidence = _compute_beat_confidence(
        eps_beats_misses.get("num_beats", 0), 
        eps_beats_misses.get("num_misses", 0)
    ) if eps_beats_misses else None
    
    revenue_beat_confidence = _compute_beat_confidence(
        revenue_beats_misses.get("num_beats", 0),
        revenue_beats_misses.get("num_misses", 0)
    ) if revenue_beats_misses else None
    
    # Calculate max surprises manually if not in enhanced stats
    if max_eps_surprise is None and avg_eps_surprise is not None:
        max_eps_surprise = max([s for s in _calculate_surprise_series(eps_actual, eps_expected)]) if eps_actual and eps_expected else None
    if max_revenue_surprise is None and avg_revenue_surprise is not None:
        max_revenue_surprise = max([s for s in _calculate_surprise_series(rev_actual, rev_expected)]) if rev_actual and rev_expected else None

    history = getattr(asset, "history", None)
    if callable(history):
        try:
            history = history(period="1y", interval="1d")
        except Exception:
            history = None

    # NEW: Calculate technical indicators for short-term trading
    rsi_14 = None
    rsi_signal = None
    ema_9 = None
    ema_21 = None
    ema_signal = None
    bollinger_upper = None
    bollinger_lower = None
    bollinger_position = None
    rvol = None
    rvol_signal = None
    bid_ask_ratio = None
    order_flow_signal = None

    # Try to get RSI from Alpha Vantage first (more reliable), fallback to yfinance calculation
    rsi_from_av = None
    try:
        from investmentops.config import load_config
        cfg = load_config()
        av_api_key = cfg.get("data_providers", {}).get("alpha_vantage", {}).get("api_key", "")
        if av_api_key:
            import requests
            url = f"https://www.alphavantage.co/query?function=RSI&symbol={normalized}&interval=daily&time_period=14&series_type=close&apikey={av_api_key}"
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if "Technical Analysis: RSI" in data:
                    rsi_data = data["Technical Analysis: RSI"]
                    # Get the most recent RSI value
                    latest_date = list(rsi_data.keys())[0]
                    rsi_from_av = float(rsi_data[latest_date].get("RSI", 0))
                    if rsi_from_av:
                        rsi_14 = rsi_from_av
                        rsi_signal = _interpret_rsi(rsi_14)
    except Exception:
        pass  # Alpha Vantage RSI failed, fallback to yfinance calculation

    # If Alpha Vantage RSI failed, calculate from yfinance data
    if rsi_14 is None and isinstance(history, pd.DataFrame) and not history.empty:
        try:
            closes = pd.to_numeric(history["Close"], errors="coerce").dropna()
            volumes = pd.to_numeric(history["Volume"], errors="coerce").dropna()

            if len(closes) >= 15:  # Need at least 15 data points for EMA
                # Calculate RSI from yfinance (fallback)
                rsi_14 = _calculate_rsi(closes, period=14)
                if rsi_14 is not None:
                    rsi_signal = _interpret_rsi(rsi_14)

                # Calculate EMAs
                ema_9 = _calculate_ema(closes, period=9)
                ema_21 = _calculate_ema(closes, period=21)
                if ema_9 is not None and ema_21 is not None and current_price is not None:
                    ema_signal = _interpret_ema_signal(current_price, ema_9, ema_21)

                # Calculate Bollinger Bands
                bollinger_upper, bollinger_lower = _calculate_bollinger_bands(closes, period=20)
                if bollinger_upper is not None and bollinger_lower is not None and current_price is not None:
                    bollinger_position = _interpret_bollinger_position(current_price, bollinger_upper, bollinger_lower)

                # Calculate Relative Volume
                if len(volumes) >= 20 and not volumes.empty:
                    current_volume = volumes.iloc[-1]
                    rvol = _calculate_rvol(current_volume, volumes, period=20)
                    if rvol is not None:
                        rvol_signal = _interpret_rvol(rvol)

                # Calculate Bid/Ask ratio (order flow) - attempt to get from info
                try:
                    # Try to get bid/ask from asset info or recent data
                    bid = info.get("bid") if info else None
                    ask = info.get("ask") if info else None
                    if bid and ask and bid > 0 and ask > 0:
                        bid_ask_ratio = bid / ask
                        order_flow_signal = _interpret_order_flow(bid_ask_ratio)
                except Exception:
                    pass  # Order flow not available, continue without it
        except Exception:
            pass  # Technical indicators failed, continue without them

    post_ret = []
    avg_next_day_return = None
    positive_next_day = None
    # Enhanced post-earnings metrics
    median_next_day_return = None
    best_next_day_return = None
    worst_next_day_return = None
    next_day_return_std = None
    avg_2day_return = None
    avg_3day_return = None
    avg_5day_return = None
    avg_positive_return_magnitude = None
    avg_negative_return_magnitude = None
    earnings_reaction_volatility = None
    
    if isinstance(history, pd.DataFrame) and not history.empty:
        # Use enhanced post-earnings metrics calculation
        historical_earnings_dates = [entry for entry in earnings_dates if entry < reference]
        enhanced_metrics = _compute_enhanced_post_earnings_metrics(
            history,
            historical_earnings_dates,
        )
        
        if enhanced_metrics:
            avg_next_day_return = enhanced_metrics.get("avg_1d")
            median_next_day_return = enhanced_metrics.get("median_1d")
            best_next_day_return = enhanced_metrics.get("best_1d")
            worst_next_day_return = enhanced_metrics.get("worst_1d")
            next_day_return_std = enhanced_metrics.get("std_1d")
            positive_next_day = enhanced_metrics.get("positive_rate")
            avg_2day_return = enhanced_metrics.get("avg_2d")
            avg_3day_return = enhanced_metrics.get("avg_3d")
            avg_5day_return = enhanced_metrics.get("avg_5d")
            avg_positive_return_magnitude = enhanced_metrics.get("avg_positive_magnitude")
            avg_negative_return_magnitude = enhanced_metrics.get("avg_negative_magnitude")
            earnings_reaction_volatility = enhanced_metrics.get("reaction_volatility")
        
        # Legacy calculation for compatibility
        prices = pd.to_numeric(history["Close"], errors="coerce").dropna().tolist()
        if len(prices) >= 2 and not enhanced_metrics:
            post_ret = []
            for idx in range(len(prices) - 1):
                ret = calculate_next_day_return(prices, idx)
                if ret is not None:
                    post_ret.append(ret)
            positive_next_day = calculate_positive_return_rate(post_ret)
            avg_next_day_return = _safe_mean(post_ret)

    # Calculate surprise-to-reaction correlation
    surprise_to_reaction_correlation = None
    post_ret_for_correlation = []  # Use this for correlation calculation
    if isinstance(history, pd.DataFrame) and not history.empty:
        prices = pd.to_numeric(history["Close"], errors="coerce").dropna().tolist()
        if len(prices) >= 2:
            historical_earnings_dates = [entry for entry in earnings_dates if entry < reference]
            if historical_earnings_dates:
                index_dates = pd.DatetimeIndex(history.index)
                if index_dates.tz is not None:
                    index_dates = index_dates.tz_localize(None)
                index_dates = index_dates.normalize()
                for event_date in historical_earnings_dates:
                    event_index = next(
                        (index for index, session_date in enumerate(index_dates) if session_date.date() >= event_date),
                        None,
                    )
                    if event_index is not None and event_index + 1 < len(prices) and prices[event_index] != 0:
                        post_ret_for_correlation.append(
                            (prices[event_index + 1] / prices[event_index]) - 1.0
                        )
    
    if post_ret_for_correlation and (avg_eps_surprise is not None or avg_revenue_surprise is not None):
        eps_surprises = _calculate_surprise_series(eps_actual, eps_expected)
        rev_surprises = _calculate_surprise_series(rev_actual, rev_expected)
        if eps_surprises or rev_surprises:
            # Use the series that has more data points
            primary_surprises = eps_surprises if len(eps_surprises) >= len(rev_surprises) else rev_surprises
            surprise_to_reaction_correlation = _compute_surprise_reaction_correlation(
                eps_surprises, rev_surprises, post_ret_for_correlation
            )
    
    # Calculate trend and consistency metrics
    eps_surprises_series = _calculate_surprise_series(eps_actual, eps_expected)
    rev_surprises_series = _calculate_surprise_series(rev_actual, rev_expected)
    
    eps_beat_streak_4 = _calculate_beat_streak(eps_surprises_series, 4) if eps_surprises_series else None
    eps_beat_streak_8 = _calculate_beat_streak(eps_surprises_series, 8) if eps_surprises_series else None
    eps_trend_4 = _calculate_trend(eps_surprises_series, 4) if eps_surprises_series else None
    eps_trend_8 = _calculate_trend(eps_surprises_series, 8) if eps_surprises_series else None
    
    revenue_beat_streak_4 = _calculate_beat_streak(rev_surprises_series, 4) if rev_surprises_series else None
    revenue_beat_streak_8 = _calculate_beat_streak(rev_surprises_series, 8) if rev_surprises_series else None
    revenue_trend_4 = _calculate_trend(rev_surprises_series, 4) if rev_surprises_series else None
    revenue_trend_8 = _calculate_trend(rev_surprises_series, 8) if rev_surprises_series else None
    
    # Extract current estimates from calendar
    current_estimates = _extract_current_estimates(asset)
    current_eps_estimate = current_estimates.get("eps_estimate")
    current_eps_estimate_high = current_estimates.get("eps_estimate_high")
    current_eps_estimate_low = current_estimates.get("eps_estimate_low")
    current_revenue_estimate = current_estimates.get("revenue_estimate")
    current_revenue_estimate_high = current_estimates.get("revenue_estimate_high")
    current_revenue_estimate_low = current_estimates.get("revenue_estimate_low")
    
    revenue_growth, eps_growth = _growth_from_financials(asset)
    sec_filing_date = recent_sec_filing_date(normalized)
    sec_filing_days = calculate_earnings_proximity(sec_filing_date, reference) if sec_filing_date else None
    # Augment with SEC filing insights when available (MD&A, risk excerpts, guidance changes)
    try:
        from investmentops.sec_edgar import analyze_filings_for_insights
        filing_insights = analyze_filings_for_insights(normalized, limit=1)
        if filing_insights:
            fi = filing_insights[0]
            # Attach lightweight indicators to the candidate via local variables
            guidance_change = fi.get("guidance_change")
            material_8k_flag = fi.get("material_8k")
        else:
            guidance_change = None
            material_8k_flag = False
    except Exception:
        guidance_change = None
        material_8k_flag = False
    beat_probability = _estimate_beat_probability(
        eps_beat_rate=eps_beat_rate,
        revenue_beat_rate=revenue_beat_rate,
        avg_eps_surprise=avg_eps_surprise,
        avg_revenue_surprise=avg_revenue_surprise,
        expectation_difficulty="INSUFFICIENT_DATA",
    )

    recent_returns = []
    if isinstance(history, pd.DataFrame) and not history.empty:
        closes = pd.to_numeric(history["Close"], errors="coerce").dropna().tolist()
        for idx in range(1, min(len(closes), 30)):
            previous = closes[idx - 1]
            current = closes[idx]
            if previous == 0:
                continue
            recent_returns.append((current / previous) - 1.0)

    momentum = calculate_pre_earnings_momentum(recent_returns)
    volatility = _safe_pstdev(recent_returns) if recent_returns else None

    # Calculate overall analysis confidence
    has_eps_estimates = current_eps_estimate is not None
    has_revenue_estimates = current_revenue_estimate is not None
    has_post_earnings_data = post_ret_for_correlation is not None and len(post_ret_for_correlation) > 0
    analysis_confidence = _calculate_overall_confidence(
        num_earnings_obs=num_earnings_observations,
        eps_beat_confidence=eps_beat_confidence,
        revenue_beat_confidence=revenue_beat_confidence,
        has_eps_estimates=has_eps_estimates,
        has_revenue_estimates=has_revenue_estimates,
        has_post_earnings_data=has_post_earnings_data,
    )

    risk_component = volatility if volatility is not None else 0.0

    # NEW: Fetch and analyze news sentiment BEFORE score calculation
    news_items = _fetch_ticker_specific_news(normalized)
    news_sentiment_score, news_sentiment_label = _analyze_news_sentiment(news_items)
    professional_metrics: dict[str, Any] = {}

    score = calculate_earnings_opportunity_score(
        days_to_earnings=days_to_earnings,
        eps_beat_rate=eps_beat_rate,
        revenue_beat_rate=revenue_beat_rate,
        avg_next_day_return=avg_next_day_return,
        positive_next_day_rate=positive_next_day,
        revenue_growth=revenue_growth,
        eps_growth=eps_growth,
        momentum=momentum,
        risk=risk_component,
        # Enhanced parameters
        eps_beat_confidence=eps_beat_confidence,
        revenue_beat_confidence=revenue_beat_confidence,
        avg_eps_surprise=avg_eps_surprise,
        avg_revenue_surprise=avg_revenue_surprise,
        median_eps_surprise=median_eps_surprise,
        median_revenue_surprise=median_revenue_surprise,
        median_next_day_return=median_next_day_return,
        next_day_return_std=next_day_return_std,
        earnings_reaction_volatility=earnings_reaction_volatility,
        surprise_to_reaction_correlation=surprise_to_reaction_correlation,
        num_earnings_observations=num_earnings_observations,
        # Trend and consistency parameters
        eps_beat_streak_4=eps_beat_streak_4,
        eps_beat_streak_8=eps_beat_streak_8,
        eps_trend_4=eps_trend_4,
        eps_trend_8=eps_trend_8,
        revenue_trend_4=revenue_trend_4,
        revenue_trend_8=revenue_trend_8,
        # Current estimates
        current_eps_estimate=current_eps_estimate,
        current_revenue_estimate=current_revenue_estimate,
        # NEW: Technical indicators for short-term trading
        rsi_14=rsi_14,
        rsi_signal=rsi_signal,
        ema_9=ema_9,
        ema_21=ema_21,
        ema_signal=ema_signal,
        bollinger_upper=bollinger_upper,
        bollinger_lower=bollinger_lower,
        bollinger_position=bollinger_position,
        rvol=rvol,
        rvol_signal=rvol_signal,
        bid_ask_ratio=bid_ask_ratio,
        order_flow_signal=order_flow_signal,
        current_price=current_price,
        # NEW: Professional trading metrics
        short_interest=professional_metrics.get("short_interest"),
        short_interest_signal=professional_metrics.get("short_interest_signal"),
        days_to_cover=professional_metrics.get("days_to_cover"),
        put_call_ratio=professional_metrics.get("put_call_ratio"),
        put_call_signal=professional_metrics.get("put_call_signal"),
        implied_volatility=professional_metrics.get("implied_volatility"),
        iv_signal=professional_metrics.get("iv_signal"),
        sector_etf_correlation=professional_metrics.get("sector_etf_correlation"),
        sector_etf_ticker=professional_metrics.get("sector_etf_ticker"),
        sector_etf_momentum=professional_metrics.get("sector_etf_momentum"),
        # NEW: News sentiment
        news_sentiment_score=news_sentiment_score,
        news_sentiment_label=news_sentiment_label,
        recent_news_count=len(news_items) if news_items else 0,
    )
    
    suggested_exit_price = _estimate_suggested_exit_price(
        current_price,
        avg_next_day_return=avg_next_day_return,
        positive_next_day_rate=positive_next_day,
        momentum=momentum,
        volatility=volatility,
        earnings_reaction_volatility=earnings_reaction_volatility,
        market_cap=market_cap,
    )
    suggested_entry_price = _estimate_suggested_entry_price(
        current_price,
        volatility=volatility,
        momentum=momentum,
        eps_beat_rate=eps_beat_rate,
        revenue_beat_rate=revenue_beat_rate,
        market_cap=market_cap,
    )
    classification = classify_earnings_opportunity(score)
    technical_setup_ready = (
        rsi_14 is not None
        and 30.0 <= rsi_14 <= 70.0
        and ema_signal == "bullish"
        and rvol_signal in {"high", "very_high"}
        and order_flow_signal in {"buy", "strong_buy"}
        and bollinger_position == "neutral"
    )
    if classification in {"STRONG_OPPORTUNITY", "OPPORTUNITY"} and not technical_setup_ready:
        classification = "WATCH"
        score = min(score, 69.9)
    
    # Calcular dificultad de expectativas (si hay datos suficientes)
    expectation_difficulty = _classify_expectation_difficulty(revenue_growth, None)  # None = no hay estimate futuro para ahora
    
    return EarningsOpportunityCandidate(
        ticker=normalized,
        company_name=company_name,
        earnings_date=earnings_date,
        days_to_earnings=days_to_earnings,
        score=score,
        classification=classification,
        eps_beat_rate=eps_beat_rate,
        revenue_beat_rate=revenue_beat_rate,
        avg_eps_surprise=avg_eps_surprise,
        avg_revenue_surprise=avg_revenue_surprise,
        median_eps_surprise=median_eps_surprise,
        median_revenue_surprise=median_revenue_surprise,
        avg_next_day_return=avg_next_day_return,
        positive_next_day_rate=positive_next_day,
        revenue_growth=revenue_growth,
        eps_growth=eps_growth,
        momentum=momentum,
        volatility=volatility,
        sector=sector,
        market_cap=market_cap,
        suggested_exit_price=suggested_exit_price,
        suggested_entry_price=suggested_entry_price,
        num_eps_beats=eps_beats_misses.get("num_beats"),
        num_eps_misses=eps_beats_misses.get("num_misses"),
        num_revenue_beats=revenue_beats_misses.get("num_beats"),
        num_revenue_misses=revenue_beats_misses.get("num_misses"),
        max_eps_surprise=max_eps_surprise,
        max_revenue_surprise=max_revenue_surprise,
        expectation_difficulty=expectation_difficulty,
        sec_filing_date=sec_filing_date,
        sec_filing_days=sec_filing_days,
        beat_probability=beat_probability,
        # Enhanced metrics
        num_earnings_observations=num_earnings_observations,
        last_eps_surprise=last_eps_surprise,
        last_revenue_surprise=last_revenue_surprise,
        eps_surprise_std=eps_surprise_std,
        revenue_surprise_std=revenue_surprise_std,
        eps_beat_confidence=eps_beat_confidence,
        revenue_beat_confidence=revenue_beat_confidence,
        median_next_day_return=median_next_day_return,
        best_next_day_return=best_next_day_return,
        worst_next_day_return=worst_next_day_return,
        next_day_return_std=next_day_return_std,
        avg_2day_return=avg_2day_return,
        avg_3day_return=avg_3day_return,
        avg_5day_return=avg_5day_return,
        avg_positive_return_magnitude=avg_positive_return_magnitude,
        avg_negative_return_magnitude=avg_negative_return_magnitude,
        earnings_reaction_volatility=earnings_reaction_volatility,
        surprise_to_reaction_correlation=surprise_to_reaction_correlation,
        # Trend and consistency metrics
        eps_beat_streak_4=eps_beat_streak_4,
        eps_beat_streak_8=eps_beat_streak_8,
        eps_beat_streak_12=None,  # Not calculated yet
        revenue_beat_streak_4=revenue_beat_streak_4,
        revenue_beat_streak_8=revenue_beat_streak_8,
        eps_trend_4=eps_trend_4,
        eps_trend_8=eps_trend_8,
        revenue_trend_4=revenue_trend_4,
        revenue_trend_8=revenue_trend_8,
        # Current estimates
        current_eps_estimate=current_eps_estimate,
        current_eps_estimate_high=current_eps_estimate_high,
        current_eps_estimate_low=current_eps_estimate_low,
        current_revenue_estimate=current_revenue_estimate,
        current_revenue_estimate_high=current_revenue_estimate_high,
        current_revenue_estimate_low=current_revenue_estimate_low,
        # Overall confidence
        analysis_confidence=analysis_confidence,
        # NEW: Technical indicators for short-term trading
        rsi_14=rsi_14,
        rsi_signal=rsi_signal,
        ema_9=ema_9,
        ema_21=ema_21,
        ema_signal=ema_signal,
        bollinger_upper=bollinger_upper,
        bollinger_lower=bollinger_lower,
        bollinger_position=bollinger_position,
        rvol=rvol,
        rvol_signal=rvol_signal,
        bid_ask_ratio=bid_ask_ratio,
        order_flow_signal=order_flow_signal,
        current_price=current_price,
    )
    
    # NEW: Fetch professional trading metrics (short interest, options, sector correlation)
    professional_metrics = _fetch_professional_trading_metrics(normalized)

    # NEW: Fetch and analyze news sentiment
    news_items = _fetch_ticker_specific_news(normalized)
    news_sentiment_score, news_sentiment_label = _analyze_news_sentiment(news_items)

    # Add professional metrics and news sentiment to the candidate
    return EarningsOpportunityCandidate(
        **candidate.__dict__,
        short_interest=professional_metrics.get("short_interest"),
        short_interest_signal=professional_metrics.get("short_interest_signal"),
        days_to_cover=professional_metrics.get("days_to_cover"),
        put_call_ratio=professional_metrics.get("put_call_ratio"),
        put_call_signal=professional_metrics.get("put_call_signal"),
        implied_volatility=professional_metrics.get("implied_volatility"),
        iv_signal=professional_metrics.get("iv_signal"),
        sector_etf_correlation=professional_metrics.get("sector_etf_correlation"),
        sector_etf_ticker=professional_metrics.get("sector_etf_ticker"),
        sector_etf_momentum=professional_metrics.get("sector_etf_momentum"),
        news_sentiment_score=news_sentiment_score,
        news_sentiment_label=news_sentiment_label,
        recent_news_count=len(news_items) if news_items else 0,
        recent_news_items=news_items,  # Store news items for AI analysis
    )


_DEFAULT_EARNINGS_UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "AMD",
    "LLY", "COST", "XOM", "CVX", "JPM", "WMT", "PG", "NFLX", "CRM", "NKE",
    "DIS", "CAT", "MCD", "V", "MA", "AXP", "IBM", "ORCL", "SAP", "ASML",
    "INTC", "QCOM", "TXN", "MU", "SMCI", "ABNB", "SHOP", "PLTR", "PYPL",
    "UBER", "PDD", "BABA", "TME", "EA", "SNOW", "AI", "LMT", "RTX", "HON",
    "COST", "ADBE", "CRM", "AMD", "AVGO", "COP", "CVX", "XOM", "PFE", "ABBV",
    "UNH", "MRK", "C", "GS", "BLK", "HD", "LOW", "KO", "PEP", "TMUS",
]


def _load_market_candidate_list() -> list[str]:
    """Carga una base amplia de tickers del repo para ampliar el universo del screener."""
    candidates: list[str] = []
    candidate_files = [
        Path(__file__).resolve().parent.parent / "tickers_potential.txt",
        Path(__file__).resolve().parent.parent / "tmp_tickers.txt",
    ]
    for path in candidate_files:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            ticker = str(line).strip().upper()
            if not ticker or ticker.startswith("#"):
                continue
            ticker = ticker.split(".", 1)[0]
            # Filter out problematic tickers that are often delisted
            # These patterns indicate tickers that frequently don't have data
            if any(pattern in ticker for pattern in ["8PR1", "RLU", "7C6A", "GG1", "SOMA", "MINEROS", "CORFICOL", "GRUPOAVAL", "ELCONDOR", "CONCONCRET", "CEMARGOS", "PFCEMARGOS", "PFGRUPOARG", "GRPARGOS", "FEC", "QPX", "PXT", "G1P0"]):
                continue
            if ticker and ticker not in candidates:
                candidates.append(ticker)
    return candidates


def _trading_universe_from_yahooquery() -> list[str]:
    """Intenta construir un universo más orientado a trading usando YahooQuery si está disponible."""
    try:
        from yahooquery import Screener
    except Exception:
        return []

    trading_screeners = [
        # Actividad y volumen (liquidez)
        "most_actives",
        "most_watched",
        "high_volume",
        "unusual_volume",
        "volume_leaders",
        # Movimiento de precio (catalysts)
        "day_gainers",
        "day_losers",
        "small_cap_gainers",
        "small_cap_losers",
        "mid_cap_gainers",
        "mid_cap_losers",
        "large_cap_gainers",
        "large_cap_losers",
        # Volatilidad (oportunidades)
        "most_volatile",
        "high_volatility",
        "high_beta_stocks",
        # Short interest (squeezes)
        "most_shorted_stocks",
        "high_short_interest",
        # Crecimiento y valor (fundamentales)
        "high_growth_stocks",
        "growth_technology_stocks",
        "undervalued_growth_stocks",
        "undervalued_large_caps",
        "growth_stocks",
        "value_stocks",
        "momentum",
        "strong_momentum",
        # Technical indicators
        "stocks_near_52_week_high",
        "stocks_near_52_week_low",
        "technical_breakouts",
        "oversold",
        "overbought",
        "gap_up",
        "gap_down",
        "trending_stocks",
        "stocks_with_increasing_volume",
        "stocks_with_increasing_price",
        "stocks_with_increasing_relative_strength",
        # Earnings catalysts
        "earnings_growth",
        "earnings_gainers",
        "earnings_losers",
        "earnings_surprises",
        "earnings_today",
        "earnings_this_week",
        "earnings_next_week",
        # Analyst ratings
        "upgrades_downgrades",
        "analyst_strong_buy",
        "analyst_upgrades",
        "price_target_upgrades",
        "most_institutionally_owned",
        "most_institutionally_bought",
        "most_institutionally_sold",
        # Aggressive caps
        "aggressive_small_caps",
        "small_cap_most_actives",
        "mid_cap_most_actives",
    ]
    try:
        screener = Screener()
        available_screeners = getattr(screener, "available_screeners", None)
        valid_names = trading_screeners if available_screeners is None else [
            name for name in trading_screeners if name in available_screeners
        ]
        if not valid_names:
            valid_names = trading_screeners
        collected: list[str] = []
        seen: set[str] = set()
        for name in valid_names:
            try:
                payload = screener.get_screeners([name], count=20)
                quotes = payload.get(name, {}).get("quotes", []) if isinstance(payload, dict) else []
                for item in quotes:
                    if not isinstance(item, dict):
                        continue
                    symbol = str(item.get("symbol") or item.get("ticker") or "").strip().upper()
                    if not symbol or symbol in seen:
                        continue
                    seen.add(symbol)
                    collected.append(symbol)
            except Exception:
                continue
        return collected
    except Exception:
        return []


def resolve_default_earnings_universe(*, market: str = "world") -> list[str]:
    """Resuelve un universo amplio y más orientado a trading para earnings screener.

    Se prioriza YahooQuery cuando está disponible para buscar impulso y actividad corta,
    luego se amplia con el universo del propio sistema y un fallback de nombres relevantes.
    El objetivo es una búsqueda más útil para event-driven trading sin afectar portfolio ni review.
    
    NOTA: No usa resolve_portfolio_universe para evitar mezclar universos de diferentes comandos.
    """
    merged: list[str] = []
    seen: set[str] = set()

    for ticker in _trading_universe_from_yahooquery():
        symbol = str(ticker).strip().upper()
        if symbol and symbol not in seen:
            seen.add(symbol)
            merged.append(symbol)

    # No usar portfolio universe - earnings-screener debe tener su propio universo de trading
    # try:
    #     from investmentops.cli import resolve_portfolio_universe
    #     tickers, _ = resolve_portfolio_universe(market, config={})
    #     for ticker in tickers:
    #         symbol = str(ticker).strip().upper()
    #         if symbol and symbol not in seen:
    #             seen.add(symbol)
    #             merged.append(symbol)
    # except Exception:
    #     pass

    for ticker in _DEFAULT_EARNINGS_UNIVERSE + _load_market_candidate_list():
        symbol = str(ticker).strip().upper()
        if symbol and symbol not in seen:
            seen.add(symbol)
            merged.append(symbol)

    if not merged:
        return _DEFAULT_EARNINGS_UNIVERSE
    return merged


def _fallback_earnings_candidates() -> list[EarningsOpportunityCandidate]:
    """Fallback para cuando no hay candidatos con earnings próximos.

    Analiza algunas empresas populares del universo para dar contexto a la IA,
    aunque no tengan earnings próximos ni setup técnico perfecto.
    """
    try:
        default_universe = list(resolve_default_earnings_universe())
    except Exception:
        default_universe = []

    # Tomar las primeras 5 empresas del universo para análisis
    fallback_tickers = default_universe[:5]

    candidates: list[EarningsOpportunityCandidate] = []
    for ticker in fallback_tickers:
        try:
            candidate = analyze_ticker_earnings_opportunity(ticker)
            if candidate is not None:
                # Marcar como fallback (sin earnings próximos)
                candidate.days_to_earnings = None
                candidate.earnings_date = None
                candidates.append(candidate)
        except Exception:
            continue

    return candidates


def _analyze_news_sentiment(news_items: list[dict[str, Any]]) -> tuple[float, str]:
    """Analiza el sentimiento de las noticias y retorna un score (-1 a 1) y una etiqueta."""
    if not news_items:
        return 0.0, "neutral"

    # Palabras clave positivas y negativas para análisis de sentimiento
    positive_words = [
        "beat", "exceed", "surpass", "strong", "growth", "raise", "upgrade", "buy", "outperform",
        "record", "high", "increase", "rally", "surge", "boost", "gain", "profit", "win",
        "expansion", "partnership", "acquisition", "launch", "breakthrough", "success",
        "positive", "bullish", "optimistic", "confident", "excellent", "outstanding",
        "gana", "excede", "supera", "fuerte", "crecimiento", "sube", "compra", "superar",
        "récord", "alto", "aumento", "rally", "subida", "impulso", "ganancia", "beneficio",
        "expansión", "asociación", "adquisición", "lanzamiento", "éxito", "positivo",
    ]

    negative_words = [
        "miss", "fall short", "decline", "drop", "loss", "cut", "downgrade", "sell", "underperform",
        "weak", "low", "decrease", "plunge", "crash", "fall", "risk", "concern", "warning",
        "layoff", "closure", "bankruptcy", "fraud", "scandal", "investigation", "lawsuit",
        "negative", "bearish", "pessimistic", "concerned", "worried", "disappointing",
        "falla", "declina", "baja", "pérdida", "recorte", "venta", "debajo", "débil",
        "disminución", "caída", "riesgo", "preocupación", "advertencia", "despido",
        "cierre", "quiebra", "fraude", "escándalo", "investigación", "demanda", "negativo",
    ]

    sentiment_scores = []
    for item in news_items:
        title = str(item.get("title", "")).lower()
        score = 0.0

        # Contar palabras positivas
        for word in positive_words:
            if word in title:
                score += 0.2

        # Contar palabras negativas
        for word in negative_words:
            if word in title:
                score -= 0.2

        # Normalizar por longitud del título
        word_count = len(title.split())
        if word_count > 0:
            score = score / max(1, word_count / 10)  # Ajustar por longitud

        sentiment_scores.append(max(-1.0, min(1.0, score)))

    # Promedio de sentimientos
    avg_sentiment = sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else 0.0

    # Etiqueta
    if avg_sentiment > 0.3:
        label = "very_positive"
    elif avg_sentiment > 0.1:
        label = "positive"
    elif avg_sentiment < -0.3:
        label = "very_negative"
    elif avg_sentiment < -0.1:
        label = "negative"
    else:
        label = "neutral"

    return avg_sentiment, label


def _fetch_ticker_specific_news(ticker: str, *, config: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Obtiene noticias específicas del ticker (no sectoriales)."""
    cfg = config if config is not None else load_config()
    news_items = []

    try:
        # Try FMP first
        from investmentops.data_providers.fmp_screener import FMPScreener
        fmp_api_key = cfg.get("data_providers", {}).get("fundamentals", {}).get("api_key", "")
        if fmp_api_key:
            try:
                screener = FMPScreener(api_key=fmp_api_key)
                # FMP news endpoint
                import requests
                url = f"https://financialmodelingprep.com/api/v3/news_sentiment/{ticker}"
                params = {"apikey": fmp_api_key}
                response = requests.get(url, params=params, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if isinstance(data, list):
                        # Filter for ticker-specific news (not sector-wide)
                        for item in data[:5]:  # Last 5 news items
                            if isinstance(item, dict):
                                # Check if news is ticker-specific (mentions the company name or ticker)
                                title = str(item.get("title", "")).upper()
                                if ticker.upper() in title or any(word in title for word in ["EARNINGS", "RESULTADOS", "REPORT", "GUIDANCE"]):
                                    news_items.append({
                                        "title": item.get("title"),
                                        "publishedDate": item.get("publishedDate"),
                                        "url": item.get("url"),
                                        "source": "fmp"
                                    })
            except Exception:
                pass
    except Exception:
        pass

    # yfinance is complementary, not an exclusive fallback.
    try:
        import yfinance as yf
        asset = yf.Ticker(ticker)
        news = asset.news
        if news:
            for item in news[:5]:
                if isinstance(item, dict):
                    title = str(item.get("title", "")).upper()
                    if ticker.upper() in title or any(word in title for word in ["EARNINGS", "RESULTADOS", "REPORT", "GUIDANCE"]):
                        news_items.append({
                            "title": item.get("title"),
                            "publishedDate": item.get("providerPublishTime"),
                            "url": item.get("link"),
                            "source": "yfinance"
                        })
    except Exception:
        pass

    # Alpha Vantage NEWS_SENTIMENT is a third, complementary source.
    try:
        av_api_key = cfg.get("data_providers", {}).get("alpha_vantage", {}).get("api_key", "")
        if av_api_key:
            import requests
            response = requests.get(
                "https://www.alphavantage.co/query",
                params={"function": "NEWS_SENTIMENT", "tickers": ticker, "limit": 5, "apikey": av_api_key},
                timeout=10,
            )
            if response.status_code == 200:
                feed = response.json().get("feed", [])
                for item in feed:
                    if not isinstance(item, dict):
                        continue
                    title = str(item.get("title", "")).upper()
                    if ticker.upper() in title or any(word in title for word in ["EARNINGS", "RESULTADOS", "REPORT", "GUIDANCE"]):
                        news_items.append({
                            "title": item.get("title"),
                            "summary": item.get("summary"),
                            "publishedDate": item.get("time_published"),
                            "url": item.get("url"),
                            "source": "alpha_vantage",
                        })
    except Exception:
        pass

    # Deduplicate and prioritize the newest publication timestamp.
    unique_news: dict[str, dict[str, Any]] = {}
    for item in news_items:
        key = str(item.get("url") or item.get("title") or "")
        if key and key not in unique_news:
            unique_news[key] = item
    news_items = list(unique_news.values())
    news_items.sort(key=lambda item: str(item.get("publishedDate") or ""), reverse=True)

    return news_items


def _fetch_professional_trading_metrics(ticker: str) -> dict[str, Any]:
    """Obtiene métricas profesionales de trading (short interest, opciones, correlación sectorial)."""
    result = {}
    
    try:
        import yfinance as yf
        asset = yf.Ticker(ticker)
        info = getattr(asset, "info", None) or {}
        
        # 1. Short Interest y Days to Cover
        short_interest = info.get("shortPercentOfFloat")
        if short_interest is not None:
            result["short_interest"] = short_interest / 100.0  # Convert to decimal
            if short_interest > 15:
                result["short_interest_signal"] = "high"
            elif short_interest > 10:
                result["short_interest_signal"] = "elevated"
            elif short_interest > 6:
                result["short_interest_signal"] = "normal"
            else:
                result["short_interest_signal"] = "low"
        
        days_to_cover = info.get("shortRatio")
        if days_to_cover is not None:
            result["days_to_cover"] = days_to_cover
        
        # 2. Put/Call Ratio (from options data)
        try:
            # Try to get options data
            option_chain = asset.option_chain
            if option_chain and isinstance(option_chain, dict):
                calls = option_chain.get("calls", [])
                puts = option_chain.get("puts", [])
                
                if calls and puts:
                    total_calls_volume = sum(c.get("volume", 0) for c in calls)
                    total_puts_volume = sum(p.get("volume", 0) for p in puts)
                    
                    if total_puts_volume > 0:
                        put_call_ratio = total_puts_volume / total_calls_volume
                        result["put_call_ratio"] = put_call_ratio
                        
                        if put_call_ratio < 0.6:
                            result["put_call_signal"] = "bullish"
                        elif put_call_ratio > 1.0:
                            result["put_call_signal"] = "bearish"
                        else:
                            result["put_call_signal"] = "neutral"
        except Exception:
            pass
        
        # 3. Implied Volatility (IV)
        try:
            # IV is often in the option chain info
            if option_chain and isinstance(option_chain, dict):
                iv = option_chain.get("impliedVolatility")
                if iv is not None:
                    result["implied_volatility"] = iv
                    # IV signal based on historical percentiles (simplified)
                    if iv > 0.8:
                        result["iv_signal"] = "high"
                    elif iv > 0.5:
                        result["iv_signal"] = "normal"
                    else:
                        result["iv_signal"] = "low"
        except Exception:
            pass
        
        # 4. Sector ETF Correlation
        sector = info.get("sector")
        if sector:
            # Map sectors to ETFs
            sector_etf_map = {
                "Technology": "XLK",
                "Healthcare": "XLV",
                "Financials": "XLF",
                "Consumer Cyclical": "XLY",
                "Consumer Staples": "XLP",
                "Energy": "XLE",
                "Industrials": "XLI",
                "Materials": "XLB",
                "Real Estate": "XLRE",
                "Utilities": "XLU",
                "Communication Services": "XLC",
                "Biotechnology": "XBI",
                "Pharmaceuticals": "PJP",
                "Semiconductors": "SMH",
            }
            
            etf_ticker = sector_etf_map.get(sector)
            if etf_ticker:
                result["sector_etf_ticker"] = etf_ticker
                
                try:
                    # Get price history for correlation
                    ticker_history = asset.history(period="3mo", interval="1d")
                    etf = yf.Ticker(etf_ticker)
                    etf_history = etf.history(period="3mo", interval="1d")
                    
                    if not ticker_history.empty and not etf_history.empty:
                        # Calculate correlation
                        ticker_returns = ticker_history["Close"].pct_change().dropna()
                        etf_returns = etf_history["Close"].pct_change().dropna()
                        
                        # Align dates
                        common_dates = ticker_returns.index.intersection(etf_returns.index)
                        if len(common_dates) > 10:
                            correlation = ticker_returns.loc[common_dates].corr(etf_returns.loc[common_dates])
                            result["sector_etf_correlation"] = correlation
                            
                            # ETF momentum
                            etf_momentum = (etf_history["Close"].iloc[-1] / etf_history["Close"].iloc[0]) - 1.0
                            result["sector_etf_momentum"] = etf_momentum
                except Exception:
                    pass
    except Exception:
        pass
    
    return result


def summarize_earnings_screener_with_ai(
    candidates: Sequence[EarningsOpportunityCandidate],
    *,
    risk_profile: str = "aggressive",
    context_focus: str = "corto plazo",
    config: dict[str, Any] | None = None,
) -> str:
    # NO return early - always call AI to explain why there are no opportunities
    # The AI can provide valuable insights about the market conditions
    try:
        print(f"[DEBUG] summarize_earnings_screener_with_ai called with {len(candidates)} candidates")
        cfg = config if config is not None else load_config()
        print(f"[DEBUG] Config loaded: {bool(cfg)}")
        prompt = load_prompt("earnings_trading")  # NEW: Use trading-specific prompt for short-term analysis
        print(f"[DEBUG] Prompt loaded: {bool(prompt)}")
        
        # Cargar portfolio actual del usuario
        portfolio = load_portfolio_profile(None, config=cfg)
        portfolio_holdings = {pos.ticker: pos for pos in portfolio.positions}
        
        custom_instruction = (
            "\n\nINSTRUCIÓN DE CONTEXTO PARA EARNINGS SCREENER - TRADING CORTO PLAZO: "
            "Este flujo ya NO está centrado en filtrar empresas por cercanía a earnings. "
            "La prioridad es detectar empresas con impulso técnico real, noticias relevantes y riesgo de pico controlado. "
            "NO evalúes calidad de negocio, valor intrínseco ni inversión de largo plazo. "
            "Tu tarea es identificar SETUP TÉCNICO FAVORABLE combinado con catalizador de noticias y momentum actual. "
            "\n\nPRIORIDAD ABSOLUTA EN TU ANÁLISIS (INDICADORES TÉCNICOS): "
            "1. **RSI (Relative Strength Index) es CRÍTICO para timing de entrada:** "
            "   - RSI < 30 = SOBREVENTA = buena oportunidad de entrada (rebote técnico probable) "
            "   - RSI 30-70 = NEUTRO = condición normal "
            "   - RSI > 70 = SOBRECOMPRA = NO COMPRAR (riesgo muy alto de corrección) "
            "   - RSI > 75 = SOBRECOMPRA EXTREMA = AVOID completamente "
            "2. **EMAs (Exponential Moving Averages) indican tendencia actual:** "
            "   - Precio > EMA9 > EMA21 = TENDENCIA ALCISTA FUERTE = BUY signal "
            "   - Precio > EMA9 = TENDENCIA ALCISTA MODERADA "
            "   - Precio < EMA9 < EMA21 = TENDENCIA BAJISTA FUERTE = SELL signal/AVOID "
            "   - Precio < EMA9 = TENDENCIA BAJISTA MODERADA "
            "3. **Bollinger Bands indican sobrecompra/sobreventa extrema:** "
            "   - Precio < Lower Band = SOBREVENTA EXTREMA = posible rebote técnico "
            "   - Precio > Upper Band = SOBRECOMPRA EXTREMA = riesgo de corrección "
            "   - Precio entre bandas = RANGO NORMAL "
            "4. **RVOL (Relative Volume) indica combustible real del movimiento:** "
            "   - RVOL > 2.0 = VOLUMEN ALTO = confirmación de movimiento real "
            "   - RVOL 1.0-2.0 = VOLUMEN NORMAL "
            "   - RVOL < 1.0 = VOLUMEN BAJO = TRAMPA (movimiento sin combustible) "
            "5. **Bid/Ask Ratio indica flujo de órdenes y emoción del mercado:** "
            "   - Ratio > 1.5 = STRONG BUY = compradores dominan, emoción viva "
            "   - Ratio > 1.0 = BUY = más compradores que vendedores "
            "   - Ratio < 1.0 = SELL = más vendedores que compradores "
            "   - Ratio < 0.67 = STRONG SELL = vendedores dominan, bajada inminente "
            "\n\nPRIORIDAD SECUNDARIA (MOMENTUM ACTUAL): "
            "6. **Momentum actual es importante para contexto de tendencia:** "
            "   - Momentum positivo reciente indica tendencia alcista actual "
            "   - Momentum negativo reciente indica tendencia bajista actual "
            "   - Momentum neutral indica ausencia de tendencia clara "
            "\n\nPRIORIDAD TERCERA (EARNINGS CATALYST - SOLO COMO COMPLEMENTO): "
            "7. **Earnings beat rate es SECUNDARIO a indicadores técnicos:** "
            "   - EPS Beat Rate y Revenue Beat Rate >= 70% es PREFERIBLE pero NO obligatorio "
            "   - Si setup técnico es perfecto (RSI oversold + EMA bullish + RVOL high), "
            "     puedes recomendar incluso con beat rate 50-60% "
            "8. **Reacción post-earnings es SECUNDARIA:** "
            "   - Avg Next Day Return >= 2% es PREFERIBLE pero NO obligatorio "
            "   - Positive Next Day Rate >= 60% es PREFERIBLE pero NO obligatorio "
            "9. **Crecimiento es SECUNDARIO:** "
            "   - Revenue Growth y EPS Growth >= 10% es PREFERIBLE pero NO obligatorio "
            "\n\nREGLAS DE TRADING (NO VIOLAR NUNCA): "
            "NO COMPRAR cuando: "
            "- RSI > 70 (sobrecompra) "
            "- Precio < EMA9 (tendencia bajista) "
            "- RVOL < 1.0 (sin volumen real) "
            "- Bid/Ask ratio < 1.0 (flujo negativo) "
            "- Precio > Upper Bollinger (sobrecompra extrema) "
            "\nENTRADA IDEAL cuando: "
            "- RSI 30-70 (no sobrecomprado ni sobrevendido) "
            "- Precio > EMA9 (tendencia alcista) "
            "- RVOL > 2.0 (volumen alto real) "
            "- Bid/Ask ratio > 1.0 (flujo positivo) "
            "- Precio entre bandas Bollinger "
            "\n\nSOBRE NOTICIAS Y SENTIMIENTO: "
            "- Las noticias de los proveedores (FMP, Finnhub, yfinance) muchas veces afectan INDIRECTAMENTE a las empresas "
            "- Solo considera noticias DIRECTAMENTE relacionadas con el ticker específico (no noticias sectoriales generales) "
            "- Sentimiento negativo general del mercado NO es razón para evitar trading si setup técnico es perfecto "
            "- Sentimiento positivo sin setup técnico perfecto NO es razón para comprar "
            "\n\nPRIORIDAD CUARTA (MÉTRICAS PROFESIONALES DE TRADING): "
            "8. **Short Interest y Days to Cover son CRÍTICOS para identificar Short Squeezes:** "
            "   - Short Interest > 10-15% = potencial de rally explosivo (combustible extra) "
            "   - Days to Cover > 3-4 días = prolonga momentum alcista (presión de compra sostenida) "
            "   - Short Interest alto + Days to Cover alto = ALERTA de Short Squeeze inminente "
            "9. **Put/Call Ratio indica sentimiento del mercado de opciones:** "
            "   - Put/Call Ratio < 0.6 = sentimiento agresivamente alcista (más Calls que Puts) "
            "   - Put/Call Ratio > 1.0 = sentimiento bajista (más Puts que Calls) "
            "   - Put/Call Ratio muy bajo + volumen alto de Calls = posible Gamma Squeeze "
            "10. **Implied Volatility (IV) indica riesgo de IV Crush:** "
            "   - IV en máximos históricos = riesgo de colapso de volatilidad (precio se desinfla) "
            "   - IV estable o subiendo ordenada = ambiente normal para trading "
            "   - IV muy alta + setup técnico perfecto = mayor volatilidad esperada "
            "11. **Correlación Sectorial con ETFs indica viento a favor/en contra:** "
            "   - Correlación alta + ETF al alza = viento a favor muy potente "
            "   - Correlación alta + ETF en caída = viento en contra (difícil subir en solitario) "
            "   - ETF momentum positivo = entorno sectorial favorable "
            "   - ETF momentum negativo = entorno sectorial desfavorable "
            "\n\nSI NO HAY SUFICIENTE EVIDENCIA TÉCNICA (ESTO ES CRÍTICO): "
            "Si ninguna empresa tiene setup técnico ideal (RSI 30-70 + EMA bullish + RVOL > 2.0 + Bid/Ask > 1.0): "
            "- Di EXPLÍCITAMENTE que NO hay setup técnico ideal disponible "
            "- Di que la prioridad es SETUP TÉCNICO PERFECTO, no earnings beat rate ni crecimiento "
            "- Si hay empresas con score alto pero setup técnico mediocre, di que son ESPECULATIVAS de alto riesgo "
            "- NO recomiendas ninguna empresa como mejor oportunidad si su setup técnico no es ideal "
            "\n\nFORMATO DE RESPUESTA (MUY IMPORTANTE): "
            "Para cada recomendación, SIEMPRE incluye: "
            "1. **Setup Técnico Completo:** RSI, EMAs, Bollinger, RVOL, Bid/Ask "
            "2. **Análisis de Momentum:** Tendencia actual, dirección, fuerza "
            "3. **Catalyst Earnings (SECUNDARIO):** Beat rates, surprises, post-earnings reactions "
            "4. **Análisis de Noticias/Sentimiento (si disponible):** Noticias DIRECTAMENTE relacionadas, impacto indirecto "
            "5. **Recomendación de Trading con setup técnico como PRINCIPAL criterio** "
            "6. **Action:** LONG/SHORT/AVOID (basado en setup técnico) "
            "7. **Entry Price:** (basado en RSI/EMA/Bollinger) "
            "8. **Exit Price:** (basado en targets técnicos) "
            "9. **Stop Loss:** (basado en niveles técnicos) "
            "10. **Horizonte:** (días antes de earnings o post-earnings) "
            "11. **Confianza:** (basada en calidad del setup técnico, no en earnings beat rate) "
            "\n\nCRÍTICO (NUEVOS UMBRALES BASADOS EN INDICADORES TÉCNICOS): "
            "- NO recomiendas empresas con RSI > 70 como mejor oportunidad (sobrecompra) "
            "- NO recomiendas empresas con Precio < EMA9 como mejor oportunidad (tendencia bajista) "
            "- NO recomiendas empresas con RVOL < 1.0 como mejor oportunidad (sin volumen) "
            "- NO recomiendas empresas con Bid/Ask < 1.0 como mejor oportunidad (flujo negativo) "
            "- SOLO recomiendas STRONG_OPPORTUNITY si tiene SETUP TÉCNICO IDEAL (no solo score alto) "
            "- SETUP TÉCNICO IDEAL = RSI 30-70 + EMA bullish + RVOL > 2.0 + Bid/Ask > 1.0 + Precio entre Bollinger "
            "- Si setup técnico es perfecto, puedes recomendar incluso con score 60-70 (OPPORTUNITY) "
            "- Si setup técnico es mediocre, NO recomiendas aunque tenga score 80+ (STRONG_OPPORTUNITY) "
            "- SETUP TÉCNICO > EARNINGS BEAT RATE para decisiones de trading "
            "- Momentum actual > Historia de earnings para timing de entrada "
            "\n\nSI UNA EMPRESA TIENE NOTICIAS: "
            "- Verifica si la noticia es DIRECTAMENTE relacionada con el ticker (no sectorial) "
            "- Si es noticia sectorial, di que el impacto es INDIRECTO y menos confiable "
            "- Si es noticia específica del ticker, analiza su impacto en el setup técnico "
            "- NO uses noticias sectoriales generales como criterio principal para trading "
        )
        prompt = f"{prompt}{custom_instruction}"
        # Try to use portfolio agent, fallback to default if not configured
        try:
            print(f"[DEBUG] Attempting to resolve portfolio agent...")
            selection = resolve_agent_provider("portfolio", cfg)
            print(f"[DEBUG] Portfolio agent resolved: {selection.provider}")
        except Exception as e:
            print(f"[DEBUG] Portfolio agent failed: {e}")
            # If portfolio agent is not configured, try to use default provider
            from investmentops.ai_providers.selection import AgentProviderSelectionError
            try:
                cfg_default = cfg if cfg else {}
                provider_name = cfg_default.get("ai_providers", {}).get("default", {}).get("provider")
                print(f"[DEBUG] Default provider name: {provider_name}")
                if provider_name:
                    selection = type('obj', (object,), {'provider': provider_name})()
                    print(f"[DEBUG] Using default provider: {provider_name}")
                else:
                    raise AgentProviderSelectionError("No default provider configured")
            except Exception as e2:
                print(f"[DEBUG] Default provider resolution failed: {e2}")
                raise
        print(f"[DEBUG] Building AI provider with: {selection.provider}")
        try:
            provider = build_ai_provider(selection.provider, config=cfg, timeout=600.0)
        except TypeError:
            provider = build_ai_provider(selection.provider, config=cfg)
            if hasattr(provider, "_timeout"):
                provider._timeout = 600.0
        print(f"[DEBUG] AI provider built successfully: {provider}")
        payload = {
            "screening_type": "earnings_screener",
            "screening_goal": "momentum_news_peak_risk_trading",
            "risk_profile": risk_profile,
            "context_focus": context_focus,
            "portfolio_context": {
                "cash_available": portfolio.cash,
                "risk_profile": portfolio.risk_profile,
                "num_holdings": len(portfolio_holdings),
                "held_tickers": list(portfolio_holdings.keys()),
                "holdings_detail": [
                    {
                        "ticker": pos.ticker,
                        "shares": pos.shares,
                        "average_cost": pos.average_cost,
                    }
                    for pos in portfolio.positions
                ],
            },
            "price_recommendations": {
                "entry_price_label": "Único precio con el que vale la pena comprar o promediar",
                "exit_price_label": "Precio con el que debe vender si se alcanza durante el día",
            },
            "analysis_priority": [
                "technical_strength",
                "trend_momentum",
                "peak_risk",
                "news_sentiment",
                "earnings_surprise",
                "earnings_reaction",
                "beat_probability",
                "growth_acceleration",
                "volatility_risk",
            ],
            "opportunities": [
                {
                    "ticker": candidate.ticker,
                    "company": candidate.company_name,
                    "score": round(candidate.score, 2),
                    "classification": candidate.classification,
                    "days_to_earnings": candidate.days_to_earnings,
                    "sec_filing_days": candidate.sec_filing_days,
                    "earnings_date": candidate.earnings_date.isoformat() if candidate.earnings_date else None,
                    "suggested_entry_price": candidate.suggested_entry_price,
                    "suggested_exit_price": candidate.suggested_exit_price,
                    # EPS metrics
                    "eps_beat_rate": candidate.eps_beat_rate,
                    "avg_eps_surprise": candidate.avg_eps_surprise,
                    "median_eps_surprise": candidate.median_eps_surprise,
                    "max_eps_surprise": candidate.max_eps_surprise,
                    "num_eps_beats": candidate.num_eps_beats,
                    "num_eps_misses": candidate.num_eps_misses,
                    "eps_beat_confidence": candidate.eps_beat_confidence,
                    # Revenue metrics
                    "revenue_beat_rate": candidate.revenue_beat_rate,
                    "avg_revenue_surprise": candidate.avg_revenue_surprise,
                    "median_revenue_surprise": candidate.median_revenue_surprise,
                    "max_revenue_surprise": candidate.max_revenue_surprise,
                    "num_revenue_beats": candidate.num_revenue_beats,
                    "num_revenue_misses": candidate.num_revenue_misses,
                    "revenue_beat_confidence": candidate.revenue_beat_confidence,
                    # Post-earnings reaction distribution
                    "avg_next_day_return": candidate.avg_next_day_return,
                    "median_next_day_return": candidate.median_next_day_return,
                    "best_next_day_return": candidate.best_next_day_return,
                    "worst_next_day_return": candidate.worst_next_day_return,
                    "next_day_return_std": candidate.next_day_return_std,
                    "positive_next_day_rate": candidate.positive_next_day_rate,
                    "earnings_reaction_volatility": candidate.earnings_reaction_volatility,
                    "avg_2day_return": candidate.avg_2day_return,
                    "avg_3day_return": candidate.avg_3day_return,
                    "avg_5day_return": candidate.avg_5day_return,
                    "avg_positive_return_magnitude": candidate.avg_positive_return_magnitude,
                    "avg_negative_return_magnitude": candidate.avg_negative_return_magnitude,
                    # Growth and momentum
                    "revenue_growth": candidate.revenue_growth,
                    "eps_growth": candidate.eps_growth,
                    "momentum": candidate.momentum,
                    "volatility": candidate.volatility,
                    # Trend and consistency
                    "eps_beat_streak_4": candidate.eps_beat_streak_4,
                    "eps_beat_streak_8": candidate.eps_beat_streak_8,
                    "eps_trend_4": candidate.eps_trend_4,
                    "eps_trend_8": candidate.eps_trend_8,
                    "revenue_trend_4": candidate.revenue_trend_4,
                    "revenue_trend_8": candidate.revenue_trend_8,
                    # Other metrics
                    "beat_probability": candidate.beat_probability,
                    "expectation_difficulty": candidate.expectation_difficulty,
                    "surprise_to_reaction_correlation": candidate.surprise_to_reaction_correlation,
                    "num_earnings_observations": candidate.num_earnings_observations,
                    "sector": candidate.sector,
                    "market_cap": candidate.market_cap,
                    "is_current_holding": candidate.ticker in portfolio_holdings,
                    # NEW: Technical indicators for short-term trading
                    "rsi_14": candidate.rsi_14,
                    "rsi_signal": candidate.rsi_signal,
                    "ema_9": candidate.ema_9,
                    "ema_21": candidate.ema_21,
                    "ema_signal": candidate.ema_signal,
                    "bollinger_upper": candidate.bollinger_upper,
                    "bollinger_lower": candidate.bollinger_lower,
                    "bollinger_position": candidate.bollinger_position,
                    "rvol": candidate.rvol,
                    "rvol_signal": candidate.rvol_signal,
                    "bid_ask_ratio": candidate.bid_ask_ratio,
                    "order_flow_signal": candidate.order_flow_signal,
                    "current_price": candidate.current_price,
                    # NEW: Current momentum (trend analysis)
                    "momentum": candidate.momentum,
                    # NEW: News and sentiment (already calculated in analyze_ticker_earnings_opportunity)
                    "news_sentiment": candidate.news_sentiment_label or "neutral",
                    "news_sentiment_score": candidate.news_sentiment_score or 0.0,
                    "recent_news_count": candidate.recent_news_count or 0,
                    "recent_news": candidate.recent_news_items or [],  # Include full news items for AI interpretation
                    # NEW: Professional trading metrics (short squeeze, options, sector correlation)
                    "short_interest": candidate.short_interest,
                    "short_interest_signal": candidate.short_interest_signal,
                    "days_to_cover": candidate.days_to_cover,
                    "put_call_ratio": candidate.put_call_ratio,
                    "put_call_signal": candidate.put_call_signal,
                    "implied_volatility": candidate.implied_volatility,
                    "iv_signal": candidate.iv_signal,
                    "sector_etf_correlation": candidate.sector_etf_correlation,
                    "sector_etf_ticker": candidate.sector_etf_ticker,
                    "sector_etf_momentum": candidate.sector_etf_momentum,
                }
                for candidate in candidates[:10]
            ],
        }

        # Debug: Log payload size
        print(f"[DEBUG] Candidates for AI: {len(payload['opportunities'])}")
        print(f"[DEBUG] First candidate ticker: {payload['opportunities'][0]['ticker'] if payload['opportunities'] else 'None'}")
        print(f"[DEBUG] First candidate has news: {bool(payload['opportunities'][0].get('recent_news')) if payload['opportunities'] else 'None'}")

        response = provider.complete(prompt, data=payload)

        # Instrumentación: guardar payload para inspección
        try:
            import json as _json
            with open('.tmp_earnings_screener_ai_payload.json', 'w', encoding='utf-8') as _f:
                _f.write(_json.dumps(payload, default=str, ensure_ascii=False, indent=2))
        except Exception:
            pass
        content = getattr(response, "content", response)
        text = str(content).strip()
        if not text:
            text = "Esperar y entrar solo con catalyst claro."
        lowered = text.lower()
        if "comprar" not in lowered and "compra" in lowered:
            text = text.replace("Compra", "Comprar", 1)
        if "esperar" not in lowered and "espera" in lowered:
            text = text.replace("Espera", "Esperar", 1)
        if "comprar" not in lowered and "esperar" not in lowered and "no operar" not in lowered and "vender" not in lowered:
            text = f"Comprar con enfoque de corto plazo: {text}"
        return text
    except Exception as e:
        # Log the actual error for debugging
        import traceback
        error_msg = f"Error en IA: {str(e)}\n{traceback.format_exc()}"
        print(f"[ERROR] {error_msg}")  # Log to console for debugging

        # Mantener la espera explícita: si la IA tarda, no devolvemos el fallback
        # sintético ni la respuesta heurística mientras el proveedor siga respondiendo
        # lentamente. El fallback solo debe actuar cuando la llamada realmente falla
        # por error definitivo o cuando no hay candidatos.
        if "timed out" in str(e).lower() or "timeout" in str(e).lower():
            return (
                "La IA está respondiendo con demora. Se espera la respuesta completa del proveedor "
                "sin devolver un resumen fallback mientras se completa el análisis."
            )

        # When AI fails, find the best candidate manually and provide a conservative message
        if not candidates:
            return "No hay oportunidades disponibles para análisis."
        
        # Sort by score descending and pick the best
        sorted_candidates = sorted([c for c in candidates if c.score is not None], key=lambda x: x.score, reverse=True)
        if not sorted_candidates:
            return "No hay oportunidades con score válido para análisis."
        
        best = sorted_candidates[0]
        
        # Format metrics safely
        eps_beat = f"{best.eps_beat_rate:.0%}" if best.eps_beat_rate else "n/a"
        rev_beat = f"{best.revenue_beat_rate:.0%}" if best.revenue_beat_rate else "n/a"
        avg_next = f"{best.avg_next_day_return:+.1%}" if best.avg_next_day_return else "n/a"
        median_next = f"{best.median_next_day_return:+.1%}" if best.median_next_day_return else "n/a"
        pos_rate = f"{best.positive_next_day_rate:.0%}" if best.positive_next_day_rate else "n/a"
        obs = str(best.num_earnings_observations) if best.num_earnings_observations else "n/a"
        growth = f"{best.revenue_growth:+.1%}" if best.revenue_growth else "n/a"
        entry = f"${best.suggested_entry_price:.2f}" if best.suggested_entry_price else "n/a"
        exit = f"${best.suggested_exit_price:.2f}" if best.suggested_exit_price else "n/a"
        
        # Check if sample size is too small
        small_sample = best.num_earnings_observations is not None and best.num_earnings_observations < 4
        fallback_prefix = "La IA no está disponible o falló la llamada; se muestra la mejor oportunidad estadística disponible:"
        
        # Provide conservative message that respects score categories
        if best.classification == "LOW_OPPORTUNITY":
            reason = f"score bajo ({best.score:.0f})"
            if small_sample:
                reason += f", muestra pequeña ({obs} obs)"
            return (
                f"{fallback_prefix} {best.ticker} con {reason}. "
                f"Requiere análisis manual antes de operar. "
                f"EPS Beat: {eps_beat}, Rev Beat: {rev_beat}, "
                f"Avg Next: {avg_next}, Median Next: {median_next}, Pos Rate: {pos_rate}, "
                f"Obs: {obs}, Growth: {growth}. "
                f"Entry: {entry}, Exit: {exit}."
            )
        elif small_sample:
            return (
                f"{fallback_prefix} {best.ticker} con score {best.score:.0f} ({best.classification}) "
                f"PERO muestra histórica muy pequeña ({obs} obs). No se recomienda operar sin más evidencia. "
                f"EPS Beat: {eps_beat}, Rev Beat: {rev_beat}, "
                f"Avg Next: {avg_next}, Median Next: {median_next}, Pos Rate: {pos_rate}, "
                f"Obs: {obs}, Growth: {growth}. "
                f"Entry: {entry}, Exit: {exit}."
            )
        else:
            return (
                f"{fallback_prefix} {best.ticker} con score {best.score:.0f} ({best.classification}). "
                f"EPS Beat: {eps_beat}, Rev Beat: {rev_beat}, "
                f"Avg Next: {avg_next}, Median Next: {median_next}, Pos Rate: {pos_rate}, "
                f"Obs: {obs}, Growth: {growth}. "
                f"Entry: {entry}, Exit: {exit}."
            )


def screen_earnings_opportunities(
    tickers: Iterable[str],
    *,
    days: int = 30,
    limit: int = 20,
    min_market_cap: float = 0.0,
    output_dir: str | Path | None = None,
) -> list[EarningsOpportunityCandidate]:
    unique = list(dict.fromkeys(str(ticker).strip().upper() for ticker in tickers if str(ticker).strip()))
    if not unique:
        try:
            unique = list(resolve_default_earnings_universe())
        except Exception:
            return []
    candidates: list[EarningsOpportunityCandidate] = []
    for ticker in unique:
        try:
            candidate = analyze_ticker_earnings_opportunity(ticker)
        except Exception:
            # Silently skip tickers that cause errors (delisted, no data, etc.)
            continue
        if candidate is None:
            continue
        # Este screener está orientado a momentum + noticias + riesgo de pico, no a un filtro duro
        # por cercanía a earnings. Si la acción está en fuerte subida y las métricas técnicas lo soportan,
        # debe seguir siendo elegible aunque el próximo earnings esté más lejos.
        if min_market_cap and (candidate.market_cap is None or candidate.market_cap < min_market_cap):
            print(f"[DEBUG] {ticker}: Skipped - market_cap too small")
            continue
        print(f"[DEBUG] {ticker}: Added - days_to_earnings={candidate.days_to_earnings}, score={candidate.score:.1f}")
        candidates.append(candidate)

    print(f"[DEBUG] Total candidates after filter: {len(candidates)}")
    if not candidates:
        print(f"[DEBUG] No candidates, using fallback")
        candidates = _fallback_earnings_candidates()
        print(f"[DEBUG] Fallback candidates: {len(candidates)}")

    def _priority_key(item: EarningsOpportunityCandidate) -> tuple[int, int, int, int, int, int, int, int, int, int, int, float, str]:
        """Prioriza por indicadores técnicos y métricas profesionales para trading corto plazo.

        Orden de prioridad:
        1. RSI (oversold > neutral > overbought)
        2. EMA signal (bullish > neutral > bearish)
        3. RVOL (high > normal > low)
        4. Bid/Ask ratio (strong_buy > buy > sell > strong_sell)
        5. Bollinger position (below_lower > between > above_upper)
        6. Short Interest (high > elevated > normal > low) - para identificar Short Squeezes
        7. Put/Call Ratio (bullish > neutral > bearish)
        8. Sector ETF Momentum (positive > negative)
        9. News Sentiment (very_positive > positive > neutral > negative > very_negative)
        10. Momentum (positive > negative)
        11. Score (que ya incluye indicadores técnicos y métricas profesionales)
        12. Ticker (para estabilidad)
        """
        # 1. RSI priority: oversold (best) > neutral > overbought (worst)
        rsi_priority = 2  # neutral por defecto
        if item.rsi_14 is not None:
            if item.rsi_14 < 30:
                rsi_priority = 0  # oversold = mejor
            elif item.rsi_14 > 70:
                rsi_priority = 4  # overbought = peor
            elif item.rsi_14 < 40:
                rsi_priority = 1  # cerca de oversold = muy bueno
            elif item.rsi_14 > 60:
                rsi_priority = 3  # cerca de overbought = malo

        # 2. EMA signal priority: bullish (best) > neutral > bearish (worst)
        ema_priority = 1  # neutral por defecto
        if item.ema_signal == "bullish":
            ema_priority = 0  # bullish = mejor
        elif item.ema_signal == "bearish":
            ema_priority = 2  # bearish = peor

        # 3. RVOL priority: high (best) > normal > low (worst)
        rvol_priority = 1  # normal por defecto
        if item.rvol_signal == "high":
            rvol_priority = 0  # high = mejor
        elif item.rvol_signal == "low":
            rvol_priority = 2  # low = peor

        # 4. Bid/Ask ratio priority: strong_buy (best) > buy > sell > strong_sell (worst)
        order_flow_priority = 2  # neutral/por defecto
        if item.order_flow_signal == "strong_buy":
            order_flow_priority = 0  # strong_buy = mejor
        elif item.order_flow_signal == "buy":
            order_flow_priority = 1  # buy = bueno
        elif item.order_flow_signal == "sell":
            order_flow_priority = 3  # sell = malo
        elif item.order_flow_signal == "strong_sell":
            order_flow_priority = 4  # strong_sell = peor

        # 5. Bollinger position priority: below_lower (best) > between > above_upper (worst)
        bollinger_priority = 1  # between por defecto
        if item.bollinger_position == "below_lower":
            bollinger_priority = 0  # below_lower = mejor
        elif item.bollinger_position == "above_upper":
            bollinger_priority = 2  # above_upper = peor

        # 6. Short Interest priority: high (best) > elevated > normal > low (worst)
        short_interest_priority = 2  # normal por defecto
        if item.short_interest_signal == "high":
            short_interest_priority = 0  # high = mejor (potential short squeeze)
        elif item.short_interest_signal == "elevated":
            short_interest_priority = 1  # elevated = bueno
        elif item.short_interest_signal == "normal":
            short_interest_priority = 2  # normal = aceptable
        elif item.short_interest_signal == "low":
            short_interest_priority = 3  # low = menos atractivo

        # 7. Put/Call Ratio priority: bullish (best) > neutral > bearish (worst)
        put_call_priority = 1  # neutral por defecto
        if item.put_call_signal == "bullish":
            put_call_priority = 0  # bullish = mejor
        elif item.put_call_signal == "bearish":
            put_call_priority = 2  # bearish = peor

        # 8. Sector ETF Momentum priority: positive (best) > negative (worst)
        sector_momentum_priority = 1  # neutral por defecto
        if item.sector_etf_momentum is not None:
            if item.sector_etf_momentum > 0.05:
                sector_momentum_priority = 0  # fuerte momentum positivo = mejor
            elif item.sector_etf_momentum > 0:
                sector_momentum_priority = 1  # momentum positivo leve = bueno
            elif item.sector_etf_momentum < -0.05:
                sector_momentum_priority = 3  # fuerte momentum negativo = peor
            else:
                sector_momentum_priority = 2  # momentum negativo leve = malo

        # 9. News Sentiment priority: very_positive (best) > positive > neutral > negative > very_negative (worst)
        news_sentiment_priority = 2  # neutral por defecto
        if item.news_sentiment_label == "very_positive":
            news_sentiment_priority = 0  # very_positive = mejor
        elif item.news_sentiment_label == "positive":
            news_sentiment_priority = 1  # positive = bueno
        elif item.news_sentiment_label == "neutral":
            news_sentiment_priority = 2  # neutral = aceptable
        elif item.news_sentiment_label == "negative":
            news_sentiment_priority = 3  # negative = malo
        elif item.news_sentiment_label == "very_negative":
            news_sentiment_priority = 4  # very_negative = peor

        # 10. Momentum priority: positive (best) > negative (worst)
        momentum_priority = 1  # neutral por defecto
        if item.momentum is not None:
            if item.momentum > 0.05:
                momentum_priority = 0  # fuerte momentum positivo = mejor
            elif item.momentum > 0:
                momentum_priority = 1  # momentum positivo leve = bueno
            elif item.momentum < -0.05:
                momentum_priority = 3  # fuerte momentum negativo = peor
            else:
                momentum_priority = 2  # momentum negativo leve = malo

        # 11. Score (ya incluye indicadores técnicos y métricas profesionales)
        score = -(item.score if item.score is not None else 0.0)

        return (rsi_priority, ema_priority, rvol_priority, order_flow_priority, bollinger_priority,
                short_interest_priority, put_call_priority, sector_momentum_priority,
                news_sentiment_priority, momentum_priority, score, item.ticker)

    candidates.sort(key=_priority_key)
    results = candidates[:limit]

    print(f"[DEBUG] screen_earnings_opportunities: output_dir={output_dir}, results={len(results)}")
    if output_dir is not None:
        # Load config to pass to save_earnings_screener_report
        try:
            cfg = load_config()
            print(f"[DEBUG] Config loaded: {bool(cfg)}")
        except Exception as e:
            print(f"[DEBUG] Config load failed: {e}")
            cfg = None
        print(f"[DEBUG] About to call save_earnings_screener_report...")
        report_path = save_earnings_screener_report(results, output_dir, config=cfg)
        print(f"[DEBUG] save_earnings_screener_report returned: {report_path}")
        if report_path is not None:
            return results

    return results


def render_earnings_screener_report(
    candidates: Sequence[EarningsOpportunityCandidate],
    ai_summary: str | None = None,
) -> str:
    if not candidates:
        message = "No se encontraron oportunidades próximas a earnings."
        if ai_summary:
            return f"{message}\n\n## Análisis de IA\n\n{ai_summary}"
        return message

    lines = [
        "# Earnings Screener",
        "",
        "| Ticker | Company | Earnings | Days | Score | EPS Beat Rate | Revenue Beat Rate | Avg Next Day | Median Next Day | Best Next Day | Worst Next Day | Positive Rate | Obs | Revenue Growth | Momentum | Risk | Entry Target | Exit Target |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    for candidate in candidates:
        earnings_text = candidate.earnings_date.isoformat() if candidate.earnings_date is not None else "n/a"
        days_text = str(candidate.days_to_earnings) if candidate.days_to_earnings is not None else "n/a"
        eps = "n/a" if candidate.eps_beat_rate is None else f"{candidate.eps_beat_rate:.0%}"
        revenue = "n/a" if candidate.revenue_beat_rate is None else f"{candidate.revenue_beat_rate:.0%}"
        next_day = "n/a" if candidate.avg_next_day_return is None else f"{candidate.avg_next_day_return:+.1%}"
        median_next = "n/a" if candidate.median_next_day_return is None else f"{candidate.median_next_day_return:+.1%}"
        best_next = "n/a" if candidate.best_next_day_return is None else f"{candidate.best_next_day_return:+.1%}"
        worst_next = "n/a" if candidate.worst_next_day_return is None else f"{candidate.worst_next_day_return:+.1%}"
        positive = "n/a" if candidate.positive_next_day_rate is None else f"{candidate.positive_next_day_rate:.0%}"
        obs = "n/a" if candidate.num_earnings_observations is None else str(candidate.num_earnings_observations)
        revenue_growth = "n/a" if candidate.revenue_growth is None else f"{candidate.revenue_growth:+.1%}"
        momentum = "n/a" if candidate.momentum is None else f"{candidate.momentum:+.1%}"
        risk = "n/a" if candidate.volatility is None else f"{candidate.volatility:.1%}"
        entry_price = "n/a" if candidate.suggested_entry_price is None else f"${candidate.suggested_entry_price:.2f}"
        exit_price = "n/a" if candidate.suggested_exit_price is None else f"${candidate.suggested_exit_price:.2f}"
        lines.append(
            f"| {candidate.ticker} | {candidate.company_name} | {earnings_text} | {days_text} | {candidate.score:.0f} | {eps} | {revenue} | {next_day} | {median_next} | {best_next} | {worst_next} | {positive} | {obs} | {revenue_growth} | {momentum} | {risk} | {entry_price} | {exit_price} |"
        )

    lines.append("")
    lines.append("## Criterio de clasificación")
    lines.append("- STRONG_OPPORTUNITY: score >= 80")
    lines.append("- OPPORTUNITY: score >= 65")
    lines.append("- WATCH: score >= 45")
    lines.append("- LOW_OPPORTUNITY: score < 45")
    lines.append("")
    lines.append("## Precios Recomendados")
    lines.append("- **Entry Target**: Precio único con el que vale la pena comprar (disciplina de entrada)")
    lines.append("- **Exit Target**: Precio con el que debe vender si se alcanza durante el día (profit-taking)")
    lines.append("")
    lines.append("## Métricas Clave para Trading")
    lines.append("- **Avg Next**: Promedio de movimiento al día siguiente a earnings")
    lines.append("- **Median Next**: Mediana de movimiento (más robusta que promedio)")
    lines.append("- **Best/Worst**: Mejor y peor movimiento histórico")
    lines.append("- **Obs**: Número de observaciones históricas (más alto = más confiable)")
    lines.append("- **Pos Rate**: % de veces que el movimiento fue positivo")
    if ai_summary:
        lines.append("")
        lines.append("## Análisis de IA")
        lines.append(ai_summary.strip())
    return "\n".join(lines)


def render_earnings_screener_detail(candidate: EarningsOpportunityCandidate) -> str:
    lines: list[str] = []
    lines.append(f"Ticker: {candidate.ticker}")
    lines.append(f"Company: {candidate.company_name}")
    lines.append(f"Sector: {candidate.sector or 'n/a'}")
    lines.append(f"Market cap: {candidate.market_cap if candidate.market_cap is not None else 'n/a'}")
    lines.append(f"Next earnings: {candidate.earnings_date.isoformat() if candidate.earnings_date is not None else 'n/a'}")
    lines.append(f"Days to earnings: {candidate.days_to_earnings if candidate.days_to_earnings is not None else 'n/a'}")
    lines.append(f"SEC filing date: {candidate.sec_filing_date.isoformat() if candidate.sec_filing_date is not None else 'n/a'}")
    lines.append(f"SEC filing days: {candidate.sec_filing_days if candidate.sec_filing_days is not None else 'n/a'}")
    lines.append(f"Beat probability proxy: {candidate.beat_probability:.0%}" if candidate.beat_probability is not None else "Beat probability proxy: n/a")
    lines.append(f"Score: {candidate.score:.1f}")
    lines.append(f"Classification: {candidate.classification}")
    eps_beat = "n/a" if candidate.eps_beat_rate is None else f"{candidate.eps_beat_rate:.0%}"
    revenue_beat = "n/a" if candidate.revenue_beat_rate is None else f"{candidate.revenue_beat_rate:.0%}"
    avg_next = "n/a" if candidate.avg_next_day_return is None else f"{candidate.avg_next_day_return:+.1%}"
    positive_rate = "n/a" if candidate.positive_next_day_rate is None else f"{candidate.positive_next_day_rate:.0%}"
    revenue_growth = "n/a" if candidate.revenue_growth is None else f"{candidate.revenue_growth:+.1%}"
    eps_growth = "n/a" if candidate.eps_growth is None else f"{candidate.eps_growth:+.1%}"
    momentum = "n/a" if candidate.momentum is None else f"{candidate.momentum:+.1%}"
    volatility = "n/a" if candidate.volatility is None else f"{candidate.volatility:.1%}"
    exit_price = "n/a" if candidate.suggested_exit_price is None else f"{candidate.suggested_exit_price:.2f}"
    lines.append(f"EPS beat rate: {eps_beat}")
    lines.append(f"Revenue beat rate: {revenue_beat}")
    lines.append(f"Average next-day return: {avg_next}")
    lines.append(f"Positive next-day rate: {positive_rate}")
    lines.append(f"Revenue growth: {revenue_growth}")
    lines.append(f"EPS growth: {eps_growth}")
    lines.append(f"Momentum: {momentum}")
    lines.append(f"Volatility: {volatility}")
    lines.append(f"Suggested exit price: {exit_price}")
    return "\n".join(lines)


def save_earnings_screener_report(
    candidates: Sequence[EarningsOpportunityCandidate],
    output_dir: str | Path,
    config: dict[str, Any] | None = None,
) -> Path | None:
    print(f"[DEBUG] save_earnings_screener_report called with {len(candidates)} candidates")
    print(f"[DEBUG] Config passed: {bool(config)}")
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    report_path = directory / "earnings_screener_report.md"

    # ALWAYS call AI for analysis, even if no candidates passed the filter
    # The AI can provide insights about why there are no opportunities
    print(f"[DEBUG] About to call summarize_earnings_screener_with_ai...")
    ai_summary = summarize_earnings_screener_with_ai(
        candidates,
        risk_profile="aggressive",
        context_focus="corto plazo",
        config=config,  # Pass config explicitly
    )
    print(f"[DEBUG] AI summary received: {len(ai_summary)} chars")

    report_path.write_text(
        render_earnings_screener_report(candidates, ai_summary=ai_summary),
        encoding="utf-8",
    )
    print(f"[DEBUG] Report written to {report_path}")
    return report_path
