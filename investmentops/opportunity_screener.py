"""Screener de oportunidades de corto/mediano plazo (menos de un ano)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from math import isfinite
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import yfinance as yf

from investmentops.ai_providers.factory import build_ai_provider
from investmentops.ai_providers.selection import resolve_agent_provider
from investmentops.analysis_engines.prompts import load_prompt
from investmentops.config import load_config
from investmentops.data_layer.portfolio import load_portfolio_profile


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
        return {"observations": int(len(closes))}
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
        "observations": int(len(closes)),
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
    """Penaliza evidencia ausente sin convertirla en filtro por capitalizacion."""
    required = {
        "price_history": metrics.get("observations", 0) >= 60,
        "trend": metrics.get("sma20") is not None,
        "risk": metrics.get("volatility") is not None and metrics.get("atr14") is not None,
        "growth": metrics.get("revenue_growth") is not None or metrics.get("earnings_growth") is not None,
        "valuation": any(metrics.get(key) is not None for key in ("forward_pe", "price_to_sales", "price_to_book")),
        "catalyst": metrics.get("catalyst_count", 0) > 0,
    }
    missing = tuple(name for name, available in required.items() if not available)
    return sum(required.values()) / len(required), missing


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
        "growth": tuple(value for value in (_relative_score(_number(metrics.get("revenue_growth"))), _relative_score(_number(metrics.get("earnings_growth")))) if value is not None),
        "valuation": tuple(value for value in (_relative_score(-_number(metrics.get("forward_pe")) / 100 if _number(metrics.get("forward_pe")) else None), _relative_score(-_number(metrics.get("price_to_sales")) / 20 if _number(metrics.get("price_to_sales")) else None)) if value is not None),
        "catalyst": tuple(value for value in (_relative_score(_number(metrics.get("catalyst_score")), -1.0, 1.0),) if value is not None),
        "financial_health": tuple(value for value in (_relative_score(_number(metrics.get("net_margin")), -0.30, 0.30), _relative_score(-_number(metrics.get("debt_to_equity")) / 300 if _number(metrics.get("debt_to_equity")) else None, -1.0, 1.0)) if value is not None),
    }
    weights = {"momentum_trend": 0.25, "recovery": 0.15, "volatility_fit": 0.15, "growth": 0.12, "valuation": 0.10, "catalyst": 0.10, "financial_health": 0.08}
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
    if score >= 75:
        return "STRONG_OPPORTUNITY"
    if score >= 55:
        return "OPPORTUNITY"
    return "WATCH"


def analyze_opportunity_ticker(ticker: str, *, config: dict[str, Any] | None = None) -> OpportunityCandidate | None:
    """Enriquece un ticker con datos de mercado y fundamentales disponibles en yfinance."""
    symbol = str(ticker).strip().upper()
    if not symbol:
        return None
    try:
        asset = yf.Ticker(symbol)
        history = asset.history(period="2y", auto_adjust=False)
        info = asset.info or {}
    except Exception:
        return None
    metrics = calculate_technical_snapshot(history)
    if not metrics.get("current_price"):
        return None
    for key in ("revenue_growth", "earnings_growth", "forward_pe", "price_to_sales", "price_to_book", "net_margin", "debt_to_equity", "market_cap"):
        metrics[key] = _number(info.get({"revenue_growth": "revenueGrowth", "earnings_growth": "earningsGrowth", "forward_pe": "forwardPE", "price_to_sales": "priceToSalesTrailing12Months", "price_to_book": "priceToBook", "net_margin": "profitMargins", "debt_to_equity": "debtToEquity", "market_cap": "marketCap"}[key]))
    metrics["catalyst_count"] = 0
    metrics["catalyst_score"] = 0.0
    try:
        if asset.calendar is not None:
            metrics["catalyst_count"] += 1
            metrics["catalyst_score"] += 0.25
    except Exception:
        pass
    try:
        if isinstance(asset.news, list) and asset.news:
            metrics["catalyst_count"] += min(len(asset.news), 3)
            metrics["catalyst_score"] += 0.15
    except Exception:
        pass
    price = metrics["current_price"]
    if metrics.get("atr14") and price:
        metrics["atr14_pct"] = metrics["atr14"] / price
    score, category_scores = calculate_opportunity_score(metrics)
    confidence, missing = calculate_data_confidence(metrics)
    screener_cfg = (config or {}).get("opportunity_screener", {})
    levels = calculate_trade_levels(
        metrics,
        target_pct=float(screener_cfg.get("target_pct", 0.05) or 0.05),
        extended_pct=float(screener_cfg.get("extended_target_pct", 0.10) or 0.10),
    )
    expected_return = (levels["exit_target"] / levels["entry_target"] - 1.0) if levels["entry_target"] and levels["exit_target"] else None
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
    limit = min(max(1, int(limit)), int(cfg.get("max_candidates_in_report", 30) or 30), 30)
    candidates = []
    for ticker in dict.fromkeys(str(value).strip().upper() for value in tickers if str(value).strip()):
        candidate = analyze_opportunity_ticker(ticker, config=config)
        if candidate is not None and candidate.classification != "NO_TRADE":
            if minimum_dollar_volume and (candidate.metrics.get("average_dollar_volume") or 0) < minimum_dollar_volume:
                continue
            candidates.append(candidate)
    return sorted(candidates, key=lambda item: (-item.score, item.ticker))[:limit]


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
    }
    opportunities = []
    for candidate in rows:
        opportunities.append({
            "ticker": candidate.ticker,
            "company": candidate.company_name,
            "score": candidate.score,
            "classification": candidate.classification,
            "current_price": candidate.current_price,
            "horizon_days": candidate.horizon_days,
            "entry_target": candidate.entry_target,
            "exit_target": candidate.exit_target,
            "extended_target": candidate.extended_target,
            "risk_exit": candidate.risk_exit,
            "expected_return": candidate.expected_return,
            "expected_risk": candidate.expected_risk,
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
            "allowed_actions": ["BUY", "WATCH", "NO TRADE"],
            "buy_only_from_payload": True,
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
        return "## Decisión IA\n\n**NO TRADE**: no hay oportunidades operables en el shortlist."
    prompt = load_prompt("opportunity_screener")
    prompt += (
        "\n\nFORMATO DE SALIDA OBLIGATORIO Y CONCISO:\n"
        "## Resumen IA\n"
        "Decisión global: BUY o NO TRADE.\n"
        "Para cada compra: Ticker | COMPRAR a precio/rango | invertir $importe (% del efectivo desplegable) | "
        "salir a $precio | motivo breve.\n"
        "Incluye WATCH sólo si falta confirmación. Explica el efectivo usado y conservado. "
        "No recomiendes tickers fuera del payload, no inventes precios y no superes max_position_pct. "
        "Máximo 300 palabras."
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
        return content
    except Exception as exc:
        return (
            "## Decisión IA\n\n"
            f"**NO TRADE**: no se pudo validar el resumen del agente ({type(exc).__name__}). "
            "Conserve el efectivo y revise el shortlist manualmente."
        )


def render_opportunity_report(
    candidates: Iterable[OpportunityCandidate],
    *,
    ai_summary: str | None = None,
) -> str:
    rows = list(candidates)
    if not rows:
        base = "No hay oportunidades operables con una relacion retorno-riesgo suficiente."
        return f"{base}\n\n{ai_summary}" if ai_summary else base
    lines = ["# Opportunity Screener", "", "| Ticker | Score | Clasificacion | Entry Target | Exit Target | Riesgo | Confianza |", "| --- | ---: | --- | ---: | ---: | ---: | ---:|"]
    for candidate in rows:
        fmt = lambda value: "n/a" if value is None else f"${value:.2f}"
        lines.append(f"| {candidate.ticker} | {candidate.score:.1f} | {candidate.classification} | {fmt(candidate.entry_target)} | {fmt(candidate.exit_target)} | {fmt(candidate.risk_exit)} | {candidate.data_confidence:.0%} |")
    if ai_summary:
        lines.extend(["", ai_summary])
    return "\n".join(lines)
