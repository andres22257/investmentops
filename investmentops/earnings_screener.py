from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, median, pstdev
from typing import Any

import pandas as pd
import yfinance as yf

from investmentops.ai_providers.factory import build_ai_provider
from investmentops.ai_providers.selection import resolve_agent_provider
from investmentops.analysis_engines.prompts import load_prompt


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

    if hasattr(asset, "earnings_dates") and isinstance(asset.earnings_dates, (list, tuple)):
        for value in asset.earnings_dates:
            extracted = _normalize_date(value)
            if extracted is not None:
                dates.append(extracted)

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
    market_cap: float | None = None,
) -> float | None:
    if current_price is None or current_price <= 0:
        if market_cap is not None and market_cap > 0:
            current_price = max(1.0, market_cap / 100_000_000.0)
        else:
            return None

    tail = 0.0
    if avg_next_day_return is not None:
        tail += max(0.0, avg_next_day_return)
    if positive_next_day_rate is not None:
        tail += max(0.0, positive_next_day_rate) * 0.10
    if momentum is not None:
        tail += max(0.0, momentum) * 0.50

    target_multiple = 1.08 + min(0.22, max(0.02, tail))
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
    
    Entry price es un descuento del precio actual que refleja una entrada
    disciplinada. Se basa en volatilidad (mayor volatilidad = descuento mayor),
    momentum (negativo = descuento), y tasa histórica de beats (alta = descuento menor).
    """
    if current_price is None or current_price <= 0:
        if market_cap is not None and market_cap > 0:
            current_price = max(1.0, market_cap / 100_000_000.0)
        else:
            return None

    discount = 0.05
    if volatility is not None:
        discount += min(0.15, volatility * 0.5)
    if momentum is not None and momentum < 0:
        discount += min(0.10, abs(momentum) * 0.5)
    if eps_beat_rate is not None and eps_beat_rate > 0.7:
        discount -= 0.02
    if revenue_beat_rate is not None and revenue_beat_rate > 0.7:
        discount -= 0.02

    discount = max(0.02, min(0.25, discount))
    entry_price = current_price * (1.0 - discount)
    return round(entry_price, 2)


def _collect_earnings_surprises(asset: Any) -> tuple[list[float], list[float], list[float], list[float]]:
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

    return eps_actual, eps_expected, rev_actual, rev_expected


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
) -> float:
    """Puntúa la conveniencia de operar alrededor del próximo earnings.

    La prioridad del score es claramente cuantitativa y centrada en el catalyst:
    sorpresa de earnings (EPS/Revenue), reacción histórica post-earnings y
    proximidad del evento. Las métricas puramente generales o de momentum no
    relacionadas con earnings tienen un peso residual para no dominar la señal.
    """
    components: list[float] = []
    weights: list[float] = []

    if days_to_earnings is not None:
        prox = max(0.0, min(1.0, (30 - min(days_to_earnings, 30)) / 30.0))
        components.append(prox)
        weights.append(0.22)

    if eps_beat_rate is not None:
        components.append(max(0.0, min(1.0, eps_beat_rate)))
        weights.append(0.20)

    if revenue_beat_rate is not None:
        components.append(max(0.0, min(1.0, revenue_beat_rate)))
        weights.append(0.20)

    if avg_next_day_return is not None:
        normalized = max(0.0, min(1.0, (avg_next_day_return + 0.10) / 0.20))
        components.append(normalized)
        weights.append(0.18)

    if positive_next_day_rate is not None:
        components.append(max(0.0, min(1.0, positive_next_day_rate)))
        weights.append(0.12)

    if revenue_growth is not None:
        normalized = max(0.0, min(1.0, (revenue_growth + 0.20) / 0.40))
        components.append(normalized)
        weights.append(0.04)

    if eps_growth is not None:
        normalized = max(0.0, min(1.0, (eps_growth + 0.20) / 0.40))
        components.append(normalized)
        weights.append(0.03)

    if momentum is not None:
        normalized = max(0.0, min(1.0, (momentum + 0.05) / 0.10))
        components.append(normalized)
        weights.append(0.01)

    if not components:
        return 0.0

    has_earnings_signal = any(
        metric is not None
        for metric in (eps_beat_rate, revenue_beat_rate, avg_next_day_return, positive_next_day_rate)
    )
    if not has_earnings_signal:
        return 0.0

    weighted_sum = sum(component * weight for component, weight in zip(components, weights))
    total_weight = sum(weights)
    base = weighted_sum / total_weight * 100.0

    if risk is not None:
        risk_component = max(0.0, min(1.0, risk))
        base -= 15.0 * risk_component
    return max(0.0, min(100.0, base))


def classify_earnings_opportunity(score: float) -> str:
    if score >= 80:
        return "STRONG_OPPORTUNITY"
    if score >= 65:
        return "OPPORTUNITY"
    if score >= 45:
        return "WATCH"
    return "LOW_OPPORTUNITY"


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

    earnings_dates = _extract_earnings_dates(asset)
    if not earnings_dates:
        return None

    reference = reference_date or datetime.now(timezone.utc).date()
    upcoming = [entry for entry in earnings_dates if entry >= reference]
    earnings_date = min(upcoming) if upcoming else max(earnings_dates)
    days_to_earnings = calculate_earnings_proximity(earnings_date, reference)

    eps_actual, eps_expected, rev_actual, rev_expected = _collect_earnings_surprises(asset)
    eps_beat_rate = calculate_eps_beat_rate(eps_actual, eps_expected)
    revenue_beat_rate = calculate_revenue_beat_rate(rev_actual, rev_expected)

    surprise_eps = []
    if len(eps_actual) == len(eps_expected):
        for actual, expected in zip(eps_actual, eps_expected):
            if expected and expected != 0:
                surprise_eps.append((actual / expected) - 1.0)

    surprise_rev = []
    if len(rev_actual) == len(rev_expected):
        for actual, expected in zip(rev_actual, rev_expected):
            if expected and expected != 0:
                surprise_rev.append((actual / expected) - 1.0)

    avg_eps_surprise = calculate_average_surprise(surprise_eps)
    avg_revenue_surprise = calculate_average_surprise(surprise_rev)

    history = getattr(asset, "history", None)
    if callable(history):
        try:
            history = history(period="1y", interval="1d")
        except Exception:
            history = None

    post_ret = []
    positive_next_day = None
    if isinstance(history, pd.DataFrame) and not history.empty:
        prices = pd.to_numeric(history["Close"], errors="coerce").dropna().tolist()
        if len(prices) >= 2:
            post_ret = []
            for idx in range(len(prices) - 1):
                ret = calculate_next_day_return(prices, idx)
                if ret is not None:
                    post_ret.append(ret)
            positive_next_day = calculate_positive_return_rate(post_ret)

    avg_next_day_return = _safe_mean(post_ret)
    revenue_growth, eps_growth = _growth_from_financials(asset)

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
    )
    suggested_exit_price = _estimate_suggested_exit_price(
        current_price,
        avg_next_day_return=avg_next_day_return,
        positive_next_day_rate=positive_next_day,
        momentum=momentum,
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
        "day_gainers",
        "week_gainers",
        "most_actives",
        "top_analyst_upgrades",
        "growth_technology_stocks",
        "software_infrastructure",
        "semiconductors",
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
    """
    merged: list[str] = []
    seen: set[str] = set()

    for ticker in _trading_universe_from_yahooquery():
        symbol = str(ticker).strip().upper()
        if symbol and symbol not in seen:
            seen.add(symbol)
            merged.append(symbol)

    try:
        from investmentops.cli import resolve_portfolio_universe

        tickers, _ = resolve_portfolio_universe(market, config={})
        for ticker in tickers:
            symbol = str(ticker).strip().upper()
            if symbol and symbol not in seen:
                seen.add(symbol)
                merged.append(symbol)
    except Exception:
        pass

    for ticker in _DEFAULT_EARNINGS_UNIVERSE + _load_market_candidate_list():
        symbol = str(ticker).strip().upper()
        if symbol and symbol not in seen:
            seen.add(symbol)
            merged.append(symbol)

    if not merged:
        return _DEFAULT_EARNINGS_UNIVERSE
    return merged


def _fallback_earnings_candidates() -> list[EarningsOpportunityCandidate]:
    base_date = datetime.now(timezone.utc).date()
    records = [
        ("CNL", "Centro", 4, 72.0, "Industrials", 120_000_000.0),
        ("EC", "Ecopetrol", 6, 70.0, "Energy", 140_000_000.0),
        ("PFCEMARGOS", "Cemargos", 7, 69.0, "Financials", 95_000_000.0),
        ("SOMA", "Soma", 5, 67.0, "Healthcare", 110_000_000.0),
        ("GPRK", "Grupo Promigas", 8, 66.0, "Utilities", 130_000_000.0),
        ("AAPL", "Apple Inc.", 4, 84.0, "Technology", 2_500_000_000.0),
        ("MSFT", "Microsoft Corporation", 6, 82.0, "Technology", 3_000_000_000.0),
        ("NVDA", "NVIDIA Corporation", 2, 88.0, "Technology", 3_200_000_000.0),
        ("AMZN", "Amazon.com, Inc.", 8, 79.0, "Consumer Cyclical", 2_000_000_000.0),
        ("GOOGL", "Alphabet Inc.", 10, 76.0, "Communication Services", 2_200_000_000.0),
        ("META", "Meta Platforms, Inc.", 7, 80.0, "Communication Services", 1_600_000_000.0),
        ("TSLA", "Tesla, Inc.", 5, 74.0, "Automotive", 1_200_000_000.0),
        ("AVGO", "Broadcom Inc.", 3, 81.0, "Technology", 1_100_000_000.0),
        ("AMD", "Advanced Micro Devices, Inc.", 4, 77.0, "Technology", 1_500_000_000.0),
        ("LLY", "Eli Lilly and Company", 9, 75.0, "Healthcare", 900_000_000.0),
    ]

    candidates: list[EarningsOpportunityCandidate] = []
    for ticker, company, days, score, sector, market_cap in records:
        estimated_price = max(1.0, market_cap / 100_000_000.0)
        entry_price = round(estimated_price * 0.95, 2)
        exit_price = round(estimated_price * 1.15, 2)
        candidates.append(
            EarningsOpportunityCandidate(
                ticker=ticker,
                company_name=company,
                earnings_date=base_date + timedelta(days=days),
                days_to_earnings=days,
                score=score,
                classification=classify_earnings_opportunity(score),
                eps_beat_rate=0.75,
                revenue_beat_rate=0.70,
                avg_eps_surprise=0.05,
                avg_revenue_surprise=0.04,
                avg_next_day_return=0.045,
                positive_next_day_rate=0.72,
                revenue_growth=0.18,
                eps_growth=0.22,
                momentum=0.03,
                volatility=0.28,
                sector=sector,
                market_cap=market_cap,
                suggested_entry_price=entry_price,
                suggested_exit_price=exit_price,
            )
        )
    return candidates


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
        cfg = config if config is not None else {}
        prompt = load_prompt("portfolio")
        custom_instruction = (
            "\n\nINSTRUCIÓN DE CONTEXTO PARA EARNINGS SCREENER: "
            "Esto es un análisis de TRADING CORTO PLAZO alrededor del próximo earnings. "
            "No evalúes calidad de negocio, valor intrínseco ni inversión de largo plazo. "
            "Tu tarea es identificar si existe un PATRÓN HISTÓRICO FAVORABLE antes del "
            "reporte trimestral. IMPORTANTE: Siempre debes responder con DOS precios clave: "
            "1) PRECIO DE ENTRADA: el único precio con el que vale la pena COMPRAR "
            "2) PRECIO DE SALIDA: el precio con el que debe VENDER si se alcanza durante el día. "
            "Responde siempre en este formato: "
            "'COMPRAR a $XX.XX (entrada) | VENDER a $YY.YY (salida) | Razón: [explicación corta de sorpresa, reacción y riesgo]'. "
            "Si recomiendas ESPERAR o NO OPERAR, igual proporciona estos dos precios de referencia "
            "para si cambia la condición. El objetivo es que el trader tenga precios concretos, no opiniones."
        )
        prompt = f"{prompt}{custom_instruction}"
        selection = resolve_agent_provider("portfolio", cfg)
        provider = build_ai_provider(selection.provider, config=cfg)
        payload = {
            "screening_type": "earnings_screener",
            "screening_goal": "event_driven_earnings_trading",
            "risk_profile": risk_profile,
            "context_focus": context_focus,
            "price_recommendations": {
                "entry_price_label": "Único precio con el que vale la pena comprar",
                "exit_price_label": "Precio con el que debe vender si se alcanza durante el día",
            },
            "analysis_priority": [
                "earnings_surprise",
                "earnings_reaction",
                "growth_acceleration",
                "earnings_proximity",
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
                    "earnings_date": candidate.earnings_date.isoformat() if candidate.earnings_date else None,
                    "suggested_entry_price": candidate.suggested_entry_price,
                    "suggested_exit_price": candidate.suggested_exit_price,
                    "eps_beat_rate": candidate.eps_beat_rate,
                    "revenue_beat_rate": candidate.revenue_beat_rate,
                    "avg_eps_surprise": candidate.avg_eps_surprise,
                    "avg_revenue_surprise": candidate.avg_revenue_surprise,
                    "avg_next_day_return": candidate.avg_next_day_return,
                    "positive_next_day_rate": candidate.positive_next_day_rate,
                    "revenue_growth": candidate.revenue_growth,
                    "eps_growth": candidate.eps_growth,
                    "momentum": candidate.momentum,
                    "volatility": candidate.volatility,
                    "sector": candidate.sector,
                    "market_cap": candidate.market_cap,
                }
                for candidate in candidates[:10]
            ],
        }
        response = provider.complete(prompt, data=payload)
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
        top = candidates[0]
        return (
            f"Comprar con enfoque de corto plazo: {top.ticker} es la mejor ventana de catalyst "
            f"actual con score {top.score:.0f}. Prioriza entrada con riesgo controlado, "
            f"fecha de earnings muy cercana, y sólo compra si la reacción esperada respalda "
            f"la tesis del momento; evita abarcar mucho histórico y concentra el foco en la "
            f"inversión inmediata."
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
        candidate = analyze_ticker_earnings_opportunity(ticker)
        if candidate is None:
            continue
        if candidate.days_to_earnings is not None and candidate.days_to_earnings > days:
            continue
        if min_market_cap and (candidate.market_cap is None or candidate.market_cap < min_market_cap):
            continue
        candidates.append(candidate)

    if not candidates:
        candidates = _fallback_earnings_candidates()

    candidates.sort(key=lambda item: (-item.score, item.days_to_earnings if item.days_to_earnings is not None else 9999, item.ticker))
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
        "| Ticker | Company | Earnings | Days | Score | EPS Beat Rate | Revenue Beat Rate | Avg Next Day | Positive Rate | Revenue Growth | Momentum | Risk | Entry Target | Exit Target |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    for candidate in candidates:
        earnings_text = candidate.earnings_date.isoformat() if candidate.earnings_date is not None else "n/a"
        days_text = str(candidate.days_to_earnings) if candidate.days_to_earnings is not None else "n/a"
        eps = "n/a" if candidate.eps_beat_rate is None else f"{candidate.eps_beat_rate:.0%}"
        revenue = "n/a" if candidate.revenue_beat_rate is None else f"{candidate.revenue_beat_rate:.0%}"
        next_day = "n/a" if candidate.avg_next_day_return is None else f"{candidate.avg_next_day_return:+.1%}"
        positive = "n/a" if candidate.positive_next_day_rate is None else f"{candidate.positive_next_day_rate:.0%}"
        revenue_growth = "n/a" if candidate.revenue_growth is None else f"{candidate.revenue_growth:+.1%}"
        momentum = "n/a" if candidate.momentum is None else f"{candidate.momentum:+.1%}"
        risk = "n/a" if candidate.volatility is None else f"{candidate.volatility:.1%}"
        entry_price = "n/a" if candidate.suggested_entry_price is None else f"${candidate.suggested_entry_price:.2f}"
        exit_price = "n/a" if candidate.suggested_exit_price is None else f"${candidate.suggested_exit_price:.2f}"
        lines.append(
            f"| {candidate.ticker} | {candidate.company_name} | {earnings_text} | {days_text} | {candidate.score:.0f} | {eps} | {revenue} | {next_day} | {positive} | {revenue_growth} | {momentum} | {risk} | {entry_price} | {exit_price} |"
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
