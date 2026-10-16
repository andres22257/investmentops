"""Exploracion sectorial aislada de la logica protegida de `portfolio`."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Mapping, Sequence


@dataclass(frozen=True)
class SectorScanMetrics:
    current_price: float | None = None
    revenue: float | None = None
    net_income: float | None = None
    free_cash_flow: float | None = None
    debt: float | None = None
    market_cap: float | None = None
    pe: float | None = None
    pb: float | None = None
    ps: float | None = None
    revenue_growth: float | None = None
    net_margin: float | None = None
    debt_to_revenue: float | None = None
    beta: float | None = None
    currency: str | None = None
    currency_consistent: bool = True


@dataclass(frozen=True)
class SectorScanCandidate:
    ticker: str
    company_name: str | None
    sector: str | None
    industry: str | None
    metrics: SectorScanMetrics = SectorScanMetrics()
    absolute_score: float | None = None
    relative_score: float | None = None
    classification: str = "EXCLUDED"
    missing_data: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    exclusion_reasons: tuple[str, ...] = ()
    metrics_used: tuple[str, ...] = ()
    global_rank: int | None = None
    evidence: Mapping[str, Any] = field(default_factory=dict)
    ai_verified: bool = False


@dataclass(frozen=True)
class SectorScanResult:
    universe_size: int
    candidates: tuple[SectorScanCandidate, ...]
    buy: tuple[SectorScanCandidate, ...] = ()
    watch: tuple[SectorScanCandidate, ...] = ()
    excluded: tuple[SectorScanCandidate, ...] = ()
    sector_counts: Mapping[str, int] = field(default_factory=dict)
    report_path: Path | None = None
    ai_summary: str | None = None
    ai_verified: bool = False


@dataclass(frozen=True)
class SectorScanComparison:
    portfolio_candidate_count: int
    sector_scan_candidate_count: int
    portfolio_sectors: tuple[str, ...]
    sector_scan_sectors: tuple[str, ...]
    repeated_tickers: tuple[str, ...]
    portfolio_decision: str | None
    sector_scan_decisions: Mapping[str, int]
    sector_scan_missing_data_count: int
    sector_scan_metrics_available: tuple[str, ...]


SECTOR_UNIVERSE_SEEDS: Mapping[str, tuple[str, ...]] = {
    "Healthcare": ("JNJ", "UNH", "PFE"),
    "Industrials": ("CAT", "DE", "HON"),
    "Consumer Cyclical": ("AMZN", "HD", "NKE"),
    "Consumer Defensive": ("WMT", "COST", "PG"),
    "Energy": ("XOM", "CVX", "COP"),
    "Utilities": ("NEE", "DUK", "SO"),
    "Real Estate": ("PLD", "AMT", "O"),
    "Communication Services": ("GOOGL", "META", "VZ"),
    "Basic Materials": ("LIN", "APD", "NEM"),
    "Financial Services": ("JPM", "BAC", "GS"),
    "Technology": ("MSFT", "AAPL", "ORCL"),
}


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _first_finite(raw: Mapping[str, Any], *keys: str) -> float | None:
    for key in keys:
        value = _finite(raw.get(key))
        if value is not None:
            return value
    return None


def _read_tickers(path: str | Path) -> list[str]:
    file_path = Path(path)
    if not file_path.is_file():
        raise ValueError(f"Archivo no encontrado: {path}")
    return [
        line.strip().upper()
        for line in file_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _fetch_info(
    ticker: str,
    *,
    config: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Obtiene fundamentales mediante la cadena común de proveedores.

    `fetch_and_normalize_partial` usa el orden FMP -> yfinance -> Alpha
    Vantage y devuelve las cifras ya normalizadas. yfinance se consulta
    después únicamente para identidad sectorial y campos auxiliares.
    """
    normalized_info: dict[str, Any] = {}
    try:
        from investmentops.core.orchestrator import fetch_and_normalize_partial

        normalized, failures = fetch_and_normalize_partial(
            ticker,
            config=dict(config or {}) if config is not None else None,
        )
        statement = normalized.financial_statement
        market_data = normalized.market_data
        if statement is not None:
            normalized_info.update({
                "revenue": statement.revenue,
                "net_income": statement.net_income,
                "debt": statement.debt,
                "free_cash_flow": statement.free_cash_flow,
            })
        if market_data is not None:
            normalized_info.update({
                "currentPrice": market_data.price,
                "marketCap": market_data.market_cap,
                "multiples": dict(market_data.multiples),
            })
        if failures:
            normalized_info["normalization_failures"] = failures
    except Exception:
        pass

    try:
        import yfinance as yf

        identity = getattr(yf.Ticker(ticker), "info", None) or {}
        if isinstance(identity, dict):
            for key in (
                "shortName", "longName", "sector", "industry", "currency",
                "financialCurrency", "beta", "revenueGrowth", "forwardPE",
                "trailingPE", "priceToBook", "priceToSalesTrailing12Months",
                "currentPrice", "regularMarketPrice",
            ):
                if key not in normalized_info or normalized_info.get(key) is None:
                    normalized_info[key] = identity.get(key)
    except Exception:
        pass
    if normalized_info:
        return normalized_info
    return {}


def _convert_amount(value: float | None, currency: str | None) -> float | None:
    if value is None or not currency or currency.upper() == "USD":
        return value
    try:
        from investmentops.data_layer.normalization import _convert_amount_to_usd

        return _finite(_convert_amount_to_usd(value, currency))
    except Exception:
        return None


def _metrics_from_info(info: Mapping[str, Any]) -> SectorScanMetrics:
    multiples = info.get("multiples") if isinstance(info.get("multiples"), Mapping) else {}
    raw_revenue = _first_finite(info, "totalRevenue", "revenue")
    raw_net_income = _first_finite(info, "netIncomeToCommon", "netIncome", "net_income")
    raw_market_cap = _first_finite(info, "marketCap")
    raw_debt = _first_finite(info, "totalDebt", "debt")
    raw_free_cash_flow = _first_finite(info, "freeCashflow", "free_cash_flow", "free_cash_flow")
    quote_currency = info.get("currency")
    financial_currency = info.get("financialCurrency") or quote_currency
    currency_consistent = not (
        quote_currency and financial_currency and quote_currency != financial_currency
    )
    if quote_currency and financial_currency and quote_currency != financial_currency:
        currency_consistent = True
        market_cap = _convert_amount(raw_market_cap, quote_currency)
        revenue = _convert_amount(raw_revenue, financial_currency)
        net_income = _convert_amount(raw_net_income, financial_currency)
        debt = _convert_amount(raw_debt, financial_currency)
        free_cash_flow = _convert_amount(raw_free_cash_flow, financial_currency)
        if any(raw is not None and converted is None for raw, converted in (
            (raw_market_cap, market_cap),
            (raw_revenue, revenue),
            (raw_net_income, net_income),
            (raw_debt, debt),
            (raw_free_cash_flow, free_cash_flow),
        )):
            currency_consistent = False
    else:
        revenue = raw_revenue
        net_income = raw_net_income
        market_cap = raw_market_cap
        debt = raw_debt
        free_cash_flow = raw_free_cash_flow
    current_price = _convert_amount(
        _first_finite(info, "currentPrice", "regularMarketPrice", "price"),
        quote_currency,
    )
    pe = _first_finite(info, "forwardPE", "trailingPE", "pe") or _first_finite(multiples, "pe", "forward_pe", "forwardPE")
    pb = _first_finite(info, "priceToBook", "pb") or _first_finite(multiples, "pb", "price_to_book", "priceToBook")
    ps = _first_finite(info, "priceToSalesTrailing12Months", "priceToSales", "ps") or _first_finite(multiples, "ps", "price_to_sales", "priceToSales")
    if pe is None and market_cap and market_cap > 0 and net_income and net_income > 0:
        pe = market_cap / net_income
    if ps is None and market_cap and market_cap > 0 and revenue and revenue > 0:
        ps = market_cap / revenue
    if net_income is None or net_income <= 0:
        pe = None
    net_margin = None
    debt_to_revenue = None
    if revenue is not None and revenue > 0:
        if net_income is not None:
            net_margin = net_income / revenue
        if debt is not None:
            debt_to_revenue = debt / revenue
    return SectorScanMetrics(
        current_price=current_price,
        revenue=revenue,
        net_income=net_income,
        free_cash_flow=free_cash_flow,
        debt=debt,
        market_cap=market_cap,
        pe=pe if pe is not None and pe > 0 else None,
        pb=pb if pb is not None and pb > 0 else None,
        ps=ps if ps is not None and ps > 0 else None,
        revenue_growth=_first_finite(info, "revenueGrowth", "revenue_growth"),
        net_margin=net_margin,
        debt_to_revenue=debt_to_revenue,
        beta=_first_finite(info, "beta"),
        currency="USD" if quote_currency and financial_currency and quote_currency != financial_currency and currency_consistent else financial_currency or quote_currency,
        currency_consistent=currency_consistent,
    )


def _apply_min_price_gate(
    candidates: Sequence[SectorScanCandidate],
    minimum_price: float,
) -> tuple[SectorScanCandidate, ...]:
    if minimum_price <= 0:
        return tuple(candidates)
    gated: list[SectorScanCandidate] = []
    for candidate in candidates:
        price = candidate.metrics.current_price
        if price is None:
            gated.append(replace(
                candidate,
                classification="EXCLUDED",
                missing_data=(*candidate.missing_data, "current_price"),
                exclusion_reasons=(*candidate.exclusion_reasons, "precio no disponible"),
            ))
        elif price < minimum_price:
            gated.append(replace(
                candidate,
                classification="EXCLUDED",
                exclusion_reasons=(
                    *candidate.exclusion_reasons,
                    f"precio inferior a ${minimum_price:.2f}",
                ),
            ))
        else:
            gated.append(candidate)
    return tuple(gated)


def _sector_profile(sector: str | None) -> str:
    value = (sector or "").casefold()
    return "financial" if "financial" in value or "bank" in value else "general"


def _normalize_company_name(value: Any) -> str | None:
    if not value:
        return None
    text = re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()
    suffixes = (" sponsored adr", " adr", " right", " inc", " corp", " corporation", " ltd", " limited", " plc", " sa", " ag", " r", " b", " a")
    changed = True
    while changed:
        changed = False
        for suffix in suffixes:
            if text.endswith(suffix):
                text = text[: -len(suffix)].rstrip()
                changed = True
                break
    return text or None


def deduplicate_sector_records(records: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Deduplica tickers, clases de accion y cross-listings por empresa."""
    share_class_skip = {"GOOG", "BRK-A", "PBR-A", "BF-A", "HEI-A"}
    seen_tickers: set[str] = set()
    seen_companies: set[str] = set()
    result: list[dict[str, Any]] = []
    for source in records:
        record = dict(source)
        info = record.get("info") if isinstance(record.get("info"), Mapping) else record
        ticker = str(record.get("ticker") or info.get("ticker") or "").strip().upper()
        if not ticker or ticker in seen_tickers or ticker in share_class_skip:
            continue
        name = _normalize_company_name(info.get("shortName") or info.get("longName") or record.get("company_name"))
        if name and name in seen_companies:
            continue
        seen_tickers.add(ticker)
        if name:
            seen_companies.add(name)
        record["ticker"] = ticker
        result.append(record)
    return result


def _score_candidate(
    candidate: SectorScanCandidate,
) -> tuple[float, tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    metrics = candidate.metrics
    missing: list[str] = []
    warnings: list[str] = []
    reasons: list[str] = []
    used: list[str] = []

    if metrics.revenue is None or metrics.revenue <= 0:
        missing.append("revenue")
    if metrics.market_cap is None or metrics.market_cap <= 0:
        missing.append("market_cap")
    if metrics.net_income is None and metrics.free_cash_flow is None:
        missing.append("net_income_or_free_cash_flow")
    if metrics.currency is None:
        missing.append("currency")
    if not metrics.currency_consistent:
        reasons.append("moneda inconsistente")
    if metrics.net_income is not None and metrics.net_income <= 0:
        warnings.append("beneficio negativo: P/E no utilizado")

    valuation_values: list[float] = []
    if metrics.pe is not None:
        valuation_values.append(max(0.0, min(1.0, 1.0 / (1.0 + metrics.pe / 20.0))))
        used.append("pe")
    if metrics.pb is not None and _sector_profile(candidate.sector) == "financial":
        valuation_values.append(max(0.0, min(1.0, 1.0 / (1.0 + metrics.pb / 2.0))))
        used.append("pb")
    if metrics.ps is not None:
        valuation_values.append(max(0.0, min(1.0, 1.0 / (1.0 + metrics.ps / 5.0))))
        used.append("ps")
    if not valuation_values:
        missing.append("valuation")
    valuation = sum(valuation_values) / len(valuation_values) if valuation_values else 0.0

    quality_values: list[float] = []
    if metrics.net_margin is not None:
        quality_values.append(max(0.0, min(1.0, (metrics.net_margin + 0.10) / 0.30)))
        used.append("net_margin")
    if metrics.free_cash_flow is not None:
        quality_values.append(1.0 if metrics.free_cash_flow > 0 else 0.0)
        used.append("free_cash_flow")
    if not quality_values:
        missing.append("quality")
    quality = sum(quality_values) / len(quality_values) if quality_values else 0.0

    risk_values: list[float] = []
    if metrics.debt_to_revenue is not None:
        risk_values.append(max(0.0, min(1.0, 1.0 - metrics.debt_to_revenue / 2.0)))
        used.append("debt_to_revenue")
    if metrics.beta is not None:
        risk_values.append(max(0.0, min(1.0, 1.0 - metrics.beta / 2.5)))
        used.append("beta")
    if not risk_values:
        missing.append("risk")
    risk = sum(risk_values) / len(risk_values) if risk_values else 0.0

    growth = max(0.0, min(1.0, (metrics.revenue_growth or 0.0) / 0.20))
    if metrics.revenue_growth is not None:
        used.append("revenue_growth")
    score = 0.45 * quality + 0.30 * valuation + 0.15 * risk + 0.10 * growth
    if metrics.net_income is not None and metrics.net_income <= 0 and (
        metrics.free_cash_flow is None or metrics.free_cash_flow <= 0
    ):
        reasons.append("sin beneficio ni flujo de caja positivo")
    return (
        score,
        tuple(dict.fromkeys(missing)),
        tuple(dict.fromkeys(warnings)),
        tuple(dict.fromkeys(reasons)),
        tuple(dict.fromkeys(used)),
    )


def analyze_sector_candidates(
    records: Sequence[Mapping[str, Any]],
    *,
    minimum_absolute_score: float = 0.60,
    minimum_relative_score: float = 0.60,
    minimum_comparable_group_size: int = 3,
) -> tuple[SectorScanCandidate, ...]:
    """Calcula scores y decisiones desde registros ya obtenidos, sin red."""
    candidates: list[SectorScanCandidate] = []
    for record in records:
        info = record.get("info") if isinstance(record.get("info"), Mapping) else record
        ticker = str(record.get("ticker") or info.get("ticker") or "").strip().upper()
        candidate = SectorScanCandidate(
            ticker=ticker,
            company_name=info.get("shortName") or info.get("longName") or record.get("company_name"),
            sector=info.get("sector") or record.get("sector"),
            industry=info.get("industry") or record.get("industry"),
            metrics=_metrics_from_info(info),
        )
        score, missing, warnings, reasons, used = _score_candidate(candidate)
        candidates.append(
            replace(
                candidate,
                absolute_score=score,
                missing_data=missing,
                warnings=warnings,
                exclusion_reasons=reasons,
                metrics_used=used,
            )
        )

    groups: dict[tuple[str, str], list[SectorScanCandidate]] = {}
    for candidate in candidates:
        group_name = (candidate.industry or candidate.sector or "").casefold()
        currency = (candidate.metrics.currency or "").casefold()
        groups.setdefault((group_name, currency), []).append(candidate)

    relative: dict[str, float | None] = {}
    for group in groups.values():
        valid = [
            candidate
            for candidate in group
            if candidate.absolute_score is not None
            and not candidate.exclusion_reasons
            and not candidate.missing_data
        ]
        if len(valid) < minimum_comparable_group_size:
            for candidate in group:
                relative[candidate.ticker] = None
            continue
        ordered = sorted(valid, key=lambda candidate: candidate.absolute_score or 0.0)
        if len(ordered) == 1:
            relative[ordered[0].ticker] = 1.0
            continue
        for index, candidate in enumerate(ordered):
            relative[candidate.ticker] = index / (len(ordered) - 1)

    ranked = sorted(
        (candidate for candidate in candidates if candidate.absolute_score is not None),
        key=lambda candidate: candidate.absolute_score or 0.0,
        reverse=True,
    )
    global_ranks = {candidate.ticker: index for index, candidate in enumerate(ranked, 1)}

    finalized: list[SectorScanCandidate] = []
    for candidate in candidates:
        relative_score = relative.get(candidate.ticker)
        reasons = list(candidate.exclusion_reasons)
        if candidate.metrics.net_income is not None and candidate.metrics.net_income <= 0 and (
            candidate.metrics.free_cash_flow is None or candidate.metrics.free_cash_flow <= 0
        ):
            reasons.append("pérdidas")
        if candidate.missing_data:
            classification = (
                "EXCLUDED"
                if "revenue" in candidate.missing_data or "valuation" in candidate.missing_data
                else "WATCH"
            )
        elif reasons:
            classification = "EXCLUDED"
        elif (
            (candidate.absolute_score or 0.0) >= minimum_absolute_score
            and relative_score is not None
            and relative_score >= minimum_relative_score
        ):
            classification = "BUY"
        else:
            classification = "WATCH"
        finalized.append(
            replace(
                candidate,
                relative_score=relative_score,
                classification=classification,
                exclusion_reasons=tuple(dict.fromkeys(reasons)),
                global_rank=global_ranks.get(candidate.ticker),
            )
        )
    return tuple(finalized)


def _enrich_with_portfolio_evidence(
    candidates: Sequence[SectorScanCandidate],
    *,
    config: Mapping[str, Any] | None = None,
    limit: int = 30,
) -> tuple[SectorScanCandidate, ...]:
    """Añade evidencia determinista que portfolio ya usa antes de la IA."""
    from dataclasses import asdict

    try:
        from investmentops.analysis_engines.price_statistics import calculate_price_statistics
        from investmentops.core.orchestrator import (
            _fetch_analyst_ratings,
            _fetch_sector_news,
            fetch_and_normalize_news,
        )
    except Exception:
        return tuple(candidates)

    enriched_by_ticker: dict[str, SectorScanCandidate] = {}
    for candidate in _top_ai_candidates(candidates, limit):
        evidence: dict[str, Any] = {}
        try:
            price_stats = calculate_price_statistics(candidate.ticker, years=2)
            evidence["price_statistics"] = asdict(price_stats)
        except Exception:
            evidence["price_statistics"] = None
        try:
            news = fetch_and_normalize_news(candidate.ticker, config=dict(config or {}))[:5]
            evidence["company_news"] = [
                {
                    "title": getattr(item, "title", ""),
                    "summary": getattr(item, "summary", ""),
                    "source": getattr(item, "source", ""),
                    "published_at": str(getattr(item, "published_at", "")),
                }
                for item in news
            ]
        except Exception:
            evidence["company_news"] = []
        try:
            evidence["sector_news"] = _fetch_sector_news(candidate.ticker, max_news=3)
        except Exception:
            evidence["sector_news"] = []
        try:
            evidence["analyst_ratings"] = _fetch_analyst_ratings(candidate.ticker, config=dict(config or {}))
        except Exception:
            evidence["analyst_ratings"] = {}
        enriched_by_ticker[candidate.ticker] = replace(candidate, evidence=evidence)
    return tuple(enriched_by_ticker.get(candidate.ticker, candidate) for candidate in candidates)


def _top_ai_candidates(
    candidates: Sequence[SectorScanCandidate],
    limit: int,
) -> tuple[SectorScanCandidate, ...]:
    eligible = [candidate for candidate in candidates if candidate.classification == "BUY"]
    eligible.sort(key=lambda candidate: (
        candidate.global_rank is None,
        candidate.global_rank if candidate.global_rank is not None else math.inf,
        -(candidate.absolute_score if candidate.absolute_score is not None else 0.0),
        -(candidate.relative_score if candidate.relative_score is not None else 0.0),
        candidate.ticker,
    ))
    return tuple(eligible[:max(0, int(limit))])


def _sector_ai_payload(candidates: Sequence[SectorScanCandidate], limit: int = 30) -> list[dict[str, Any]]:
    payload: list[dict[str, Any]] = []
    for candidate in _top_ai_candidates(candidates, limit):
        payload.append({
            "ticker": candidate.ticker,
            "company_name": candidate.company_name,
            "sector": candidate.sector,
            "industry": candidate.industry,
            "classification_deterministic": candidate.classification,
            "absolute_score": candidate.absolute_score,
            "relative_score": candidate.relative_score,
            "global_rank": candidate.global_rank,
            "metrics": {
                name: getattr(candidate.metrics, name)
                for name in candidate.metrics.__dataclass_fields__
            },
            "metrics_used": candidate.metrics_used,
            "missing_data": candidate.missing_data,
            "warnings": candidate.warnings,
            "exclusion_reasons": candidate.exclusion_reasons,
            "portfolio_evidence": candidate.evidence,
        })
    return payload


def _parse_ai_buy_tickers(text: str, known_tickers: Sequence[str]) -> set[str]:
    """Acepta solo BUY explícitos asociados a tickers conocidos."""
    known = {ticker.upper() for ticker in known_tickers}
    approved: set[str] = set()
    pattern = re.compile(
        r"\b(?:BUY|COMPRAR)\b\s*(?:[:\-]\s*)?([A-Z][A-Z0-9.\-]{0,9})|"
        r"\b([A-Z][A-Z0-9.\-]{0,9})\b\s*[:\-]\s*(?:BUY|COMPRAR)\b",
        re.IGNORECASE,
    )
    for match in pattern.finditer(text):
        ticker = (match.group(1) or match.group(2) or "").upper()
        if ticker in known:
            approved.add(ticker)
    return approved


def verify_sector_scan_with_ai(
    candidates: Sequence[SectorScanCandidate],
    *,
    config: Mapping[str, Any] | None = None,
    limit: int = 30,
) -> tuple[tuple[SectorScanCandidate, ...], str | None, bool]:
    """Pide a la IA una confirmación final; nunca convierte WATCH en BUY."""
    selected = _top_ai_candidates(candidates, limit)
    if not selected:
        return tuple(candidates), None, False
    selected_tickers = {candidate.ticker for candidate in selected}
    try:
        from investmentops.ai_providers import build_ai_provider, resolve_agent_provider
        from investmentops.analysis_engines.prompts import load_prompt
        from investmentops.config import load_config

        cfg = dict(config or load_config())
        prompt = load_prompt("sector_scan")
        selection = resolve_agent_provider("sector_scan", cfg)
        try:
            provider = build_ai_provider(selection.provider, config=cfg, timeout=600.0)
        except TypeError:
            provider = build_ai_provider(selection.provider, config=cfg)
            if hasattr(provider, "_timeout"):
                provider._timeout = 600.0
        response = provider.complete(
            prompt,
            data={"candidates": _sector_ai_payload(candidates, limit)},
        )
        summary = str(response.content or "")
        global_decision = re.search(
            r"(?im)^\s*Decisión global:\s*(BUY|WAIT)\s*$",
            summary,
        )
        approved = (
            _parse_ai_buy_tickers(
                summary,
                [candidate.ticker for candidate in selected],
            )
            if global_decision and global_decision.group(1).upper() == "BUY"
            else set()
        )
    except Exception as exc:
        fallback = tuple(
            replace(
                candidate,
                classification="WATCH" if candidate.classification == "BUY" else candidate.classification,
                warnings=(
                    *candidate.warnings,
                    "IA no disponible; compra no confirmada",
                ) if candidate.classification == "BUY" else candidate.warnings,
            )
            for candidate in candidates
        )
        return fallback, f"IA no disponible: {type(exc).__name__}", False

    verified: list[SectorScanCandidate] = []
    for candidate in candidates:
        if candidate.classification != "BUY":
            verified.append(candidate)
        elif candidate.ticker not in selected_tickers:
            verified.append(replace(
                candidate,
                classification="WATCH",
                warnings=(*candidate.warnings, "Fuera del límite de verificación IA"),
            ))
        elif candidate.ticker in approved:
            verified.append(replace(candidate, ai_verified=True))
        else:
            verified.append(replace(
                candidate,
                classification="WATCH",
                warnings=(*candidate.warnings, "IA no confirmó la compra"),
            ))
    return tuple(verified), summary, True


def compare_with_portfolio(
    result: SectorScanResult,
    portfolio_result: Any,
) -> SectorScanComparison:
    """Compara resultados sin recalcular ni invocar la estrategia portfolio."""
    portfolio_ranked = tuple(
        str(item[0]).strip().upper()
        for item in (getattr(portfolio_result, "ranked_candidates", ()) or ())
        if isinstance(item, (tuple, list)) and item
    )
    evidence = getattr(portfolio_result, "shortlist_evidence", ()) or ()
    portfolio_sectors = tuple(sorted({
        str(row.get("sector")).strip()
        for row in evidence
        if isinstance(row, Mapping) and row.get("sector")
    }))
    sector_tickers = {candidate.ticker for candidate in result.candidates}
    repeated = tuple(sorted(set(portfolio_ranked) & sector_tickers))
    available_metrics = tuple(sorted({
        metric
        for candidate in result.candidates
        for metric in candidate.metrics_used
    }))
    decisions = {
        "BUY": len(result.buy),
        "WATCH": len(result.watch),
        "EXCLUDED": len(result.excluded),
    }
    return SectorScanComparison(
        portfolio_candidate_count=len(portfolio_ranked),
        sector_scan_candidate_count=len(result.candidates),
        portfolio_sectors=portfolio_sectors,
        sector_scan_sectors=tuple(sorted(result.sector_counts)),
        repeated_tickers=repeated,
        portfolio_decision=getattr(portfolio_result, "recommendation", None),
        sector_scan_decisions=decisions,
        sector_scan_missing_data_count=sum(bool(candidate.missing_data) for candidate in result.candidates),
        sector_scan_metrics_available=available_metrics,
    )


def scan_sector_universe(
    tickers: Sequence[str],
    *,
    sectors: Sequence[str] | None = None,
    limit: int | None = None,
    limit_per_sector: int | None = None,
    verify_with_ai: bool = False,
    config: Mapping[str, Any] | None = None,
    minimum_price: float = 5.0,
) -> SectorScanResult:
    normalized = list(dict.fromkeys(
        ticker.strip().upper() for ticker in tickers if ticker and ticker.strip()
    ))
    if limit is not None:
        normalized = normalized[: max(0, int(limit))]
    allowed_sectors = {sector.strip().casefold() for sector in (sectors or ()) if sector.strip()}
    records = deduplicate_sector_records([
        {
            "ticker": ticker,
            "info": _fetch_info(ticker, config=config) if config is not None else _fetch_info(ticker),
        }
        for ticker in normalized
    ])
    if allowed_sectors:
        records = [
            record
            for record in records
            if str(record["info"].get("sector") or "").casefold() in allowed_sectors
        ]
    if limit_per_sector is not None:
        sector_seen: dict[str, int] = {}
        limited_records: list[dict[str, Any]] = []
        for record in records:
            sector = str(record["info"].get("sector") or "Unknown")
            count = sector_seen.get(sector, 0)
            if count >= max(0, int(limit_per_sector)):
                continue
            sector_seen[sector] = count + 1
            limited_records.append(record)
        records = limited_records
    candidates = _apply_min_price_gate(
        analyze_sector_candidates(records),
        minimum_price,
    )
    ai_summary = None
    ai_verified = False
    if verify_with_ai and candidates:
        candidates = _enrich_with_portfolio_evidence(candidates, config=config)
        candidates, ai_summary, ai_verified = verify_sector_scan_with_ai(
            candidates,
            config=config,
        )
    sector_counts: dict[str, int] = {}
    for candidate in candidates:
        sector = candidate.sector or "Unknown"
        sector_counts[sector] = sector_counts.get(sector, 0) + 1
    return SectorScanResult(
        universe_size=len(normalized),
        candidates=candidates,
        buy=tuple(candidate for candidate in candidates if candidate.classification == "BUY"),
        watch=tuple(candidate for candidate in candidates if candidate.classification == "WATCH"),
        excluded=tuple(candidate for candidate in candidates if candidate.classification == "EXCLUDED"),
        sector_counts=sector_counts,
        ai_summary=ai_summary,
        ai_verified=ai_verified,
    )


def resolve_sector_scan_universe(
    *,
    config: dict[str, Any] | None = None,
    limit_per_sector: int = 10,
) -> list[str]:
    """Construye un universo dinámico con los proveedores del perfil portfolio."""
    tickers: list[str] = []
    try:
        from investmentops.data_providers.yfinance_screener import get_combined_universe

        tickers.extend(get_combined_universe(
            config=config,
            limit_per_screener=50,
            profile="portfolio",
        ))
    except Exception:
        pass
    for sector_tickers in SECTOR_UNIVERSE_SEEDS.values():
        tickers.extend(sector_tickers[: max(0, int(limit_per_sector))])
    return list(dict.fromkeys(ticker.strip().upper() for ticker in tickers if ticker.strip()))


def render_sector_scan_comparison(comparison: SectorScanComparison) -> str:
    lines = [
        "## Comparacion con portfolio",
        "",
        f"- Candidatos portfolio: {comparison.portfolio_candidate_count}",
        f"- Candidatos sector-scan: {comparison.sector_scan_candidate_count}",
        f"- Sectores portfolio: {', '.join(comparison.portfolio_sectors) or 'N/D'}",
        f"- Sectores sector-scan: {', '.join(comparison.sector_scan_sectors) or 'N/D'}",
        f"- Candidatos repetidos: {', '.join(comparison.repeated_tickers) or 'ninguno'}",
        f"- Decision portfolio: {comparison.portfolio_decision or 'N/D'}",
        f"- Decisiones sector-scan: {dict(comparison.sector_scan_decisions)}",
        f"- Candidatos con datos faltantes: {comparison.sector_scan_missing_data_count}",
        f"- Metricas disponibles: {', '.join(comparison.sector_scan_metrics_available) or 'ninguna'}",
    ]
    return "\n".join(lines)


def render_sector_scan_report(
    result: SectorScanResult,
    *,
    comparison: SectorScanComparison | None = None,
) -> str:
    lines = ["# Sector Scan", "", f"Universo analizado: {result.universe_size}", ""]
    if not result.buy:
        lines.append("NO HAY CANDIDATOS ELEGIBLES")
    if result.sector_counts:
        lines.extend(["", "Candidatos por sector:"])
        lines.extend(f"- {sector}: {count}" for sector, count in sorted(result.sector_counts.items()))
    lines.extend([
        "",
        f"Verificacion IA: {'completada' if result.ai_verified else 'no disponible/no ejecutada'}",
    ])
    if result.ai_summary:
        lines.extend(["", "Resumen IA:", result.ai_summary[:4000]])
    if not result.candidates:
        lines.append("No se encontraron empresas para representar.")
        return "\n".join(lines)
    lines.extend([
        "",
        "| Rank | Ticker | Nombre | Sector | Industria | Score abs. | Score rel. | Estado | Metricas | Faltantes | Alertas | Motivo |",
        "|---:|---|---|---|---|---:|---:|---|---|---|---|---|",
    ])
    for candidate in result.candidates:
        lines.append(
            f"| {candidate.global_rank or 'N/D'} | {candidate.ticker} | {candidate.company_name or 'N/D'} | {candidate.sector or 'N/D'} | "
            f"{candidate.industry or 'N/D'} | "
            f"{candidate.absolute_score if candidate.absolute_score is not None else 'N/D'} | "
            f"{candidate.relative_score if candidate.relative_score is not None else 'N/D'} | "
            f"{candidate.classification} | {', '.join(candidate.metrics_used) or 'N/D'} | "
            f"{', '.join(candidate.missing_data) or 'ninguno'} | "
            f"{', '.join(candidate.warnings) or 'ninguna'} | "
            f"{', '.join(candidate.exclusion_reasons) or 'ninguno'} |"
        )
    if comparison is not None:
        lines.extend(["", render_sector_scan_comparison(comparison)])
    return "\n".join(lines)


def save_sector_scan_report(
    result: SectorScanResult,
    *,
    output_dir: str | Path = "reports",
    comparison: SectorScanComparison | None = None,
) -> Path:
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    report_path = directory / "sector_scan_report.md"
    report_path.write_text(
        render_sector_scan_report(result, comparison=comparison),
        encoding="utf-8",
    )
    return report_path


def resolve_sector_scan_file(path: str | Path) -> list[str]:
    return _read_tickers(path)
