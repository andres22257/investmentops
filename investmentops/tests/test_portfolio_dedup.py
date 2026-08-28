"""Pruebas unitarias de deduplicación de equivalentes económicos en portfolio."""

from __future__ import annotations

from investmentops.core.orchestrator import _deduplicate_economic_equivalents


def _row(ticker: str, company_name: str | None, score: float) -> dict:
    return {
        "ticker": ticker,
        "preanalysis_score": score,
        "screener_score": 0.0,
        "metrics": {"company_name": company_name},
    }


def test_deduplicates_cross_listings_by_company_name() -> None:
    rows = [
        _row("ZTO", "ZTO Express (Cayman) Inc.", 0.65),
        _row("ZTOB.F", "ZTO Express (Cayman) Inc.", 0.62),
        _row("ZTOEF", "ZTO Express (Cayman) Inc.", 0.60),
        _row("KGC", "Kinross Gold Corporation", 0.74),
    ]
    result = _deduplicate_economic_equivalents(rows)
    tickers = [row["ticker"] for row in result]
    assert tickers == ["ZTO", "KGC"]


def test_deduplicates_share_classes() -> None:
    rows = [
        _row("PBR", "Petroleo Brasileiro S.A. - Petrobras", 0.63),
        _row("PBR-A", "Petroleo Brasileiro S.A. - Petrobras", 0.62),
    ]
    result = _deduplicate_economic_equivalents(rows)
    assert [row["ticker"] for row in result] == ["PBR"]


def test_keeps_distinct_companies() -> None:
    rows = [
        _row("MS", "Morgan Stanley", 0.56),
        _row("MSFT", "Microsoft Corporation", 0.55),
    ]
    result = _deduplicate_economic_equivalents(rows)
    assert [row["ticker"] for row in result] == ["MS", "MSFT"]


def test_falls_back_to_ticker_when_company_name_missing() -> None:
    rows = [
        _row("AAA", None, 0.5),
        _row("AAA", None, 0.5),
        _row("BBB", "Some Company Inc.", 0.4),
    ]
    result = _deduplicate_economic_equivalents(rows)
    # ticker duplicates are dropped even without company name
    assert [row["ticker"] for row in result] == ["AAA", "BBB"]
