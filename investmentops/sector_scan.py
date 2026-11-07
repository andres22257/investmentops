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
    ps_suspect: bool = False
    fcf_yield: float | None = None
    fcf_yield_suspect: bool = False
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
    deterministic_classification: str = "EXCLUDED"
    missing_data: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    exclusion_reasons: tuple[str, ...] = ()
    metrics_used: tuple[str, ...] = ()
    global_rank: int | None = None
    evidence: Mapping[str, Any] = field(default_factory=dict)
    ai_verified: bool = False
    valuation_basis: tuple[str, ...] = ()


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
    received_count: int = 0
    unique_ticker_count: int = 0
    duplicate_count: int = 0
    analyzed_count: int = 0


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
    portfolio_top: tuple[str, ...] = ()
    sector_scan_top: tuple[str, ...] = ()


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

_MINIMUM_ABSOLUTE_SCORE = 0.78
_MINIMUM_RELATIVE_SCORE = 0.75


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
                "_statement_currency_normalized": True,
            })
        if market_data is not None:
            normalized_info.update({
                "currentPrice": market_data.price,
                "marketCap": market_data.market_cap,
                "multiples": dict(market_data.multiples),
                "_market_currency_normalized": True,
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
    statement_is_usd = bool(info.get("_statement_currency_normalized"))
    market_is_usd = bool(info.get("_market_currency_normalized"))
    currency_consistent = True
    if statement_is_usd:
        revenue, net_income, debt, free_cash_flow = raw_revenue, raw_net_income, raw_debt, raw_free_cash_flow
    elif financial_currency:
        revenue = _convert_amount(raw_revenue, financial_currency)
        net_income = _convert_amount(raw_net_income, financial_currency)
        debt = _convert_amount(raw_debt, financial_currency)
        free_cash_flow = _convert_amount(raw_free_cash_flow, financial_currency)
        if any(raw is not None and converted is None for raw, converted in (
            (raw_revenue, revenue), (raw_net_income, net_income),
            (raw_debt, debt), (raw_free_cash_flow, free_cash_flow),
        )):
            currency_consistent = False
    else:
        revenue, net_income, debt, free_cash_flow = raw_revenue, raw_net_income, raw_debt, raw_free_cash_flow
        currency_consistent = False
    if market_is_usd:
        market_cap = raw_market_cap
        current_price = _first_finite(info, "currentPrice", "regularMarketPrice", "price")
    elif quote_currency:
        market_cap = _convert_amount(raw_market_cap, quote_currency)
        current_price = _convert_amount(
            _first_finite(info, "currentPrice", "regularMarketPrice", "price"),
            quote_currency,
        )
        if (raw_market_cap is not None and market_cap is None) or (
            _first_finite(info, "currentPrice", "regularMarketPrice", "price") is not None and current_price is None
        ):
            currency_consistent = False
    else:
        market_cap = raw_market_cap
        current_price = _first_finite(info, "currentPrice", "regularMarketPrice", "price")
        currency_consistent = False
    pe = _first_finite(info, "forwardPE", "trailingPE", "pe") or _first_finite(multiples, "pe", "forward_pe", "forwardPE")
    pb = _first_finite(info, "priceToBook", "pb") or _first_finite(multiples, "pb", "price_to_book", "priceToBook")
    source_ps = _first_finite(info, "priceToSalesTrailing12Months", "priceToSales", "ps") or _first_finite(multiples, "ps", "price_to_sales", "priceToSales")
    if pe is None and market_cap and market_cap > 0 and net_income and net_income > 0:
        pe = market_cap / net_income
    derived_ps = (
        market_cap / revenue
        if market_cap is not None and market_cap > 0 and revenue is not None and revenue > 0
        else None
    )
    ps_suspect = derived_ps is not None and derived_ps > 1000
    if source_ps is not None and source_ps > 0 and derived_ps is not None:
        ratio = source_ps / derived_ps
        ps_suspect = ps_suspect or source_ps > 1000 or ratio > 10 or ratio < 0.1
    elif source_ps is not None and source_ps > 1000:
        ps_suspect = True
    ps = None if ps_suspect else source_ps if source_ps is not None else derived_ps
    if net_income is None or net_income <= 0:
        pe = None
    net_margin = None
    debt_to_revenue = None
    if revenue is not None and revenue > 0:
        if net_income is not None:
            net_margin = net_income / revenue
        if debt is not None:
            debt_to_revenue = debt / revenue
    raw_fcf_yield = (
        free_cash_flow / market_cap
        if free_cash_flow is not None and free_cash_flow > 0
        and market_cap is not None and market_cap > 0
        else None
    )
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
        ps_suspect=ps_suspect,
        fcf_yield=raw_fcf_yield if raw_fcf_yield is None or raw_fcf_yield <= 0.30 else None,
        fcf_yield_suspect=raw_fcf_yield is not None and raw_fcf_yield > 0.30,
        revenue_growth=_first_finite(info, "revenueGrowth", "revenue_growth"),
        net_margin=net_margin,
        debt_to_revenue=debt_to_revenue,
        beta=_first_finite(info, "beta"),
        currency=(
            "USD" if (statement_is_usd or market_is_usd or (quote_currency and financial_currency)) and currency_consistent
            else financial_currency or quote_currency
        ),
        currency_consistent=currency_consistent,
    )


def _sector_profile(sector: str | None, industry: str | None = None) -> str:
    value = (sector or "").casefold()
    industry_value = (industry or "").casefold()
    if "financial" in value or "bank" in value:
        return "financial"
    if "technology" in value:
        return "technology"
    mineral_industry = any(token in industry_value for token in (
        "gold", "silver", "copper", "aluminum", "steel", "iron", "uranium",
        "lithium", "metals", "mining", "coal", "precious metals", "industrial metals",
    ))
    if "basic materials" in value and mineral_industry:
        return "materials_cyclical"
    if "energy" in value:
        return "energy_cyclical"
    if "real estate" in value:
        return "unsupported"
    return "cash_flow"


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
    prepared: list[tuple[dict[str, Any], str, str | None]] = []
    seen_source_tickers: set[str] = set()
    canonical_by_company: dict[str, dict[str, Any]] = {}
    canonical_priority: dict[str, tuple[bool, int, str]] = {}
    for source in records:
        record = dict(source)
        info = record.get("info") if isinstance(record.get("info"), Mapping) else record
        ticker = str(record.get("ticker") or info.get("ticker") or "").strip().upper()
        if not ticker or ticker in seen_source_tickers or ticker in share_class_skip:
            continue
        seen_source_tickers.add(ticker)
        name = _normalize_company_name(info.get("shortName") or info.get("longName") or record.get("company_name"))
        record["ticker"] = ticker
        prepared.append((record, ticker, name))
        if name:
            priority = ("." in ticker, len(ticker), ticker)
            if name not in canonical_priority or priority < canonical_priority[name]:
                canonical_by_company[name] = record
                canonical_priority[name] = priority

    seen_companies: set[str] = set()
    seen_tickers: set[str] = set()
    result: list[dict[str, Any]] = []
    for record, ticker, name in prepared:
        if name and name in seen_companies:
            continue
        if name:
            seen_companies.add(name)
            record = canonical_by_company[name]
            ticker = record["ticker"]
        if ticker in seen_tickers:
            continue
        seen_tickers.add(ticker)
        result.append(record)
    return result


def _score_candidate(
    candidate: SectorScanCandidate,
) -> tuple[float, tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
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
    if not candidate.sector:
        missing.append("sector")
    if not metrics.currency_consistent:
        reasons.append("moneda inconsistente")
    if metrics.net_income is not None and metrics.net_income <= 0:
        warnings.append("beneficio negativo: P/E no utilizado")
    if metrics.ps_suspect:
        warnings.append("P/S extremo o inconsistente con market cap/ingresos normalizados; se omite")
    if metrics.fcf_yield_suspect:
        reasons.append("FCF yield > 30%; datos posiblemente inconsistentes")
        warnings.append("FCF yield anómalo; no se usa para recomendar")

    profile = _sector_profile(candidate.sector, candidate.industry)
    valuation_values: list[float] = []
    valuation_weights: list[float] = []
    valuation_basis: list[str] = []
    if profile == "financial":
        if metrics.pb is not None:
            valuation_values.append(0.65 * max(0.0, min(1.0, 1.0 / (1.0 + metrics.pb / 2.0))))
            valuation_weights.append(0.65)
            valuation_basis.append("P/B")
            used.append("pb")
        if metrics.pe is not None:
            valuation_values.append(0.35 * max(0.0, min(1.0, 1.0 / (1.0 + metrics.pe / 15.0))))
            valuation_weights.append(0.35)
            valuation_basis.append("P/E")
            used.append("pe")
    elif profile == "technology":
        if metrics.fcf_yield is not None:
            valuation_values.append(0.65 * max(0.0, min(1.0, metrics.fcf_yield / 0.08)))
            valuation_weights.append(0.65)
            valuation_basis.append("FCF yield")
            used.append("fcf_yield")
        if metrics.pe is not None:
            valuation_values.append(0.35 * max(0.0, min(1.0, 1.0 / (1.0 + metrics.pe / 25.0))))
            valuation_weights.append(0.35)
            valuation_basis.append("P/E")
            used.append("pe")
    elif profile == "materials_cyclical":
        if metrics.fcf_yield is not None:
            valuation_values.append(0.70 * max(0.0, min(1.0, metrics.fcf_yield / 0.10)))
            valuation_weights.append(0.70)
            valuation_basis.append("FCF yield")
            used.append("fcf_yield")
        if metrics.pe is not None and metrics.free_cash_flow is not None and metrics.free_cash_flow > 0:
            valuation_values.append(0.30 * max(0.0, min(1.0, 1.0 / (1.0 + metrics.pe / 15.0))))
            valuation_weights.append(0.30)
            valuation_basis.append("P/E (cíclico, auxiliar)")
            used.append("pe")
            warnings.append("sector cíclico: P/E es auxiliar y requiere FCF positivo")
    else:
        if metrics.fcf_yield is not None:
            valuation_values.append(max(0.0, min(1.0, metrics.fcf_yield / 0.08)))
            valuation_weights.append(1.0)
            valuation_basis.append("FCF yield")
            used.append("fcf_yield")
        if metrics.pe is not None:
            warnings.append("P/E no puntúa en este perfil sectorial")
        if metrics.pb is not None:
            warnings.append("P/B no puntúa fuera de servicios financieros")
    if profile == "unsupported":
        valuation_values.clear()
        valuation_weights.clear()
        valuation_basis.clear()
        used = [metric for metric in used if metric not in {"pe", "pb", "ps", "fcf_yield"}]
        missing.append("sector_specific_valuation")
        warnings.append("Real Estate requiere FFO/AFFO; FCF/P/E no se usa como sustituto")
    if metrics.ps is not None:
        warnings.append("P/S se informa como contexto y no basta para valorar una compra")
    if not valuation_values:
        missing.append("valuation")
    valuation = (
        min(1.0, sum(valuation_values) / sum(valuation_weights))
        if valuation_values and sum(valuation_weights) > 0
        else 0.0
    )

    quality_values: list[float] = []
    if metrics.net_margin is not None:
        quality_values.append(max(0.0, min(1.0, (metrics.net_margin + 0.10) / 0.30)))
        used.append("net_margin")
    if metrics.free_cash_flow is not None and profile != "financial":
        quality_values.append(1.0 if metrics.free_cash_flow > 0 else 0.0)
        used.append("free_cash_flow")
    elif metrics.free_cash_flow is not None:
        warnings.append("FCF no puntúa en financieras; requiere métricas bancarias específicas")
    if not quality_values:
        missing.append("quality")
    quality = sum(quality_values) / len(quality_values) if quality_values else 0.0

    risk_values: list[float] = []
    if metrics.debt_to_revenue is not None and profile != "financial":
        risk_values.append(max(0.0, min(1.0, 1.0 - metrics.debt_to_revenue / 2.0)))
        used.append("debt_to_revenue")
    elif metrics.debt_to_revenue is not None:
        warnings.append("deuda/ingresos no puntúa en financieras")
    if metrics.beta is not None:
        risk_values.append(max(0.0, min(1.0, 1.0 - metrics.beta / 2.5)))
        used.append("beta")
    if not risk_values:
        missing.append("risk")
    risk = sum(risk_values) / len(risk_values) if risk_values else 0.0

    if metrics.beta is not None and metrics.beta >= 2.2:
        warnings.append("beta elevada; reduce confianza y exige mayor margen de seguridad")
        if metrics.beta >= 3.0:
            reasons.append("riesgo crítico: beta >= 3.0")
    if profile != "financial" and metrics.debt_to_revenue is not None and metrics.debt_to_revenue > 1.3:
        warnings.append("apalancamiento elevado; exige FCF y tesis especialmente sólidas")
        if metrics.debt_to_revenue > 2.0:
            reasons.append("riesgo crítico: deuda/ingresos > 2.0")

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
        tuple(dict.fromkeys(valuation_basis)),
    )


def analyze_sector_candidates(
    records: Sequence[Mapping[str, Any]],
    *,
    minimum_absolute_score: float = _MINIMUM_ABSOLUTE_SCORE,
    minimum_relative_score: float = _MINIMUM_RELATIVE_SCORE,
    minimum_comparable_group_size: int = 3,
    minimum_price: float = 0.0,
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
        if minimum_price > 0:
            current_price = candidate.metrics.current_price
            if current_price is None or current_price < minimum_price:
                reason = (
                    "precio no disponible"
                    if current_price is None
                    else f"precio inferior a ${minimum_price:.2f}"
                )
                missing_data = ("current_price",) if current_price is None else ()
                candidates.append(replace(
                    candidate,
                    classification="EXCLUDED",
                    missing_data=missing_data,
                    exclusion_reasons=(reason,),
                ))
                continue
        score, missing, warnings, reasons, used, valuation_basis = _score_candidate(candidate)
        missing = list(missing)
        reasons = list(reasons)
        candidates.append(
            replace(
                candidate,
                absolute_score=score,
                missing_data=tuple(dict.fromkeys(missing)),
                warnings=warnings,
                exclusion_reasons=tuple(dict.fromkeys(reasons)),
                metrics_used=used,
                valuation_basis=valuation_basis,
                classification="EXCLUDED" if reasons and any(reason.startswith("precio ") for reason in reasons) else "WATCH",
            )
        )

    core_missing = {
        "revenue", "valuation", "net_income_or_free_cash_flow",
        "current_price", "sector", "currency",
    }
    candidates = [
        replace(candidate, classification="EXCLUDED")
        if core_missing.intersection(candidate.missing_data) or candidate.exclusion_reasons
        else candidate
        for candidate in candidates
    ]

    industry_groups: dict[tuple[str, str], list[SectorScanCandidate]] = {}
    sector_groups: dict[tuple[str, str], list[SectorScanCandidate]] = {}
    relative_warnings: dict[str, str] = {}
    relative: dict[str, float | None] = {}
    for candidate in candidates:
        currency = (candidate.metrics.currency or "").casefold()
        industry = (candidate.industry or "").casefold()
        sector = (candidate.sector or "").casefold()
        if industry:
            industry_groups.setdefault((industry, currency), []).append(candidate)
        if sector:
            sector_groups.setdefault((sector, currency), []).append(candidate)
        if not industry and not sector:
            relative_warnings[candidate.ticker] = "comparación relativa no disponible: sector/industria desconocido"

    fallback_candidates: list[SectorScanCandidate] = []
    for group in industry_groups.values():
        valid = [
            candidate
            for candidate in group
            if candidate.absolute_score is not None
            and not candidate.exclusion_reasons
            and candidate.classification != "EXCLUDED"
        ]
        if len(valid) < minimum_comparable_group_size:
            fallback_candidates.extend(
                candidate for candidate in group if candidate.classification != "EXCLUDED"
            )
            continue
        ordered = sorted(valid, key=lambda candidate: candidate.absolute_score or 0.0)
        if len(ordered) == 1:
            relative[ordered[0].ticker] = 1.0
            continue
        for index, candidate in enumerate(ordered):
            relative[candidate.ticker] = index / (len(ordered) - 1)

    for candidate in candidates:
        if not candidate.industry and candidate.sector and candidate.classification != "EXCLUDED":
            fallback_candidates.append(candidate)
    fallback_by_sector: dict[tuple[str, str], list[SectorScanCandidate]] = {}
    for candidate in fallback_candidates:
        key = ((candidate.sector or "").casefold(), (candidate.metrics.currency or "").casefold())
        fallback_by_sector.setdefault(key, []).append(candidate)
    for key, needs_fallback in fallback_by_sector.items():
        pool = [
            candidate for candidate in sector_groups.get(key, ())
            if candidate.absolute_score is not None
            and not candidate.exclusion_reasons
            and candidate.classification != "EXCLUDED"
        ]
        if len(pool) < minimum_comparable_group_size:
            for candidate in needs_fallback:
                relative[candidate.ticker] = None
                relative_warnings[candidate.ticker] = (
                    f"comparables insuficientes en industria y sector: {len(pool)}/{minimum_comparable_group_size} válidos"
                )
            continue
        ordered_pool = sorted(pool, key=lambda candidate: candidate.absolute_score or 0.0)
        for candidate in needs_fallback:
            position = next((index for index, item in enumerate(ordered_pool) if item.ticker == candidate.ticker), None)
            relative[candidate.ticker] = (
                position / (len(ordered_pool) - 1)
                if position is not None and len(ordered_pool) > 1
                else None
            )
            relative_warnings[candidate.ticker] = "comparación de fallback por sector; confianza menor que por industria"

    ranked = sorted(
        (
            candidate for candidate in candidates
            if candidate.absolute_score is not None
            and not candidate.exclusion_reasons
            and candidate.classification != "EXCLUDED"
        ),
        key=lambda candidate: (-(candidate.absolute_score or 0.0), candidate.ticker),
    )
    global_ranks = {candidate.ticker: index for index, candidate in enumerate(ranked, 1)}

    finalized: list[SectorScanCandidate] = []
    for candidate in candidates:
        relative_score = relative.get(candidate.ticker)
        candidate_warnings = tuple(dict.fromkeys((
            *candidate.warnings,
            *((relative_warnings[candidate.ticker],) if candidate.ticker in relative_warnings else ()),
        )))
        reasons = list(candidate.exclusion_reasons)
        if candidate.metrics.net_income is not None and candidate.metrics.net_income <= 0 and (
            candidate.metrics.free_cash_flow is None or candidate.metrics.free_cash_flow <= 0
        ):
            reasons.append("pérdidas")
        if candidate.classification == "EXCLUDED":
            classification = "EXCLUDED"
        elif set(candidate.missing_data).intersection({"risk", "quality"}):
            classification = "WATCH"
        elif set(candidate.missing_data).intersection({"revenue", "valuation", "net_income_or_free_cash_flow", "current_price", "sector", "currency"}):
            classification = "EXCLUDED"
        elif reasons:
            classification = "EXCLUDED"
        elif (
            (candidate.absolute_score or 0.0) >= minimum_absolute_score
            and relative_score is not None
            and relative_score >= minimum_relative_score
            and not any(
                marker in " ".join(candidate_warnings).casefold()
                for marker in ("comparación de fallback", "beta elevada", "apalancamiento elevado")
            )
        ):
            classification = "BUY"
        else:
            classification = "WATCH"
        finalized.append(
            replace(
                candidate,
                relative_score=relative_score,
                classification=classification,
                deterministic_classification=classification,
                exclusion_reasons=tuple(dict.fromkeys(reasons)),
                global_rank=global_ranks.get(candidate.ticker),
                warnings=candidate_warnings,
            )
        )
    return tuple(finalized)


def _enrich_with_sector_evidence(
    candidates: Sequence[SectorScanCandidate],
    *,
    config: Mapping[str, Any] | None = None,
    limit: int = 30,
    include_context: bool = True,
) -> tuple[SectorScanCandidate, ...]:
    """Añade evidencia de precio y contexto para verificar sector-scan."""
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
        availability: dict[str, str] = {}
        try:
            price_stats = calculate_price_statistics(candidate.ticker, years=2)
            evidence["price_statistics"] = asdict(price_stats)
            availability["price_statistics"] = (
                "available"
                if price_stats.current_price is not None and price_stats.observations > 0
                else "incomplete"
            )
        except Exception as exc:
            evidence["price_statistics"] = None
            availability["price_statistics"] = f"unavailable:{type(exc).__name__}"
        if not include_context:
            evidence["data_availability"] = availability
            enriched_by_ticker[candidate.ticker] = replace(candidate, evidence=evidence)
            continue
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
            availability["company_news"] = "available" if news else "no_results"
        except Exception as exc:
            evidence["company_news"] = []
            availability["company_news"] = f"unavailable:{type(exc).__name__}"
        try:
            sector_news = _fetch_sector_news(candidate.ticker, max_news=3)
            evidence["sector_news"] = sector_news
            availability["sector_news"] = "available" if sector_news else "no_results"
        except Exception as exc:
            evidence["sector_news"] = []
            availability["sector_news"] = f"unavailable:{type(exc).__name__}"
        try:
            analyst_ratings = _fetch_analyst_ratings(candidate.ticker, config=dict(config or {}))
            evidence["analyst_ratings"] = analyst_ratings
            availability["analyst_ratings"] = "available" if analyst_ratings else "no_coverage"
        except Exception as exc:
            evidence["analyst_ratings"] = {}
            availability["analyst_ratings"] = f"unavailable:{type(exc).__name__}"
        try:
            from investmentops.sec_edgar import analyze_filings_for_insights, fetch_filings_metadata

            filings = fetch_filings_metadata(candidate.ticker, limit=3)
            evidence["sec_filings"] = [
                {
                    "form": item.get("form"),
                    "filing_date": item.get("filing_date"),
                    "filing_href": item.get("filing_href"),
                }
                for item in filings or []
            ]
            evidence["sec_insights"] = analyze_filings_for_insights(candidate.ticker, limit=1) or []
            availability["sec_filings"] = "available" if evidence["sec_filings"] else "no_filings"
        except Exception as exc:
            evidence["sec_filings"] = []
            evidence["sec_insights"] = []
            evidence["sec_status"] = f"unavailable:{type(exc).__name__}"
            availability["sec_filings"] = f"unavailable:{type(exc).__name__}"
        evidence["data_availability"] = availability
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
            "valuation_basis": candidate.valuation_basis,
            "metrics": {
                name: getattr(candidate.metrics, name)
                for name in candidate.metrics.__dataclass_fields__
            },
            "metrics_used": candidate.metrics_used,
            "missing_data": candidate.missing_data,
            "warnings": candidate.warnings,
            "exclusion_reasons": candidate.exclusion_reasons,
            "entry_timing": candidate.evidence.get("entry_timing"),
            "sector_scan_evidence": candidate.evidence,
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


def _ai_buy_is_evidence_consistent(
    candidate: SectorScanCandidate,
    summary: str,
) -> bool:
    ticker_pattern = re.compile(rf"(?im)^\s*{re.escape(candidate.ticker)}\s*:\s*BUY\b[^\r\n]*")
    match = ticker_pattern.search(summary)
    if match is None:
        return False
    line = match.group(0)
    entry_timing = candidate.evidence.get("entry_timing")
    price_stats = candidate.evidence.get("price_statistics")
    if isinstance(entry_timing, Mapping):
        if not entry_timing.get("eligible"):
            return False
        quote_difference = _finite(entry_timing.get("quote_difference_pct"))
        if quote_difference is None or quote_difference > 0.02:
            return False
        expected_entry = _finite(entry_timing.get("approved_entry_price"))
    else:
        expected_entry = _finite((price_stats or {}).get("recommended_buy_price")) if isinstance(price_stats, Mapping) else None
    entry_match = re.search(r"\bEntrada\s*:\s*\$?\s*([\d,]+(?:\.\d+)?)", line, re.IGNORECASE)
    if expected_entry is None or entry_match is None:
        return False
    claimed_entry = _finite(entry_match.group(1).replace(",", ""))
    if claimed_entry is None or abs(claimed_entry - expected_entry) > max(0.05, expected_entry * 0.01):
        return False

    basis = {value.casefold() for value in candidate.valuation_basis}
    metric_aliases = {
        "pe": ("P/E", ("pe", "forward_pe", "p/e")),
        "pb": ("P/B", ("pb", "p/b")),
        "ps": ("P/S", ("ps", "p/s")),
    }
    raw_metrics = {
        "pe": candidate.metrics.pe,
        "pb": candidate.metrics.pb,
        "ps": candidate.metrics.ps,
    }
    valuation_evidence = False
    for key, (label, basis_aliases) in metric_aliases.items():
        pattern = re.compile(rf"\bP\s*/?\s*{key[-1].upper()}\b", re.IGNORECASE)
        claims = list(pattern.finditer(line))
        if not claims:
            continue
        if not any(alias in basis for alias in basis_aliases):
            return False
        number_pattern = re.compile(rf"\bP\s*/?\s*{key[-1].upper()}\b\s*(?:[:=])?\s*([\d]+(?:\.\d+)?)", re.IGNORECASE)
        number_match = number_pattern.search(line)
        if number_match is None:
            return False
        claimed_value = _finite(number_match.group(1))
        actual_value = raw_metrics[key]
        if claimed_value is None or actual_value is None or abs(claimed_value - actual_value) > max(0.05, actual_value * 0.05):
            return False
        valuation_evidence = True

    fcf_mentioned = re.search(r"\bFCF\s+yield\b", line, re.IGNORECASE) is not None
    fcf_claim = re.search(r"\bFCF\s+yield\s*[:=]?\s*([\d]+(?:\.\d+)?)\s*(%)?", line, re.IGNORECASE)
    if fcf_mentioned and fcf_claim is None:
        return False
    if fcf_claim:
        if "fcf yield" not in basis or candidate.metrics.fcf_yield is None:
            return False
        claimed_fcf_yield = _finite(fcf_claim.group(1))
        if claimed_fcf_yield is None:
            return False
        if fcf_claim.group(2):
            claimed_fcf_yield /= 100.0
        elif claimed_fcf_yield > 1:
            claimed_fcf_yield /= 100.0
        if abs(claimed_fcf_yield - candidate.metrics.fcf_yield) > max(0.005, candidate.metrics.fcf_yield * 0.05):
            return False
        valuation_evidence = True

    net_margin_mentioned = re.search(r"\b(?:net\s+margin|margen\s+neto)\b", line, re.IGNORECASE) is not None
    net_margin_claim = re.search(
        r"\b(?:net\s+margin|margen\s+neto)\b\s*(?:[:=])?\s*(-?[\d]+(?:[.,][\d]+)?)\s*(%)?",
        line,
        re.IGNORECASE,
    )
    if net_margin_mentioned and net_margin_claim is None:
        return False
    net_margin_evidence = False
    if net_margin_claim:
        claimed_margin = _finite(net_margin_claim.group(1).replace(",", "."))
        actual_margin = candidate.metrics.net_margin
        if claimed_margin is None or actual_margin is None:
            return False
        if net_margin_claim.group(2) or abs(claimed_margin) > 1:
            claimed_margin /= 100.0
        if abs(claimed_margin - actual_margin) > max(0.005, abs(actual_margin) * 0.05):
            return False
        net_margin_evidence = True

    beta_mentioned = re.search(r"\bbeta\b", line, re.IGNORECASE) is not None
    beta_claim = re.search(r"\bBeta\s*[:=]?\s*([\d]+(?:\.\d+)?)", line, re.IGNORECASE)
    if beta_mentioned and beta_claim is None:
        return False
    beta_evidence = False
    if beta_claim:
        claimed_beta = _finite(beta_claim.group(1))
        actual_beta = candidate.metrics.beta
        if claimed_beta is None or actual_beta is None or abs(claimed_beta - actual_beta) > max(0.05, actual_beta * 0.05):
            return False
        beta_evidence = True

    debt_mentioned = re.search(r"\b(?:debt|deuda)\b", line, re.IGNORECASE) is not None
    debt_claim = re.search(r"\b(?:debt\s*/\s*revenue|deuda\s*/\s*ingresos)\s*(?:[:=><]+)?\s*([\d]+(?:\.\d+)?)", line, re.IGNORECASE)
    if debt_mentioned and debt_claim is None:
        return False
    debt_evidence = False
    if debt_claim:
        claimed_debt_ratio = _finite(debt_claim.group(1))
        actual_debt_ratio = candidate.metrics.debt_to_revenue
        if (
            "debt_to_revenue" not in candidate.metrics_used
            or claimed_debt_ratio is None
            or actual_debt_ratio is None
            or abs(claimed_debt_ratio - actual_debt_ratio) > max(0.05, actual_debt_ratio * 0.05)
        ):
            return False
        debt_evidence = True

    if candidate.metrics_used and not (
        valuation_evidence
        and (net_margin_evidence or fcf_claim is not None)
        and (beta_evidence or debt_evidence)
    ):
        return False

    return True


def _sanitize_ai_summary(
    summary: str,
    candidates: Sequence[SectorScanCandidate],
    approved: set[str],
) -> str:
    if not approved:
        return "Decisión global: WAIT\nMotivo: Ningún BUY superó la validación de datos y precio de entrada."
    known = {candidate.ticker for candidate in candidates}
    lines = ["Decisión global: BUY"]
    for raw_line in summary.splitlines():
        line = raw_line.strip()
        match = re.match(r"([A-Z][A-Z0-9.\-]{0,14})\s*:\s*BUY\b", line, re.IGNORECASE)
        if match and match.group(1).upper() in known and match.group(1).upper() in approved:
            lines.append(line)
    return "\n".join(lines)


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
        ai_approved = (
            _parse_ai_buy_tickers(
                summary,
                [candidate.ticker for candidate in selected],
            )
            if global_decision and global_decision.group(1).upper() == "BUY"
            else set()
        )
        selected_by_ticker = {candidate.ticker: candidate for candidate in selected}
        approved = {
            ticker for ticker in ai_approved
            if _ai_buy_is_evidence_consistent(selected_by_ticker[ticker], summary)
        }
        summary = _sanitize_ai_summary(summary, selected, approved)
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


def _apply_entry_timing_gate(
    candidates: Sequence[SectorScanCandidate],
    *,
    max_value_entry_percentile: float = 25.0,
    max_trend_pullback_percentile: float = 50.0,
    overvalued_percentile_ceiling: float = 90.0,
    max_daily_drop_pct: float = 0.08,
    max_weekly_drop_pct: float = 0.12,
    max_quote_difference_pct: float = 0.02,
    minimum_price_observations: int = 500,
) -> tuple[SectorScanCandidate, ...]:
    """Degrada a WATCH las compras sin un momento de entrada razonable.

    Hay dos zonas de entrada, ambas dentro de una tendencia alcista confirmada:
    descuento P25 o retroceso hasta P50. Un P25 durante una tendencia bajista
    no basta para distinguir una oportunidad de una caída persistente.
    """
    updated: list[SectorScanCandidate] = []
    for candidate in candidates:
        if candidate.classification != "BUY":
            updated.append(candidate)
            continue
        stats = candidate.evidence.get("price_statistics")
        stats = stats if isinstance(stats, Mapping) else {}
        current_price = _finite(stats.get("current_price"))
        reported_price = _finite(candidate.metrics.current_price)
        entry_price = _finite(stats.get("recommended_buy_price"))
        percentile = _finite(stats.get("current_percentile"))
        sma50 = _finite(stats.get("sma50"))
        sma200 = _finite(stats.get("sma200"))
        daily_change = _finite(stats.get("daily_change_pct"))
        weekly_change = _finite(stats.get("weekly_change_pct"))
        observations = _finite(stats.get("observations"))
        confidence = str(stats.get("price_confidence") or "").upper()
        reasons: list[str] = []
        entry_path: str | None = None
        trend_confirmed = (
            sma50 is not None
            and sma200 is not None
            and sma50 > sma200
            and current_price is not None
            and current_price >= sma200
        )
        quote_difference_pct = (
            abs(current_price / reported_price - 1.0)
            if current_price is not None and reported_price is not None and reported_price > 0
            else None
        )
        if current_price is None or percentile is None:
            reasons.append("timing de entrada no verificable")
        elif percentile >= overvalued_percentile_ceiling:
            reasons.append("precio en zona de sobrevaloración histórica (percentil >= 90)")
        else:
            value_entry_ok = (
                trend_confirmed
                and entry_price is not None
                and current_price <= entry_price * 1.01
                and percentile <= max_value_entry_percentile
            )
            trend_pullback_ok = (
                trend_confirmed
                and percentile <= max_trend_pullback_percentile
            )
            if value_entry_ok:
                entry_path = "value_p25"
            elif trend_pullback_ok:
                entry_path = "trend_pullback"
            else:
                reasons.append(
                    "fuera de zona de entrada: ni descuento profundo (P25) "
                    "ni retroceso en tendencia alcista (P50 con SMA50 > SMA200)"
                )
            if not trend_confirmed:
                reasons.append("P25 no habilita BUY sin tendencia alcista confirmada")
        if current_price is None or reported_price is None:
            reasons.append("cotización actual no verificable en ambas fuentes")
        elif abs(current_price / reported_price - 1.0) > max_quote_difference_pct:
            reasons.append(
                f"cotizaciones desalineadas entre fuentes (> {max_quote_difference_pct:.0%}); revisar precio antes de entrar"
            )
        if daily_change is None or weekly_change is None:
            reasons.append("variación diaria/semanal no disponible; timing no verificable")
        else:
            if daily_change <= -max_daily_drop_pct:
                reasons.append(
                    f"caída diaria fuerte ({daily_change:.1%}); esperar estabilización"
                )
            if weekly_change <= -max_weekly_drop_pct:
                reasons.append(
                    f"caída semanal fuerte ({weekly_change:.1%}); esperar estabilización"
                )
        if observations is None or observations < minimum_price_observations or confidence not in {"MEDIUM", "HIGH"}:
            reasons.append("histórico de precio insuficiente para validar entrada")
        if reasons:
            # deterministic_classification conserva el BUY previo al gate: el
            # reporte lo usa para mostrar que el candidato era elegible por
            # fundamentales y solo se degradó por timing de entrada.
            timing_evidence = {
                "eligible": False,
                "path": entry_path,
                "reported_price": reported_price,
                "timing_price": current_price,
                "approved_entry_price": None,
                "reference_p25": entry_price,
                "current_percentile": percentile,
                "daily_change_pct": daily_change,
                "weekly_change_pct": weekly_change,
                "quote_difference_pct": quote_difference_pct,
                "sma50": sma50,
                "sma200": sma200,
                "price_confidence": confidence,
                "observations": observations,
                "reasons": tuple(dict.fromkeys(reasons)),
            }
            candidate_evidence = dict(candidate.evidence)
            candidate_evidence["entry_timing"] = timing_evidence
            updated.append(replace(
                candidate,
                classification="WATCH",
                evidence=candidate_evidence,
                warnings=tuple(dict.fromkeys((*candidate.warnings, *reasons))),
            ))
        else:
            timing_evidence = {
                "eligible": True,
                "path": entry_path,
                "reported_price": reported_price,
                "timing_price": current_price,
                "approved_entry_price": current_price,
                "reference_p25": entry_price,
                "current_percentile": percentile,
                "daily_change_pct": daily_change,
                "weekly_change_pct": weekly_change,
                "quote_difference_pct": quote_difference_pct,
                "sma50": sma50,
                "sma200": sma200,
                "price_confidence": confidence,
                "observations": observations,
                "reasons": (),
            }
            candidate_evidence = dict(candidate.evidence)
            candidate_evidence["entry_timing"] = timing_evidence
            updated.append(replace(candidate, evidence=candidate_evidence))
    return tuple(updated)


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
    portfolio_top = tuple(portfolio_ranked[:10])
    sector_top = tuple(
        candidate.ticker
        for candidate in sorted(
            (item for item in result.candidates if item.classification != "EXCLUDED"),
            key=lambda item: item.global_rank if item.global_rank is not None else math.inf,
        )[:10]
    )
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
        portfolio_top=portfolio_top,
        sector_scan_top=sector_top,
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
    received_count = sum(bool(ticker and ticker.strip()) for ticker in tickers)
    normalized = sorted({
        ticker.strip().upper() for ticker in tickers if ticker and ticker.strip()
    })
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
    deduplicated_count = max(0, len(normalized) - len(records))
    if allowed_sectors:
        records = [
            record
            for record in records
            if str(record["info"].get("sector") or "").casefold() in allowed_sectors
        ]
    if limit_per_sector is not None:
        sector_seen: dict[str, int] = {}
        limited_records: list[dict[str, Any]] = []
        for record in sorted(records, key=lambda item: (
            str(item["info"].get("sector") or "Unknown").casefold(),
            str(item.get("ticker") or "").upper(),
        )):
            sector = str(record["info"].get("sector") or "Unknown")
            count = sector_seen.get(sector, 0)
            if count >= max(0, int(limit_per_sector)):
                continue
            sector_seen[sector] = count + 1
            limited_records.append(record)
        records = limited_records
    candidates = analyze_sector_candidates(
        records,
        minimum_price=minimum_price,
    )
    if candidates:
        candidates = _enrich_with_sector_evidence(
            candidates,
            config=config,
            include_context=verify_with_ai,
        )
        candidates = _apply_entry_timing_gate(candidates)
    ai_summary = None
    ai_verified = False
    if verify_with_ai and candidates:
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
        received_count=received_count,
        unique_ticker_count=len(normalized),
        duplicate_count=deduplicated_count,
        analyzed_count=len(candidates),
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
            limit_per_screener=20,
            profile="sector_scan",
        ))
    except Exception:
        pass
    for sector_tickers in SECTOR_UNIVERSE_SEEDS.values():
        tickers.extend(sector_tickers[: max(0, int(limit_per_sector))])
    return sorted({ticker.strip().upper() for ticker in tickers if ticker.strip()})


def render_sector_scan_comparison(comparison: SectorScanComparison) -> str:
    lines = [
        "## Comparacion con portfolio",
        "",
        f"- Candidatos portfolio: {comparison.portfolio_candidate_count}",
        f"- Candidatos sector-scan: {comparison.sector_scan_candidate_count}",
        f"- Sectores portfolio: {', '.join(comparison.portfolio_sectors) or 'N/D'}",
        f"- Sectores sector-scan: {', '.join(comparison.sector_scan_sectors) or 'N/D'}",
        f"- Top portfolio: {', '.join(comparison.portfolio_top) or 'N/D'}",
        f"- Top sector-scan elegible: {', '.join(comparison.sector_scan_top) or 'N/D'}",
        f"- Candidatos repetidos: {', '.join(comparison.repeated_tickers) or 'ninguno'}",
        f"- Decision portfolio: {comparison.portfolio_decision or 'N/D'}",
        f"- Decisiones sector-scan: {dict(comparison.sector_scan_decisions)}",
        f"- Candidatos con datos faltantes: {comparison.sector_scan_missing_data_count}",
        f"- Metricas disponibles: {', '.join(comparison.sector_scan_metrics_available) or 'ninguna'}",
    ]
    return "\n".join(lines)


def _candidate_report_blockers(candidate: SectorScanCandidate) -> tuple[str, ...]:
    blockers: list[str] = []
    entry_timing = candidate.evidence.get("entry_timing")
    if isinstance(entry_timing, Mapping) and not entry_timing.get("eligible"):
        blockers.extend(str(reason) for reason in entry_timing.get("reasons", ()) if reason)

    warning_text = " ".join(candidate.warnings).casefold()
    for marker in (
        "ia no confirmó la compra",
        "fuera del límite de verificación ia",
        "ia no disponible",
        "beta elevada",
        "apalancamiento elevado",
    ):
        if marker in warning_text:
            warning = next(
                (warning for warning in candidate.warnings if marker in warning.casefold()),
                marker,
            )
            blockers.append(warning)

    if candidate.classification == "EXCLUDED":
        blockers.extend(candidate.exclusion_reasons)
        if candidate.missing_data:
            blockers.append(f"datos faltantes: {', '.join(candidate.missing_data)}")
    elif candidate.classification == "WATCH":
        if set(candidate.missing_data).intersection({"risk", "quality"}):
            blockers.append(
                f"datos insuficientes: {', '.join(sorted(set(candidate.missing_data).intersection({'risk', 'quality'})))}"
            )
        if candidate.deterministic_classification == "WATCH":
            if candidate.absolute_score is not None and candidate.absolute_score < _MINIMUM_ABSOLUTE_SCORE:
                blockers.append(f"score absoluto inferior al mínimo ({_MINIMUM_ABSOLUTE_SCORE:.2f})")
            if candidate.relative_score is None:
                relative_warning = next(
                    (warning for warning in candidate.warnings if "comparables insuficientes" in warning),
                    "comparación relativa no disponible",
                )
                blockers.append(relative_warning)
            elif candidate.relative_score < _MINIMUM_RELATIVE_SCORE:
                blockers.append(f"score relativo inferior al mínimo ({_MINIMUM_RELATIVE_SCORE:.2f})")
        if not blockers:
            blockers.append("no superó todos los filtros de elegibilidad")

    return tuple(dict.fromkeys(blockers))


def _render_sector_exploration(candidates: Sequence[SectorScanCandidate]) -> list[str]:
    by_sector: dict[str, list[SectorScanCandidate]] = {}
    for candidate in candidates:
        by_sector.setdefault(candidate.sector or "Unknown", []).append(candidate)

    if not by_sector:
        return []

    lines = [
        "",
        "## Exploración sectorial (WATCH; no son BUY):",
        "",
        "| Sector | BUY | WATCH | EXCLUDED | Mejor WATCH para investigar | Motivo principal |",
        "|---|---:|---:|---:|---|---|",
    ]
    for sector, sector_candidates in sorted(by_sector.items()):
        counts = {
            classification: sum(candidate.classification == classification for candidate in sector_candidates)
            for classification in ("BUY", "WATCH", "EXCLUDED")
        }
        watches = sorted(
            (candidate for candidate in sector_candidates if candidate.classification == "WATCH"),
            key=lambda candidate: (
                candidate.absolute_score is None,
                -(candidate.absolute_score or 0.0),
                candidate.ticker,
            ),
        )
        if watches:
            candidate = watches[0]
            absolute_score = (
                f"{candidate.absolute_score:.3f}"
                if candidate.absolute_score is not None
                else "N/D"
            )
            relative_score = (
                f"{candidate.relative_score:.0%}"
                if candidate.relative_score is not None
                else "N/D"
            )
            watch_label = f"{candidate.ticker} (abs. {absolute_score}; rel. {relative_score})"
            blockers = _candidate_report_blockers(candidate)
            blocker_text = "; ".join(blockers) or "filtros no superados"
        else:
            watch_label = "N/D"
            excluded_candidates = sorted(
                (candidate for candidate in sector_candidates if candidate.classification == "EXCLUDED"),
                key=lambda candidate: (
                    candidate.absolute_score is None,
                    -(candidate.absolute_score or 0.0),
                    candidate.ticker,
                ),
            )
            if excluded_candidates:
                excluded_candidate = excluded_candidates[0]
                exclusion_reasons = _candidate_report_blockers(excluded_candidate)
                reason_text = "; ".join(exclusion_reasons) or "filtros de exclusión"
                blocker_text = f"sin WATCH; {excluded_candidate.ticker} EXCLUDED: {reason_text}"
            else:
                blocker_text = "sin candidatos WATCH"
        if len(blocker_text) > 180:
            blocker_text = f"{blocker_text[:177]}..."
        lines.append(
            f"| {sector} | {counts['BUY']} | {counts['WATCH']} | {counts['EXCLUDED']} | "
            f"{watch_label} | {blocker_text} |"
        )
    return lines


def render_sector_scan_report(
    result: SectorScanResult,
    *,
    comparison: SectorScanComparison | None = None,
) -> str:
    excluded_count = sum(candidate.classification == "EXCLUDED" for candidate in result.candidates)
    included_count = len(result.candidates) - excluded_count
    lines = [
        "# Sector Scan",
        "",
        f"Tickers recibidos: {result.received_count or result.universe_size}",
        f"Tickers únicos: {result.unique_ticker_count or result.universe_size}",
        f"Duplicados económicos eliminados: {result.duplicate_count}",
        f"Candidatos evaluados: {result.analyzed_count or len(result.candidates)}",
        f"Candidatos no excluidos (BUY/WATCH): {included_count}",
        f"Excluidos: {excluded_count}",
        "",
        "Política de valoración: financieras = P/B y P/E; tecnología = FCF yield y P/E; minería/metales = FCF yield y P/E auxiliar solo con FCF positivo; otros sectores = FCF yield. P/S es contexto y no habilita BUY. Real Estate requiere FFO/AFFO y no se compra con FCF/P/E sustitutos.",
        "El rank global solo se asigna a candidatos no excluidos; WATCH no equivale a BUY. Para BUY, exige cotizaciones consistentes (diferencia <=2%), tendencia alcista confirmada (SMA50 > SMA200 y precio >= SMA200), percentil <90, sin caída diaria <=-8% ni semanal <=-12%, y precio en P25 o retroceso hasta P50. P25 no habilita BUY bajo SMA200.",
        "",
    ]
    if not result.buy:
        lines.append("NO HAY CANDIDATOS ELEGIBLES")
    if result.sector_counts:
        lines.extend(["", "Candidatos por sector (incluye WATCH y EXCLUDED):"])
        lines.extend(f"- {sector}: {count}" for sector, count in sorted(result.sector_counts.items()))
    lines.extend([
        "",
        f"Verificación IA: {'ejecutada' if result.ai_verified else 'no ejecutada/no disponible'}",
        f"Compras elegibles finales: {len(result.buy)}",
        f"Compras confirmadas por IA: {sum(candidate.ai_verified for candidate in result.candidates)}",
    ])
    if result.ai_summary:
        lines.extend(["", "Resumen IA:", result.ai_summary[:4000]])
    if not result.candidates:
        lines.append("No se encontraron empresas para representar.")
        return "\n".join(lines)
    lines.extend(_render_sector_exploration(result.candidates))
    lines.extend([
        "",
        "| Rank global | Ticker | Nombre | Sector | Industria | Precio USD | Precio timing USD | Entrada BUY USD | Referencia P25 USD | Percentil precio | Cambio 1d | Cambio 5d | SMA50 USD | SMA200 USD | Tendencia | Score abs. | Score rel. | Clasificación determinista | Decisión final | IA | Valoración usada | Evidencia cuantitativa | Último filing SEC | Métricas | Faltantes | Alertas | Exclusión |",
        "|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---|---|---|---|---|---|---|---|---|",
    ])
    ordered_candidates = sorted(
        result.candidates,
        key=lambda candidate: (
            candidate.classification == "EXCLUDED",
            candidate.global_rank is None,
            candidate.global_rank if candidate.global_rank is not None else math.inf,
            candidate.ticker,
        ),
    )
    for candidate in ordered_candidates:
        price_stats = candidate.evidence.get("price_statistics")
        if not isinstance(price_stats, Mapping):
            price_stats = {}
        current_price = candidate.metrics.current_price
        timing_price = _finite(price_stats.get("current_price"))
        entry_price = _finite(price_stats.get("recommended_buy_price"))
        entry_timing = candidate.evidence.get("entry_timing")
        approved_entry_price = (
            _finite(entry_timing.get("approved_entry_price"))
            if isinstance(entry_timing, Mapping)
            else None
        )
        price_percentile = _finite(price_stats.get("current_percentile"))
        daily_change = _finite(price_stats.get("daily_change_pct"))
        weekly_change = _finite(price_stats.get("weekly_change_pct"))
        sma50 = _finite(price_stats.get("sma50"))
        sma200 = _finite(price_stats.get("sma200"))
        trend = (
            "ALCISTA"
            if sma50 is not None and sma200 is not None and sma50 > sma200 and current_price is not None and current_price >= sma200
            else "BAJISTA"
            if sma50 is not None and sma200 is not None
            else "N/D"
        )
        if candidate.ai_verified:
            ai_status = "BUY validado"
        elif "IA no confirmó la compra" in candidate.warnings:
            ai_status = "BUY rechazado"
        elif "Fuera del límite de verificación IA" in candidate.warnings:
            ai_status = "No evaluado (límite)"
        elif result.ai_verified:
            ai_status = "No confirmado"
        else:
            ai_status = "No ejecutada"
        valuation = ", ".join(candidate.valuation_basis) or "N/D"
        valuation_values = []
        if "pe" in candidate.metrics_used and candidate.metrics.pe is not None:
            valuation_values.append(f"P/E {candidate.metrics.pe:.2f}")
        if "pb" in candidate.metrics_used and candidate.metrics.pb is not None:
            valuation_values.append(f"P/B {candidate.metrics.pb:.2f}")
        if candidate.metrics.fcf_yield is not None:
            valuation_values.append(f"FCF yield {candidate.metrics.fcf_yield:.1%}")
        if candidate.metrics.ps is not None:
            valuation_values.append(f"P/S {candidate.metrics.ps:.2f} (contexto)")
        if valuation_values:
            valuation = "; ".join(valuation_values)
        quantitative_evidence = []
        for metric, label in (
            ("fcf_yield", "FCF yield"),
            ("net_margin", "margen neto"),
            ("debt_to_revenue", "deuda/ingresos"),
            ("beta", "beta"),
            ("revenue_growth", "crecimiento ingresos"),
        ):
            value = getattr(candidate.metrics, metric)
            if value is not None:
                formatted = f"{value:.1%}" if metric in {"fcf_yield", "net_margin", "revenue_growth"} else f"{value:.2f}"
                quantitative_evidence.append(f"{label} {formatted}")
        filings = candidate.evidence.get("sec_filings") or []
        latest_filing = filings[0] if filings and isinstance(filings[0], Mapping) else {}
        if latest_filing:
            sec_cell = f"{latest_filing.get('form', 'form?')} {latest_filing.get('filing_date', '')}".strip()
        elif "sec_filings" not in candidate.evidence:
            sec_cell = "No consultado"
        else:
            sec_cell = "No disponible"
        lines.append(
            f"| {candidate.global_rank if candidate.global_rank is not None else '—'} | {candidate.ticker} | {candidate.company_name or 'N/D'} | {candidate.sector or 'N/D'} | "
            f"{candidate.industry or 'N/D'} | "
            f"{f'${current_price:.2f}' if current_price is not None else 'N/D'} | "
            f"{f'${timing_price:.2f}' if timing_price is not None else 'N/D'} | "
            f"{f'${approved_entry_price:.2f}' if approved_entry_price is not None else 'N/D'} | "
            f"{f'${entry_price:.2f}' if entry_price is not None else 'N/D'} | "
            f"{f'{price_percentile:.0f}%' if price_percentile is not None else 'N/D'} | "
            f"{f'{daily_change:.1%}' if daily_change is not None else 'N/D'} | "
            f"{f'{weekly_change:.1%}' if weekly_change is not None else 'N/D'} | "
            f"{f'${sma50:.2f}' if sma50 is not None else 'N/D'} | "
            f"{f'${sma200:.2f}' if sma200 is not None else 'N/D'} | {trend} | "
            f"{f'{candidate.absolute_score:.3f}' if candidate.absolute_score is not None else 'N/D'} | "
            f"{f'{candidate.relative_score:.0%}' if candidate.relative_score is not None else 'N/D'} | "
            f"{candidate.deterministic_classification} | {candidate.classification} | {ai_status} | {valuation} | "
            f"{', '.join(quantitative_evidence) or 'N/D'} | {sec_cell} | {', '.join(candidate.metrics_used) or 'N/D'} | "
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
