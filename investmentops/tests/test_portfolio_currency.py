"""Prueba unitaria de conversión de moneda en el preanálisis de portfolio."""

from __future__ import annotations

import pandas as pd

from investmentops.core.orchestrator import _portfolio_preanalysis_from_yfinance


class _FakeAsset:
    info = {
        "currentPrice": 5.38,
        "marketCap": 2_375_342_592.0,
        "shortName": "Inter & Co Inc.",
        "financialCurrency": "BRL",
    }
    financials = pd.DataFrame()
    balance_sheet = pd.DataFrame()
    cashflow = pd.DataFrame()


def _fake_frame_value(frame, *row_names):
    names = set(row_names)
    if "Total Revenue" in names or "Revenue" in names:
        return 8_400_938_000.0
    if "Net Income" in names:
        return 1_312_390_000.0
    if "Total Debt" in names:
        return 15_063_189_000.0
    if "Free Cash Flow" in names:
        return 1_000_000_000.0
    if "Operating Cash Flow" in names:
        return 1_500_000_000.0
    return None


def test_portfolio_preanalysis_converts_non_usd_statements(monkeypatch) -> None:
    monkeypatch.setattr("yfinance.Ticker", lambda ticker: _FakeAsset())
    monkeypatch.setattr(
        "investmentops.core.orchestrator._portfolio_financial_frame_value",
        _fake_frame_value,
    )
    monkeypatch.setattr(
        "investmentops.core.orchestrator._portfolio_financial_series",
        lambda frame, *names: [],
    )
    monkeypatch.setattr(
        "investmentops.core.orchestrator._portfolio_price_momentum",
        lambda asset: (None, None, None, 0.5),
    )
    monkeypatch.setattr(
        "investmentops.core.orchestrator._portfolio_metric_stability",
        lambda values: None,
    )
    monkeypatch.setattr(
        "investmentops.data_providers.statistics_fallback.fetch_company_statistics",
        lambda ticker, config=None: {},
    )
    monkeypatch.setattr(
        "investmentops.data_layer.normalization._convert_amount_to_usd",
        lambda amount, currency: amount * 0.18
        if str(currency).strip().upper() == "BRL"
        else amount,
    )

    metrics, _, _ = _portfolio_preanalysis_from_yfinance(
        "INTR", screener_score=0.0, screener_names=()
    )

    assert metrics["revenue"] == 8_400_938_000.0 * 0.18
    assert metrics["net_income"] == 1_312_390_000.0 * 0.18
    assert metrics["debt"] == 15_063_189_000.0 * 0.18
    assert metrics["free_cashflow"] == 1_000_000_000.0 * 0.18
    # market_cap ya viene en USD desde yfinance; no debe convertirse
    assert metrics["market_cap"] == 2_375_342_592.0
