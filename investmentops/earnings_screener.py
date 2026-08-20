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


def _compute_enhanced_post_earnings_metrics(history: pd.DataFrame) -> dict[str, float | None]:
    """Calcula métricas mejoradas de reacción post-earnings."""
    if history is None or history.empty:
        return {}
    
    closes = pd.to_numeric(history["Close"], errors="coerce").dropna()
    if len(closes) < 6:  # Need at least 6 days for 5-day returns
        return {}
    
    # Calculate various return periods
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
    return_breakdown: bool = False,
) -> float | tuple[float, ScoreBreakdown]:
    """Puntúa la conveniencia de operar alrededor del próximo earnings.

    El score prioriza para trading de earnings en este orden:
    A. Probabilidad histórica de superar EPS/revenue estimates (ajustada por confianza)
    B. Tendencia de las sorpresas (no momentum de precio)
    C. Magnitud histórica de las sorpresas
    D. Reacción histórica posterior a earnings
    E. Crecimiento y aceleración del negocio
    F. Riesgo/volatilidad del evento
    G. Momentum actual (mínimo peso, no debe dominar)
    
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

    # A. Probabilidad histórica de superar expectativas (ajustada por confianza) - PRIORIDAD MÁXIMA
    # NUEVO: Más estricto - requiere beats >= 70% para obtener puntos
    if eps_beat_rate is not None and eps_beat_confidence is not None:
        # Combine beat rate with confidence - 100% beat rate with low confidence gets penalized
        # NUEVO: Penalizar beats < 70%
        if eps_beat_rate >= 0.70:
            adjusted_eps_beat = eps_beat_rate * (0.5 + 0.5 * eps_beat_confidence)
            score_val = max(0.0, min(1.0, adjusted_eps_beat))
            add_component("eps_beat_rate", score_val, 0.20)
        else:
            # Penalizar si beats < 70%
            score_val = max(0.0, min(1.0, eps_beat_rate * 0.5))  # Reducir puntos a la mitad
            add_component("eps_beat_rate_low", score_val, 0.10)  # Peso reducido
    else:
        mark_missing("eps_beat_rate")

    if revenue_beat_rate is not None and revenue_beat_confidence is not None:
        # NUEVO: Penalizar beats < 70%
        if revenue_beat_rate >= 0.70:
            adjusted_rev_beat = revenue_beat_rate * (0.5 + 0.5 * revenue_beat_confidence)
            score_val = max(0.0, min(1.0, adjusted_rev_beat))
            add_component("revenue_beat_rate", score_val, 0.15)
        else:
            # Penalizar si beats < 70%
            score_val = max(0.0, min(1.0, revenue_beat_rate * 0.5))  # Reducir puntos a la mitad
            add_component("revenue_beat_rate_low", score_val, 0.08)  # Peso reducido
    else:
        mark_missing("revenue_beat_rate")

    # B. Tendencia de las sorpresas (no momentum de precio) - ALTA PRIORIDAD
    if eps_trend_4 is not None:
        # Positive trend in surprises means company is improving
        trend_score = max(0.0, min(1.0, (eps_trend_4 + 0.02) / 0.10))
        add_component("eps_trend_4", trend_score, 0.10)
    else:
        mark_missing("eps_trend_4")
    
    if revenue_trend_4 is not None:
        trend_score = max(0.0, min(1.0, (revenue_trend_4 + 0.02) / 0.10))
        add_component("revenue_trend_4", trend_score, 0.08)
    else:
        mark_missing("revenue_trend_4")

    # Consistency streaks
    if eps_beat_streak_4 is not None and eps_beat_streak_4 >= 2:
        streak_score = min(1.0, eps_beat_streak_4 / 4.0)
        add_component("eps_beat_streak_4", streak_score, 0.05)
    else:
        mark_missing("eps_beat_streak_4")

    # C. Magnitud de las sorpresas - ALTA PRIORIDAD
    eps_surprise = median_eps_surprise if median_eps_surprise is not None else avg_eps_surprise
    rev_surprise = median_revenue_surprise if median_revenue_surprise is not None else avg_revenue_surprise
    
    if eps_surprise is not None:
        # Normalize surprises: -5% to +15% range mapped to 0-1
        normalized_eps = max(0.0, min(1.0, (eps_surprise + 0.05) / 0.20))
        add_component("eps_surprise", normalized_eps, 0.10)
    else:
        mark_missing("eps_surprise")
    
    if rev_surprise is not None:
        normalized_rev = max(0.0, min(1.0, (rev_surprise + 0.05) / 0.20))
        add_component("revenue_surprise", normalized_rev, 0.08)
    else:
        mark_missing("revenue_surprise")

    # D. Reacción histórica posterior a earnings - ALTA PRIORIDAD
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
        add_component("post_earnings_return", adjusted_return, 0.12)
    else:
        mark_missing("post_earnings_return")

    # Consistency of positive reactions (Positive Rate)
    if positive_next_day_rate is not None:
        add_component("positive_next_day_rate", max(0.0, min(1.0, positive_next_day_rate)), 0.08)
    else:
        mark_missing("positive_next_day_rate")

    # Sample size confidence (Obs) - reducir score si pocas observaciones
    # NUEVO: Más estricto - requiere >= 8 obs para buena confianza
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
        add_component("sample_size_confidence", sample_confidence, 0.08)  # Peso aumentado (antes: 0.05)
    else:
        mark_missing("sample_size_confidence")

    # Correlation surprise-reacción (bonus por evidencia de causalidad)
    if surprise_to_reaction_correlation is not None and surprise_to_reaction_correlation > 0.3:
        # Positive correlation gets bonus up to 0.15
        correlation_bonus = min(0.15, (surprise_to_reaction_correlation - 0.3) * 0.3)
        add_component("surprise_reaction_correlation", correlation_bonus, 0.04)
    else:
        mark_missing("surprise_reaction_correlation")

    # E. Crecimiento y aceleración del negocio - PRIORIDAD MEDIA
    # NUEVO: Más estricto - requiere growth >= 10% para obtener puntos
    if revenue_growth is not None:
        if revenue_growth >= 0.10:  # >= 10%
            normalized_rev_growth = max(0.0, min(1.0, (revenue_growth + 0.10) / 0.30))
            add_component("revenue_growth", normalized_rev_growth, 0.08)  # Peso aumentado (antes: 0.06)
        else:
            # Penalizar si growth < 10%
            normalized_rev_growth = max(0.0, min(1.0, revenue_growth * 0.5))
            add_component("revenue_growth_low", normalized_rev_growth, 0.04)  # Peso reducido
    else:
        mark_missing("revenue_growth")

    if eps_growth is not None:
        if eps_growth >= 0.10:  # >= 10%
            normalized_eps_growth = max(0.0, min(1.0, (eps_growth + 0.10) / 0.30))
            add_component("eps_growth", normalized_eps_growth, 0.07)  # Peso aumentado (antes: 0.05)
        else:
            # Penalizar si growth < 10%
            normalized_eps_growth = max(0.0, min(1.0, eps_growth * 0.5))
            add_component("eps_growth_low", normalized_eps_growth, 0.04)  # Peso reducido
    else:
        mark_missing("eps_growth")

    # F. Riesgo/volatilidad del evento - PRIORIDAD MEDIA
    if risk is not None:
        # Higher risk reduces score (but not eliminate opportunity)
        risk_component = max(0.0, min(1.0, risk))
        # This is applied as a penalty at the end, not as a component
    else:
        mark_missing("risk")

    # G. Momentum actual - PRIORIDAD BAJA (no debe dominar)
    if momentum is not None:
        # Much lower weight for momentum - max 3% of total score
        normalized_momentum = max(0.0, min(1.0, (momentum + 0.05) / 0.10))
        add_component("momentum", normalized_momentum, 0.03)
    else:
        mark_missing("momentum")

    # Proximidad del earnings (logístico, no predictivo)
    if days_to_earnings is not None and days_to_earnings <= 30:
        prox = max(0.0, min(1.0, (30 - days_to_earnings) / 30.0))
        add_component("days_to_earnings", prox, 0.04)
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

    # Require minimum evidence for meaningful score
    has_earnings_evidence = any(
        metric is not None
        for metric in (eps_beat_rate, revenue_beat_rate, post_earnings, positive_next_day_rate)
    )
    if not has_earnings_evidence:
        return 0.0

    # Calculate weighted score
    weighted_sum = sum(component * weight for component, weight in zip(components, weights))
    total_weight = sum(weights)
    base = weighted_sum / total_weight * 100.0

    # Apply risk penalty at the end
    if risk is not None:
        risk_component = max(0.0, min(1.0, risk))
        base -= 10.0 * risk_component  # Reduced from 15% to 10% penalty
    
    return max(0.0, min(100.0, base))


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
        av_api_key = cfg.get("data_providers", {}).get("technical", {}).get("api_key", "")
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
        enhanced_metrics = _compute_enhanced_post_earnings_metrics(history)
        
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
            post_ret_for_correlation = []
            for idx in range(len(prices) - 1):
                ret = calculate_next_day_return(prices, idx)
                if ret is not None:
                    post_ret_for_correlation.append(ret)
    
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
        "aggressive_small_caps",
        "day_gainers",
        "day_losers",
        "most_actives",
        "most_watched",
        "small_cap_gainers",
        "small_cap_losers",
        "small_cap_most_actives",
        "mid_cap_gainers",
        "mid_cap_losers",
        "mid_cap_most_actives",
        "high_growth_stocks",
        "growth_technology_stocks",
        "undervalued_growth_stocks",
        "undervalued_large_caps",
        "most_shorted_stocks",
        "high_short_interest",
        "high_beta_stocks",
        "high_volatility",
        "high_volume",
        "unusual_volume",
        "52_week_high",
        "52_week_low",
        "stocks_near_52_week_high",
        "stocks_near_52_week_low",
        "earnings_growth",
        "earnings_gainers",
        "earnings_losers",
        "earnings_surprises",
        "earnings_today",
        "earnings_this_week",
        "earnings_next_week",
        "upgrades_downgrades",
        "analyst_strong_buy",
        "analyst_upgrades",
        "price_target_upgrades",
        "most_institutionally_owned",
        "most_institutionally_bought",
        "most_institutionally_sold",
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
    """Fallback should not be used - return empty list to force real data calculation.
    
    This function was returning hardcoded fake data with identical statistics
    across different tickers, which caused the bug where all companies showed
    the same EPS Beat Rate, Revenue Beat Rate, etc.
    """
    return []


def summarize_earnings_screener_with_ai(
    candidates: Sequence[EarningsOpportunityCandidate],
    *,
    risk_profile: str = "aggressive",
    context_focus: str = "corto plazo",
    config: dict[str, Any] | None = None,
) -> str:
    if not candidates:
        return (
            "No hay candidatas suficientes para una conclusión de IA; la prioridad es "
            "mantener disciplina y esperar un catalyst claro de earnings."
        )
    try:
        cfg = config if config is not None else load_config()
        prompt = load_prompt("earnings_trading")  # NEW: Use trading-specific prompt for short-term analysis
        
        # Cargar portfolio actual del usuario
        portfolio = load_portfolio_profile(None, config=cfg)
        portfolio_holdings = {pos.ticker: pos for pos in portfolio.positions}
        
        custom_instruction = (
            "\n\nINSTRUCIÓN DE CONTEXTO PARA EARNINGS SCREENER - TRADING CORTO PLAZO: "
            "Este es un análisis de TRADING CORTO PLAZO alrededor del próximo earnings. "
            "NO evalúes calidad de negocio, valor intrínseco ni inversión de largo plazo. "
            "Tu tarea es identificar si existe un PATRÓN HISTÓRICO FAVORABLE antes del reporte trimestral. "
            "\n\nPRIORIDAD ABSOLUTA EN TU ANÁLISIS: "
            "1. **SOLO RECOMIENDA COMPRAR SI EL PATRÓN HISTÓRICO ES EXCEPCIONAL** - Debe tener score >= 80 (STRONG_OPPORTUNITY). "
            "2. **Muestra histórica suficiente es CRÍTICA** - NO recomiendas una empresa con num_earnings_observations < 8 como mejor oportunidad, aunque tenga 100% de beats. "
            "3. **Alta tasa de beats es NECESARIA** - EPS Beat Rate y Revenue Beat Rate deben ser >= 70% (no 60%). "
            "4. **Reacción post-earnings positiva y consistente** - Avg Next Day y Median Next deben ser >= 2%, Pos Rate debe ser >= 60%. "
            "5. **Crecimiento positivo es IMPORTANTE** - Revenue Growth y EPS Growth deben ser >= 10% si están disponibles. "
            "6. **Riesgo razonable** - No recomiendas empresas extremadamente volátiles sin evidencia fuerte. "
            "7. **Spread entry/exit suficiente** - La diferencia entre precio de entrada y salida debe ser >= 8% para justificar el riesgo. "
            "\n\nSI NO HAY SUFICIENTE EVIDENCIA (ESTO ES CRÍTICO): "
            "Si ninguna empresa cumple con TODOS estos criterios: "
            "- Score >= 80 (STRONG_OPPORTUNITY) "
            "- num_earnings_observations >= 8 "
            "- EPS Beat Rate >= 70% y Revenue Beat Rate >= 70% "
            "- Avg Next Day >= 2% y Median Next Day >= 2% "
            "- Pos Rate >= 60% "
            "- Revenue Growth >= 10% y EPS Growth >= 10% "
            "- Spread entry/exit >= 8% "
            "RECOMIENDA EXPLÍCITAMENTE 'ESPERAR - NO HAY OPORTUNIDADES SUFICIENTEMENTE FORTES' y explica por qué. "
            "ES MEJOR NO OPERAR QUE ARRIESGAR CAPITAL EN SETUP DÉBIL. "
            "\n\nFORMATO DE RESPUESTA (OBLIGATORIO): "
            "Si recomiendas comprar, responde con: "
            "1) QUÉ comprar: ticker específico de la mejor oportunidad "
            "2) CUÁNTAS acciones o FRACCIONES comprar (número exacto basado en precio actual y efectivo disponible) "
            "3) PRECIO DE ENTRADA EXACTO: el precio máximo al que vale la pena comprar antes del earnings (rango intradía) "
            "4) PRECIO DE SALIDA EXACTO: el precio al que cree que llegará la acción durante el día post-earnings (rango intradía) "
            "5) Fundamentación DETALLADA: usa Median Next Day, Best/Worst Next Day, analyst ratings, beats y growth para justificar precios "
            "Formato: 'COMPRAR [X.XX] acciones de [TICKER] a $XX.XX (entrada) | VENDER a $YY.YY (salida) | Razón: [explicación detallada de sorpresa, reacción, setup, riesgo y por qué justifica el spread >= 8%]'. "
            "Si recomiendas ESPERAR: 'ESPERAR - NO HAY OPORTUNIDADES SUFICIENTEMENTE FORTES | Mejor oportunidad: [ticker] con score [X] pero [razón específica: muestra < 8 / beats < 70% / reacción < 2% / spread < 8% / growth < 10%]'. "
            "\n\nIMPORTANTE SOBRE PRECIOS (MÁS ESTRICTO): "
            "- Entry price debe ser un precio INTRADÍA realista que pueda alcanzar antes del earnings "
            "- Exit price debe ser un precio INTRADÍA realista post-earnings basado en Median Next Day y Best Next Day "
            "- Usa analyst ratings (targetPrice, targetPriceUp, targetPriceDown) si están disponibles para ajustar precios "
            "- NO recomiendo comprar solo porque hay efectivo disponible "
            "- Solo recomienda comprar cuando el patrón histórico JUSTIFICA el riesgo al 100% "
            "- Si el spread entry/exit es < 8%, recomienda ESPERAR (no vale la pena el riesgo) "
            "- PUEDES COMPRAR FRACCIONES de acciones (0.5, 0.1, etc.) para usar mejor el efectivo disponible "
            "\n\nCONTEXTO DE TU PORTAFOLIO: "
            f"- Efectivo disponible: ${portfolio.cash:.2f} "
            f"- Número de posiciones actuales: {len(portfolio_holdings)} "
            f"- Perfil de riesgo: {portfolio.risk_profile} "
            "\n\nIMPORTANTE: SE MUY CONSERVADOR CON EL CAPITAL. "
            "NO recomiendas gastar todo el efectivo disponible. "
            "Para empresas donde ya tienes posiciones, considera si vale la pena PROMEDIAR (comprar más barato) o ESPERAR. "
            "\n\nMÉTRICAS VISIBLES EN EL REPORTE (ÚSALAS PARA TU ANÁLISIS): "
            "- Score: 0-100, basado en EPS beat, Revenue beat, reacción post-earnings, crecimiento. "
            "- EPS Beat / Rev Beat: % de veces que superó expectativas. "
            "- Avg Next / Median Next: Promedio y mediana de movimiento al día siguiente. "
            "- Best / Worst: Mejor y peor movimiento histórico. "
            "- Obs: Número de observaciones (más alto = más confiable). "
            "- Pos Rate: % de veces que el movimiento fue positivo. "
            "- Growth: Crecimiento de revenue. "
            "- Entry / Exit: Precios recomendados. "
            "\n\nCRÍTICO (NUEVOS UMBRALES MÁS ESTRICTOS): "
            "- NO recomiendas LOW_OPPORTUNITY (score < 45) como mejor oportunidad bajo ninguna circunstancia. "
            "- NO recomiendas WATCH (score < 65) como mejor oportunidad bajo ninguna circunstancia. "
            "- SOLO recomiendas OPPORTUNITY (score >= 65) si TIENE al menos 12 observaciones y beats >= 70%. "
            "- STRONG_OPPORTUNITY (score >= 80) debe ser priorizada sobre todas las demás. "
            "- Si SMALL CAP/MID CAP tiene Score comparable a LARGE CAPS (diferencia < 5 puntos), puede ser mejor oportunidad. "
            "- Si recomiendas Score bajo, EXPLÍCITAMENTE di que es ESPECULATIVA de alto riesgo. "
            "- Si Revenue Beat = n/a, di que no hay datos de revenue. "
            "- Si Obs < 8, di que la muestra es pequeña y reduce confianza. "
            "- Si Pos Rate < 60%, di que es una señal DÉBIL. "
            "- Si Avg Next < 2%, di que el movimiento es mínimo. "
            "- Si spread entry/exit < 8%, di que no vale la pena el riesgo. "
        )
        prompt = f"{prompt}{custom_instruction}"
        # Try to use portfolio agent, fallback to default if not configured
        try:
            selection = resolve_agent_provider("portfolio", cfg)
        except Exception:
            # If portfolio agent is not configured, try to use default provider
            from investmentops.ai_providers.selection import AgentProviderSelectionError
            try:
                cfg_default = cfg if cfg else {}
                provider_name = cfg_default.get("ai_providers", {}).get("default", {}).get("provider")
                if provider_name:
                    selection = type('obj', (object,), {'provider': provider_name})()
                else:
                    raise AgentProviderSelectionError("No default provider configured")
            except Exception:
                raise
        provider = build_ai_provider(selection.provider, config=cfg)
        payload = {
            "screening_type": "earnings_screener",
            "screening_goal": "event_driven_earnings_trading",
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
                "earnings_surprise",
                "earnings_reaction",
                "earnings_proximity",
                "beat_probability",
                "growth_acceleration",
                "momentum_secondary",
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
                }
                for candidate in candidates[:10]
            ],
        }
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
    except Exception:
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
        
        # Provide conservative message that respects score categories
        if best.classification == "LOW_OPPORTUNITY":
            reason = f"score bajo ({best.score:.0f})"
            if small_sample:
                reason += f", muestra pequeña ({obs} obs)"
            return (
                f"IA no disponible. La mejor oportunidad estadística es {best.ticker} con {reason}. "
                f"Requiere análisis manual antes de operar. "
                f"EPS Beat: {eps_beat}, Rev Beat: {rev_beat}, "
                f"Avg Next: {avg_next}, Median Next: {median_next}, Pos Rate: {pos_rate}, "
                f"Obs: {obs}, Growth: {growth}. "
                f"Entry: {entry}, Exit: {exit}."
            )
        elif small_sample:
            return (
                f"IA no disponible. La mejor oportunidad estadística es {best.ticker} con score {best.score:.0f} ({best.classification}) "
                f"PERO muestra histórica muy pequeña ({obs} obs). No se recomienda operar sin más evidencia. "
                f"EPS Beat: {eps_beat}, Rev Beat: {rev_beat}, "
                f"Avg Next: {avg_next}, Median Next: {median_next}, Pos Rate: {pos_rate}, "
                f"Obs: {obs}, Growth: {growth}. "
                f"Entry: {entry}, Exit: {exit}."
            )
        else:
            return (
                f"IA no disponible. La mejor oportunidad estadística es {best.ticker} con score {best.score:.0f} ({best.classification}). "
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
        if candidate.days_to_earnings is not None and candidate.days_to_earnings > days:
            continue
        if min_market_cap and (candidate.market_cap is None or candidate.market_cap < min_market_cap):
            continue
        candidates.append(candidate)

    if not candidates:
        candidates = _fallback_earnings_candidates()

    def _priority_key(item: EarningsOpportunityCandidate) -> tuple[int, float, int, str]:
        filing_gap = item.sec_filing_days if item.sec_filing_days is not None else (item.days_to_earnings if item.days_to_earnings is not None else 9999)
        beat_prob = item.beat_probability if item.beat_probability is not None else 0.0
        return (filing_gap, -beat_prob, -(item.score if item.score is not None else 0.0), item.ticker)

    candidates.sort(key=_priority_key)
    results = candidates[:limit]

    if output_dir is not None:
        report_path = save_earnings_screener_report(results, output_dir)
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
) -> Path | None:
    if not candidates:
        return None
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    report_path = directory / "earnings_screener_report.md"
    ai_summary = summarize_earnings_screener_with_ai(
        candidates,
        risk_profile="aggressive",
        context_focus="corto plazo",
    )
    report_path.write_text(
        render_earnings_screener_report(candidates, ai_summary=ai_summary),
        encoding="utf-8",
    )
    return report_path
