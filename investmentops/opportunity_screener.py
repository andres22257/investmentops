"""Screener de oportunidades de corto/mediano plazo (menos de un ano)."""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from math import isfinite
from typing import Any

import numpy as np
import pandas as pd
import yfinance as yf

from investmentops.ai_providers.factory import build_ai_provider
from investmentops.ai_providers.selection import resolve_agent_provider
from investmentops.analysis_engines.prompts import load_prompt
from investmentops.config import load_config
from investmentops.data_layer.portfolio import load_portfolio_profile
from investmentops.screening import passes_min_price
from investmentops.data_providers.statistics_fallback import (
    fetch_company_statistics,
    get_statistics_source,
    get_statistics_value,
)


@dataclass(frozen=True)
class OpportunityCandidate:
    ticker: str
    company_name: str
    current_price: float | None
    score: float
    classification: str
    horizon_days: int | None
    entry_target: float | None
    exit_target: float | None
    extended_target: float | None
    risk_exit: float | None
    thesis_exit: str
    expected_return: float | None
    expected_risk: float | None
    data_confidence: float
    missing_metrics: tuple[str, ...] = ()
    metrics: dict[str, Any] = field(default_factory=dict)


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if isfinite(result) else None


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))


def _positive_return_score(value: float | None, low: float = -0.10, high: float = 0.20) -> float | None:
    if value is None:
        return None
    return _clamp((value - low) / (high - low))


def _relative_score(value: float | None, low: float = -0.15, high: float = 0.15) -> float | None:
    return _positive_return_score(value, low, high)


def _volatility_fit_score(value: float | None) -> float | None:
    if value is None:
        return None
    if value <= 0.04:
        return _clamp(value / 0.04)
    return _clamp(1.0 - ((value - 0.04) / 0.12))


def _valuation_score(value: float | None, *, anchor: float) -> float | None:
    """Mapea un múltiplo a [0,1] de forma suave y diferenciable.

    A diferencia del mapeo lineal anterior, un múltiplo en el rango "normal"
    no colapsa a 0.0: `1/(1 + value/anchor)` puntúa PE 5 ≈ 0.75, PE 15 ≈ 0.5
    y PE 30 ≈ 0.33 con anchor=15, sin favorecer solo a empresas muy baratas.
    """
    if value is None or value <= 0:
        return None
    return _clamp(1.0 / (1.0 + float(value) / anchor))


def _debt_score(value: float | None) -> float | None:
    """Puntúa deuda/patrimonio: 0 = mejor, niveles altos penalizan suavemente."""
    if value is None:
        return None
    if value < 0:
        return 0.1  # patrimonio negativo: salud financiera pobre
    return _clamp(1.0 / (1.0 + float(value) / 1.5))


def _reward_to_risk_score(value: float | None) -> float | None:
    """Mapea reward/risk a [0,1]: 0.5→0, 1.0→0.5, 1.5+→1.0.

    Para una operación "hormiga" (objetivo ~5% con stop controlado), un
    reward/risk bajo (<1) indica que el stop es proporcionalmente ancho (alta
    volatilidad) y que el objetivo pequeño no compensa el riesgo. Esta
    categoría es la que más diferencia los setups de calidad de los ruidosos.
    """
    if value is None:
        return None
    return _clamp((float(value) - 0.5) / 1.0)


def _convert_history_to_usd(history: pd.DataFrame, currency: str | None) -> pd.DataFrame:
    """Convierte OHLC de la moneda local a USD para no mezclar unidades.

    yfinance entrega `Close/High/Low/Open` en la moneda del listado (ej. EUR
    para tickers `.F`, CHF/ILS para cross-listings). Sin conversión, un precio
    en moneda extranjera se reporta como USD y distorsiona ranking y niveles.
    """
    if history is None or history.empty:
        return history
    if not currency or str(currency).strip().upper() == "USD":
        return history
    try:
        from investmentops.data_layer.normalization import _fetch_fx_rate

        rate = _fetch_fx_rate(str(currency), "USD")
    except Exception:
        rate = None
    if not rate or rate <= 0:
        return history
    converted = history.copy()
    for column in ("Open", "High", "Low", "Close"):
        if column in converted.columns:
            converted[column] = pd.to_numeric(converted[column], errors="coerce") * float(rate)
    return converted


def _normalize_company_name(value: str | None) -> str | None:
    """Normaliza un nombre de empresa para agrupar cross-listings duplicados."""
    if not value:
        return None
    text = str(value).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = " ".join(text.split())
    # yfinance a veces añade una letra residual de clase ("... Inc.     R")
    # o "Right"; se eliminan de forma iterativa para que cross-listings del
    # mismo emisor (ZSV.F/SSRM, ZP1.F/ARMN, ZZG.F/III) normalicen igual.
    suffixes = (
        " sponsored adr",
        " adr",
        " right",
        " inc",
        " corp",
        " corporation",
        " ltd",
        " limited",
        " plc",
        " sa",
        " s a",
        " ag",
        " r",
        " b",
        " a",
    )
    changed = True
    while changed:
        changed = False
        for suffix in suffixes:
            if text.endswith(suffix):
                text = text[: -len(suffix)].rstrip()
                changed = True
                break
    return text or None


def calculate_recovery_metrics(closes: Iterable[float]) -> dict[str, float | None]:
    """Calcula drawdown y calidad de recuperación desde una serie de cierres."""
    prices = np.asarray([float(value) for value in closes if _number(value) and float(value) > 0])
    if len(prices) < 2:
        return {"drawdown": None, "distance_from_peak": None, "recovery_from_low": None, "peak": None}
    running_peak = np.maximum.accumulate(prices)
    drawdowns = prices / running_peak - 1.0
    peak = float(running_peak[-1])
    trough_index = int(np.argmin(prices))
    trough = float(prices[trough_index])
    recovery = (float(prices[-1]) / trough - 1.0) if trough > 0 else None
    return {
        "drawdown": float(drawdowns[-1]),
        "distance_from_peak": float(prices[-1] / peak - 1.0) if peak > 0 else None,
        "recovery_from_low": recovery,
        "peak": peak,
    }


def calculate_technical_snapshot(history: pd.DataFrame) -> dict[str, Any]:
    """Calcula señales compactas para una operación, sin depender de earnings."""
    if history is None or history.empty or "Close" not in history:
        return {}
    closes = history["Close"].dropna().astype(float)
    volumes = history["Volume"].dropna().astype(float) if "Volume" in history else pd.Series(dtype=float)
    if len(closes) < 30:
        return {"observations": len(closes)}
    returns = closes.pct_change().dropna()
    sma20 = float(closes.tail(20).mean())
    sma50 = float(closes.tail(50).mean()) if len(closes) >= 50 else None
    sma200 = float(closes.tail(200).mean()) if len(closes) >= 200 else None
    atr = float((history["High"] - history["Low"]).tail(14).mean()) if {"High", "Low"}.issubset(history) else None
    recent_volume = float(volumes.tail(5).mean()) if len(volumes) >= 5 else None
    normal_volume = float(volumes.tail(30).median()) if len(volumes) >= 30 else None
    recovery = calculate_recovery_metrics(closes)
    current = float(closes.iloc[-1])
    momentum = {days: (current / float(closes.iloc[-days - 1]) - 1.0) if len(closes) > days else None for days in (20, 60, 120)}
    volatility = float(returns.tail(60).std() * np.sqrt(252)) if len(returns) >= 20 else None
    rsi = None
    if len(closes) >= 15:
        delta = closes.diff()
        gains = delta.clip(lower=0).tail(14).mean()
        losses = (-delta.clip(upper=0)).tail(14).mean()
        rsi = 100.0 if losses == 0 else float(100 - (100 / (1 + gains / losses)))
    return {
        "current_price": current,
        "observations": len(closes),
        "momentum_20d": momentum[20],
        "momentum_60d": momentum[60],
        "momentum_120d": momentum[120],
        "sma20": sma20,
        "sma50": sma50,
        "sma200": sma200,
        "trend_bullish": bool(current > sma20 and (sma50 is None or current > sma50)),
        "atr14": atr,
        "volatility": volatility,
        "rsi14": rsi,
        "volume_ratio": (recent_volume / normal_volume) if recent_volume and normal_volume else None,
        "average_dollar_volume": float(volumes.tail(30).mean() * current) if len(volumes) >= 30 else None,
        **recovery,
    }


def calculate_data_confidence(metrics: dict[str, Any]) -> tuple[float, tuple[str, ...]]:
    """Califica cada dimensión de evidencia con crédito parcial (0..1).

    La confianza binaria anterior daba 1.00 a casi todo el universo líquido y
    no discriminaba. Aquí cada bloque aporta según la cantidad/calidad de datos
    realmente presente, y se limita a 0.95 para no afirmar certeza total.
    """
    observations = int(metrics.get("observations") or 0)
    price_history = 1.0 if observations >= 250 else 0.7 if observations >= 120 else 0.4 if observations >= 60 else 0.0

    sma20 = metrics.get("sma20") is not None
    sma50 = metrics.get("sma50") is not None
    trend = 1.0 if sma20 and sma50 else 0.5 if sma20 else 0.0

    has_vol = metrics.get("volatility") is not None
    has_atr = metrics.get("atr14") is not None
    risk = 1.0 if has_vol and has_atr else 0.5 if (has_vol or has_atr) else 0.0

    growth_count = sum(1 for key in ("revenue_growth", "earnings_growth") if metrics.get(key) is not None)
    growth = {2: 1.0, 1: 0.5, 0: 0.0}[growth_count]

    valuation_count = sum(1 for key in ("forward_pe", "price_to_sales", "price_to_book") if metrics.get(key) is not None)
    valuation = {3: 1.0, 2: 0.75, 1: 0.4, 0: 0.0}[valuation_count]

    # Un catalizador real (evento de calendario/earnings) vale más que solo
    # noticias genéricas, que a su vez valen más que no tener nada.
    catalyst = (
        1.0 if metrics.get("has_calendar_event")
        else 0.5 if (metrics.get("has_news") or metrics.get("catalyst_count", 0) > 0)
        else 0.0
    )

    components = {
        "price_history": price_history,
        "trend": trend,
        "risk": risk,
        "growth": growth,
        "valuation": valuation,
        "catalyst": catalyst,
    }
    missing = tuple(name for name, value in components.items() if value == 0.0)
    confidence = sum(components.values()) / len(components)
    return min(confidence, 0.95), missing


def calculate_opportunity_score(metrics: dict[str, Any]) -> tuple[float, dict[str, float]]:
    """Calcula score por categorias; las metricas ausentes no se tratan como senal positiva."""
    categories: dict[str, tuple[float, ...]] = {
        "momentum_trend": tuple(value for value in (
            _relative_score(_number(metrics.get("momentum_20d"))),
            _relative_score(_number(metrics.get("momentum_60d"))),
            1.0 if metrics.get("trend_bullish") else 0.0 if metrics.get("trend_bullish") is False else None,
        ) if value is not None),
        "recovery": tuple(value for value in (
            _relative_score(_number(metrics.get("recovery_from_low")), 0.0, 0.50),
            _relative_score(_number(metrics.get("drawdown")), -0.60, 0.0),
        ) if value is not None),
        "volatility_fit": tuple(value for value in (
            _relative_score(_number(metrics.get("volume_ratio")), 0.5, 2.5),
            _volatility_fit_score(_number(metrics.get("atr14_pct"))),
        ) if value is not None),
        "trade_quality": tuple(value for value in (
            _reward_to_risk_score(_number(metrics.get("reward_to_risk"))),
        ) if value is not None),
        "growth": tuple(value for value in (_relative_score(_number(metrics.get("revenue_growth"))), _relative_score(_number(metrics.get("earnings_growth")))) if value is not None),
        "valuation": tuple(value for value in (
            _valuation_score(_number(metrics.get("forward_pe")), anchor=15.0),
            _valuation_score(_number(metrics.get("price_to_sales")), anchor=2.0),
        ) if value is not None),
        "catalyst": tuple(value for value in (_relative_score(_number(metrics.get("catalyst_score")), 0.0, 1.0),) if value is not None),
        "financial_health": tuple(value for value in (
            _relative_score(_number(metrics.get("net_margin")), -0.30, 0.30),
            _debt_score(_number(metrics.get("debt_to_equity"))),
        ) if value is not None),
    }
    weights = {"momentum_trend": 0.18, "recovery": 0.10, "volatility_fit": 0.18, "trade_quality": 0.12, "growth": 0.10, "valuation": 0.12, "catalyst": 0.10, "financial_health": 0.10}
    category_scores = {name: sum(values) / len(values) for name, values in categories.items() if values}
    available_weight = sum(weights[name] for name in category_scores)
    base = sum(category_scores[name] * weights[name] for name in category_scores) / available_weight if available_weight else 0.0
    confidence, _ = calculate_data_confidence(metrics)
    return round(100.0 * base * (0.65 + 0.35 * confidence), 2), category_scores


def calculate_trade_levels(metrics: dict[str, Any], *, target_pct: float = 0.05, extended_pct: float = 0.10) -> dict[str, float | None]:
    price = _number(metrics.get("current_price"))
    if price is None or price <= 0:
        return {"entry_target": None, "exit_target": None, "extended_target": None, "risk_exit": None}
    atr = _number(metrics.get("atr14")) or price * 0.03
    support = _number(metrics.get("sma20")) or price
    entry = price if price <= support * 1.03 else max(support, price - atr)
    exit_target = max(price * (1.0 + target_pct), min(price * (1.0 + extended_pct), price + max(atr * 2.0, price * target_pct)))
    risk_exit = max(0.01, entry - max(atr * 1.5, entry * 0.05))
    return {"entry_target": round(entry, 2), "exit_target": round(exit_target, 2), "extended_target": round(price * (1.0 + extended_pct), 2), "risk_exit": round(risk_exit, 2)}


def classify_opportunity(score: float, *, expected_return: float | None, data_confidence: float) -> str:
    if expected_return is None or expected_return < 0.05 or data_confidence < 0.30:
        return "NO_TRADE"
    if score >= 80:
        return "STRONG_OPPORTUNITY"
    if score >= 60:
        return "OPPORTUNITY"
    return "WATCH"


def calculate_trade_quality(
    *,
    entry_target: float | None,
    exit_target: float | None,
    risk_exit: float | None,
) -> dict[str, float | None]:
    """Calcula riesgo y recompensa de la operación, no de la volatilidad anual."""
    if entry_target is None or exit_target is None or risk_exit is None or entry_target <= 0:
        return {"risk_to_stop_pct": None, "reward_to_risk": None}
    risk = entry_target - risk_exit
    reward = exit_target - entry_target
    if risk <= 0 or reward <= 0:
        return {"risk_to_stop_pct": None, "reward_to_risk": None}
    return {
        "risk_to_stop_pct": round(risk / entry_target, 4),
        "reward_to_risk": round(reward / risk, 4),
    }


def _favorable_category_count(category_scores: dict[str, float]) -> int:
    return sum(score >= 0.5 for score in category_scores.values())


def analyze_opportunity_ticker(ticker: str, *, config: dict[str, Any] | None = None) -> OpportunityCandidate | None:
    """Enriquece un ticker con históricos y estadísticas con fallback por campo."""
    symbol = str(ticker).strip().upper()
    if not symbol:
        return None
    try:
        asset = yf.Ticker(symbol)
        history = asset.history(period="2y", auto_adjust=False)
        info = asset.info or {}
    except Exception:
        return None
    currency = (info or {}).get("currency") or (info or {}).get("financialCurrency")
    history = _convert_history_to_usd(history, currency)
    metrics = calculate_technical_snapshot(history)
    if not metrics.get("current_price"):
        return None
    cfg = (config or {}).get("opportunity_screener", {})
    statistics = fetch_company_statistics(symbol, config=config)
    info_keys = {
        "revenue_growth": "revenueGrowth",
        "earnings_growth": "earningsGrowth",
        "forward_pe": "forwardPE",
        "price_to_sales": "priceToSalesTrailing12Months",
        "price_to_book": "priceToBook",
        "net_margin": "profitMargins",
        "debt_to_equity": "debtToEquity",
        "market_cap": "marketCap",
    }
    statistic_keys = {
        "forward_pe": "forward_pe",
        "price_to_book": "price_to_book",
        "net_margin": "profit_margins",
        "debt_to_equity": "debt_to_equity",
        "market_cap": "market_cap",
    }
    for key, info_key in info_keys.items():
        value = get_statistics_value(statistics, statistic_keys[key]) if key in statistic_keys else None
        metrics[key] = value if value is not None else _number(info.get(info_key))
        source = get_statistics_source(statistics, statistic_keys[key]) if key in statistic_keys else None
        metrics[f"{key}_source"] = source or ("yfinance" if metrics[key] is not None else None)
    metrics["sector"] = info.get("sector")
    # market_cap de yfinance viene en la moneda del listado; convertirlo a USD
    # evita clasificar mal el bucket (small/mid/large) de tickers extranjeros.
    if metrics.get("market_cap_source") == "yfinance" and metrics.get("market_cap") is not None:
        if currency and str(currency).strip().upper() != "USD":
            try:
                from investmentops.data_layer.normalization import _convert_amount_to_usd

                metrics["market_cap"] = _convert_amount_to_usd(metrics.get("market_cap"), currency)
            except Exception:
                pass
    market_cap = metrics.get("market_cap")
    metrics["market_cap_bucket"] = (
        "small" if market_cap is not None and market_cap < 2_000_000_000
        else "mid" if market_cap is not None and market_cap < 10_000_000_000
        else "large" if market_cap is not None
        else None
    )
    metrics["catalyst_count"] = 0
    metrics["catalyst_score"] = 0.0
    metrics["has_calendar_event"] = False
    metrics["has_news"] = False
    metrics["recent_news_items"] = []
    try:
        # `asset.calendar` suele ser un dict vacío `{}` cuando no hay evento;
        # solo contar un catalizador cuando realmente haya información.
        if asset.calendar:
            metrics["catalyst_count"] += 1
            metrics["has_calendar_event"] = True
            metrics["catalyst_score"] = max(metrics["catalyst_score"], 0.6)
    except Exception:
        pass
    try:
        if isinstance(asset.news, list) and asset.news:
            metrics["catalyst_count"] += min(len(asset.news), 3)
            metrics["has_news"] = True
            metrics["catalyst_score"] = max(metrics["catalyst_score"], 0.3)
            metrics["recent_news_items"] = [
                {
                    "title": str(item.get("title") or item.get("content", {}).get("title") or ""),
                    "summary": str(item.get("summary") or item.get("content", {}).get("summary") or ""),
                    "publisher": str(item.get("publisher") or item.get("content", {}).get("provider", {}).get("displayName") or ""),
                    "published": item.get("providerPublishTime") or item.get("content", {}).get("pubDate"),
                }
                for item in asset.news[:3]
                if isinstance(item, dict)
            ]
    except Exception:
        pass
    price = metrics["current_price"]
    if metrics.get("atr14") and price:
        metrics["atr14_pct"] = metrics["atr14"] / price
    levels = calculate_trade_levels(
        metrics,
        target_pct=float(cfg.get("target_pct", 0.05) or 0.05),
        extended_pct=float(cfg.get("extended_target_pct", 0.10) or 0.10),
    )
    expected_return = (levels["exit_target"] / levels["entry_target"] - 1.0) if levels["entry_target"] and levels["exit_target"] else None
    trade_quality = calculate_trade_quality(
        entry_target=levels["entry_target"],
        exit_target=levels["exit_target"],
        risk_exit=levels["risk_exit"],
    )
    metrics.update(trade_quality)
    score, category_scores = calculate_opportunity_score(metrics)
    confidence, missing = calculate_data_confidence(metrics)
    metrics["favorable_category_count"] = _favorable_category_count(category_scores)
    metrics["buy_eligible"] = bool(
        expected_return is not None
        and expected_return >= float(cfg.get("minimum_expected_return", 0.05) or 0.05)
        and metrics["reward_to_risk"] is not None
        and metrics["reward_to_risk"] >= float(cfg.get("minimum_reward_to_risk", 0.75) or 0.75)
        and confidence >= float(cfg.get("minimum_buy_confidence", 0.50) or 0.50)
        and metrics["favorable_category_count"] >= int(cfg.get("minimum_favorable_categories", 3) or 3)
    )
    classification = classify_opportunity(score, expected_return=expected_return, data_confidence=confidence)
    metrics.update(category_scores)
    return OpportunityCandidate(symbol, str(info.get("longName") or info.get("shortName") or symbol), price, score, classification, 120, levels["entry_target"], levels["exit_target"], levels["extended_target"], levels["risk_exit"], "salida si se rompe la tendencia con volumen o cambia el catalizador", expected_return, metrics.get("volatility"), confidence, missing, metrics)


def screen_opportunity_candidates(
    tickers: Iterable[str],
    *,
    limit: int = 20,
    target_pct: float = 0.05,
    config: dict[str, Any] | None = None,
) -> list[OpportunityCandidate]:
    cfg = (config or {}).get("opportunity_screener", {})
    target_pct = float(cfg.get("target_pct", target_pct) or target_pct)
    minimum_dollar_volume = float(cfg.get("minimum_average_dollar_volume", 0) or 0)
    max_annualized_volatility = float(cfg.get("max_annualized_volatility", 0.65) or 0.65)
    limit = min(max(1, int(limit)), int(cfg.get("max_candidates_in_report", 30) or 30), 30)
    candidates = []
    for ticker in dict.fromkeys(str(value).strip().upper() for value in tickers if str(value).strip()):
        try:
            candidate = analyze_opportunity_ticker(ticker, config=config)
        except Exception:
            # Un error transitorio de red (p. ej. curl_cffi HTTP/2) en un solo
            # ticker no debe tumbar el screener completo.
            continue
        if candidate is not None and candidate.classification != "NO_TRADE":
            if minimum_dollar_volume and (candidate.metrics.get("average_dollar_volume") or 0) < minimum_dollar_volume:
                continue
            volatility = candidate.metrics.get("volatility")
            if max_annualized_volatility and volatility is not None and volatility > max_annualized_volatility:
                continue
            # Filtro de precio mínimo: descarta penny stocks para no rankear
            # empresas micro con datos poco fiables.
            if not passes_min_price(candidate.current_price, config):
                continue
            candidates.append(candidate)

    candidates.sort(key=lambda item: (-item.score, item.ticker))
    # Eliminar cross-listings del mismo negocio (ej. ZYD.F / ZYDUSLIFE, ZUR.TA /
    # ZURN): se conserva la aparición de mayor score.
    deduplicated: list[OpportunityCandidate] = []
    seen_companies: set[str] = set()
    for candidate in candidates:
        normalized_name = _normalize_company_name(candidate.company_name)
        if normalized_name is not None:
            if normalized_name in seen_companies:
                continue
            seen_companies.add(normalized_name)
        deduplicated.append(candidate)
    return deduplicated[:limit]


def resolve_opportunity_universe(*, config: dict[str, Any] | None = None) -> list[str]:
    """Obtiene un universo de mercado propio para este screener."""
    from investmentops.data_providers.yfinance_screener import get_combined_universe

    screener_cfg = (config or {}).get("opportunity_screener", {})
    return get_combined_universe(
        config=config,
        limit_per_screener=int(screener_cfg.get("universe_limit_per_screener", 250) or 250),
        profile="opportunity",
    )


def build_opportunity_ai_payload(
    candidates: Iterable[OpportunityCandidate],
    *,
    portfolio: Any,
) -> dict[str, Any]:
    """Construye el contrato compacto que recibe el agente de oportunidades."""
    rows = list(candidates)[:30]
    portfolio_cfg = {
        "cash_available": portfolio.cash,
        "cash_buffer": portfolio.cash_buffer,
        "deployable_cash": max(0.0, portfolio.cash - portfolio.cash_buffer),
        "risk_profile": portfolio.risk_profile,
        "max_position_pct": portfolio.max_position_pct,
        "max_position_amount": (
            round(max(0.0, portfolio.cash - portfolio.cash_buffer) * portfolio.max_position_pct, 2)
            if portfolio.max_position_pct is not None
            else None
        ),
        "held_tickers": [position.ticker for position in portfolio.positions],
        "holdings": [
            {
                "ticker": position.ticker,
                "shares": position.shares,
                "average_cost": position.average_cost,
            }
            for position in portfolio.positions
        ],
    }
    opportunities = []
    for candidate in rows:
        opportunities.append({
            "ticker": candidate.ticker,
            "company": candidate.company_name,
            "sector": candidate.metrics.get("sector"),
            "market_cap": candidate.metrics.get("market_cap"),
            "market_cap_bucket": candidate.metrics.get("market_cap_bucket"),
            "score": candidate.score,
            "classification": candidate.classification,
            "current_price": candidate.current_price,
            "horizon_days": candidate.horizon_days,
            "entry_target": candidate.entry_target,
            "exit_target": candidate.exit_target,
            "extended_target": candidate.extended_target,
            "risk_exit": candidate.risk_exit,
            "entry_status": (
                "BUY_NOW_OR_LIMIT"
                if candidate.current_price is not None
                and candidate.entry_target is not None
                and candidate.current_price <= candidate.entry_target
                else "WAIT_FOR_ENTRY_TARGET"
            ),
            "thesis_exit": candidate.thesis_exit,
            "news_items": candidate.metrics.get("recent_news_items", [])[:3],
            "earnings_context": {
                "catalyst_detected": candidate.metrics.get("catalyst_count", 0) > 0,
                "source": "yfinance_calendar_or_news",
            },
            "expected_return": candidate.expected_return,
            "expected_risk": candidate.expected_risk,
            "expected_risk_definition": "volatilidad anualizada historica; no es perdida maxima",
            "risk_to_stop_pct": candidate.metrics.get("risk_to_stop_pct"),
            "reward_to_risk": candidate.metrics.get("reward_to_risk"),
            "favorable_category_count": candidate.metrics.get("favorable_category_count", 0),
            "buy_eligible": candidate.metrics.get("buy_eligible", False),
            "price_data_observations": candidate.metrics.get("observations"),
            "data_confidence": candidate.data_confidence,
            "missing_metrics": list(candidate.missing_metrics),
            "metrics": {
                key: value
                for key, value in candidate.metrics.items()
                if key not in {"recent_news_items"} and isinstance(value, (str, int, float, bool, type(None)))
            },
        })
    return {
        "screening_type": "opportunity_screener",
        "objective": "capturar aproximadamente 5%-10% en menos de un ano",
        "portfolio_context": portfolio_cfg,
        "decision_rules": {
            "do_not_force_trade": True,
            "allowed_actions": ["BUY", "NO TRADE"],
            "buy_only_from_payload": True,
            "buy_requires_entry_status": "BUY_NOW_OR_LIMIT",
            "buy_requires_buy_eligible": True,
            "require_entry_exit_reason_and_amount": True,
            "allocation_basis": "max_position_amount y deployable_cash del portfolio_context",
        },
        "opportunities": opportunities,
        "opportunity_count": len(opportunities),
    }


def summarize_opportunities_with_ai(
    candidates: Iterable[OpportunityCandidate],
    *,
    config: dict[str, Any] | None = None,
) -> str:
    """Pide una decisión breve y presupuestada al agente de portfolio."""
    cfg = config if config is not None else load_config()
    portfolio = load_portfolio_profile(None, config=cfg)
    payload = build_opportunity_ai_payload(candidates, portfolio=portfolio)
    if not payload["opportunities"]:
        return "## Decision\n\n**NO TRADE**\n\nNo hay oportunidades operables en el shortlist."
    prompt = load_prompt("opportunity_screener")
    prompt += (
        "\n\nPROCESO INTERNO: evalúa todas las oportunidades, pero NO EXPLIQUES tu análisis.\n"
        "Devuelve exclusivamente JSON válido, sin markdown, sin texto adicional y sin campos extra, con este esquema:\n"
        '{"decision":"BUY|NO TRADE","actions":[{"ticker":"ABC","entry_price":100.0,'
        '"exit_price":105.0,"risk_exit":95.0,"amount":100.0,"reason":"motivo breve"}]}\n'
        "Incluye sólo compras concretas. Si ninguna merece la pena, usa decision NO TRADE y actions []. "
        "Usa sólo tickers del payload, respeta deployable_cash y max_position_amount, y no inventes precios. "
        "Escribe el campo reason en español."
    )
    try:
        selection = resolve_agent_provider("portfolio", cfg)
        try:
            provider = build_ai_provider(selection.provider, config=cfg, timeout=600.0)
        except TypeError:
            provider = build_ai_provider(selection.provider, config=cfg)
        response = provider.complete(prompt, data=payload)
        content = str(response.content).strip()
        if not content:
            raise ValueError("el proveedor devolvio una respuesta vacia")
        decision = _parse_opportunity_ai_decision(content, payload)
        if decision is None:
            raise ValueError("la respuesta de IA no cumple el contrato de acciones")
        return render_opportunity_decision(decision, payload)
    except Exception as exc:
        return (
            "## Decision\n\n"
            "**NO TRADE**\n\n"
            f"No se pudo validar la decision automatica ({type(exc).__name__}). "
            "Efectivo conservado."
        )


def _parse_opportunity_ai_decision(
    content: str,
    payload: dict[str, Any],
) -> dict[str, Any] | None:
    """Valida y normaliza la respuesta JSON antes de mostrarla al usuario."""
    raw = _extract_ai_object(content)
    if raw is None:
        raw = _parse_ai_action_lines(content)
    if raw is None:
        return None
    if not isinstance(raw, dict) or raw.get("decision") not in {"BUY", "NO TRADE"}:
        return None
    allowed = {item["ticker"] for item in payload["opportunities"]}
    opportunity_by_ticker = {
        item["ticker"]: item for item in payload["opportunities"]
    }
    portfolio = payload["portfolio_context"]
    deployable = float(portfolio.get("deployable_cash") or 0.0)
    max_position = portfolio.get("max_position_amount")
    actions = raw.get("actions") or []
    if not isinstance(actions, list):
        return None
    normalized: list[dict[str, Any]] = []
    total_amount = 0.0
    seen: set[str] = set()
    for action in actions:
        if not isinstance(action, dict):
            return None
        ticker = str(action.get("ticker") or "").strip().upper()
        try:
            entry = float(action["entry_price"])
            exit_price = float(action["exit_price"])
            risk_exit = float(action["risk_exit"])
            amount = float(action["amount"])
        except (KeyError, TypeError, ValueError):
            return None
        if (
            ticker not in allowed
            or ticker in seen
            or entry <= 0
            or exit_price <= entry
            or risk_exit <= 0
            or risk_exit >= entry
            or amount <= 0
            or (max_position is not None and amount > float(max_position) + 0.01)
            or total_amount + amount > deployable + 0.01
        ):
            return None
        reference = opportunity_by_ticker[ticker]
        if reference.get("entry_status") != "BUY_NOW_OR_LIMIT" or not reference.get("buy_eligible", False):
            return None
        if (
            abs(entry - float(reference["entry_target"])) > 0.01
            or abs(exit_price - float(reference["exit_target"])) > 0.01
            or abs(risk_exit - float(reference["risk_exit"])) > 0.01
        ):
            return None
        reason = str(action.get("reason") or "").strip()
        if not reason:
            return None
        seen.add(ticker)
        total_amount += amount
        normalized.append({
            "ticker": ticker,
            "entry_price": round(entry, 2),
            "exit_price": round(exit_price, 2),
            "risk_exit": round(risk_exit, 2),
            "amount": round(amount, 2),
            "reason": reason,
        })
    if raw["decision"] == "BUY" and not normalized:
        return None
    return {"decision": "BUY" if normalized else "NO TRADE", "actions": normalized}


def _extract_ai_object(content: str) -> dict[str, Any] | None:
    """Extrae el ultimo objeto JSON aunque el modelo lo envuelva en markdown."""
    starts = [index for index, char in enumerate(content) if char == "{"]
    for start in reversed(starts):
        depth = 0
        in_string = False
        escaped = False
        for index in range(start, len(content)):
            char = content[index]
            if in_string:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    candidate = content[start:index + 1]
                    try:
                        value = json.loads(candidate)
                    except json.JSONDecodeError:
                        try:
                            value = ast.literal_eval(candidate)
                        except (SyntaxError, ValueError):
                            break
                    if isinstance(value, dict) and "decision" in value:
                        return value
                    continue
    return None


def _parse_ai_action_lines(content: str) -> dict[str, Any] | None:
    """Acepta una conclusion textual breve si el modelo ignora el JSON."""
    actions: list[dict[str, Any]] = []
    pattern = re.compile(
        r"(?:^|\n)[^\n]*?\b(?P<ticker>[A-Z][A-Z0-9.\-]{0,15})\s*:\s*"
        r"(?:COMPRAR|BUY)[^$\d\n]*\$?(?P<entry>\d+(?:\.\d+)?)"
        r"[^\n]*?(?:salir|exit|vender)[^$\d]*\$?(?P<exit>\d+(?:\.\d+)?)"
        r"[^\n]*?(?:riesgo|risk|stop)[^$\d]*\$?(?P<risk>\d+(?:\.\d+)?)"
        r"[^\n]*?(?:invertir|amount|importe)[^$\d]*\$?(?P<amount>\d+(?:\.\d+)?)"
        r"[^\n]*?(?:motivo|reason)[:\s]+(?P<reason>[^\n]+)",
        flags=re.IGNORECASE,
    )
    for match in pattern.finditer(content):
        actions.append({
            "ticker": match.group("ticker"),
            "entry_price": float(match.group("entry")),
            "exit_price": float(match.group("exit")),
            "risk_exit": float(match.group("risk")),
            "amount": float(match.group("amount")),
            "reason": match.group("reason").strip(),
        })
    if not actions:
        return None
    return {"decision": "BUY", "actions": actions}


def render_opportunity_decision(decision: dict[str, Any], payload: dict[str, Any]) -> str:
    """Renderiza únicamente la conclusión operativa, nunca el razonamiento de IA."""
    portfolio = payload["portfolio_context"]
    actions = decision["actions"]
    deployable = float(portfolio.get("deployable_cash") or 0.0)
    used = sum(float(action["amount"]) for action in actions)
    if not actions:
        return (
            "## Decision\n\n"
            "**NO TRADE**\n\n"
            f"Efectivo conservado: ${float(portfolio.get('cash_available') or 0.0):.2f}."
        )
    lines = ["## Decision", "", "**BUY**", "", "## Acciones concretas"]
    for action in actions:
        lines.append(
            f"- **{action['ticker']}**: comprar a ${action['entry_price']:.2f} | "
            f"invertir ${action['amount']:.2f} | vender a ${action['exit_price']:.2f} | "
            f"salir por riesgo a ${action['risk_exit']:.2f} | "
            f"{action['reason']}"
        )
    lines.extend([
        "",
        f"Capital utilizado: ${used:.2f} de ${deployable:.2f} desplegable.",
        f"Efectivo conservado: ${float(portfolio.get('cash_available') or 0.0) - used:.2f}.",
    ])
    return "\n".join(lines)


def render_opportunity_report(
    candidates: Iterable[OpportunityCandidate],
    *,
    ai_summary: str | None = None,
) -> str:
    rows = list(candidates)
    if not rows:
        base = "# Opportunity Screener\n\n## Decision\n\n**NO TRADE**\n\nNo hay oportunidades operables con una relacion retorno-riesgo suficiente."
        return f"{base}\n\n{ai_summary}" if ai_summary else base
    lines = ["# Opportunity Screener", "", "## Oportunidades evaluadas", "", "| Ticker | Score | Clase | Precio | Entrada | Salida | Stop | Confianza | Acción |", "|---|---:|---|---:|---:|---:|---:|---:|---|"]
    for candidate in rows:
        entry_status = (
            "COMPRAR/ORDEN LIMITE"
            if candidate.metrics.get("buy_eligible") and candidate.current_price is not None
            and candidate.entry_target is not None and candidate.current_price <= candidate.entry_target
            else "ESPERAR ENTRADA"
        )
        lines.append(
            f"| {candidate.ticker} | {candidate.score:.2f} | {candidate.classification} | "
            f"${candidate.current_price:.2f} | ${candidate.entry_target:.2f} | "
            f"${candidate.exit_target:.2f} | ${candidate.risk_exit:.2f} | "
            f"{candidate.data_confidence:.2f} | {entry_status} |"
        )
    if ai_summary:
        lines.extend(["", ai_summary])
    return "\n".join(lines)
