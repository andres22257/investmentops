"""Tests unitarios (sin red) del análisis de expectativas (reverse DCF)."""

from __future__ import annotations

import pandas as pd
import pytest

from investmentops.expectations import (
    CLASSIFICATION_ALIGNED,
    CLASSIFICATION_DISCOUNTED,
    CLASSIFICATION_NO_ANCHOR,
    CLASSIFICATION_PREMIUM,
    ExpectationsCandidate,
    _buy_skip_reason,
    _consensus_gap,
    _deduplicate_company_listings,
    _extract_ai_reading,
    _extract_annual_series,
    _fallback_expectations_summary,
    render_expectations_decision,
    _is_secondary_listing,
    _normalize_company_name,
    _normalize_fcf,
    analyze_expectations_ticker,
    build_expectations_ai_payload,
    calculate_entry_context,
    classify_expectations,
    classify_implied_expectations,
    compute_cagr,
    compute_expectations_gap,
    compute_implied_growth,
    compute_quality_score,
    compute_wacc,
    damp_growth,
    format_expectations_candidate,
    render_expectations_report,
)


# ---------------------------------------------------------------------------
# WACC
# ---------------------------------------------------------------------------


def test_compute_wacc_no_debt_is_cost_of_equity():
    wacc = compute_wacc(
        market_cap=1000.0,
        total_debt=0.0,
        beta=1.0,
        risk_free_rate=0.04,
        equity_risk_premium=0.06,
    )
    assert wacc == pytest.approx(0.10)


def test_compute_wacc_with_debt_weights_after_tax_debt():
    wacc = compute_wacc(
        market_cap=1000.0,
        total_debt=500.0,
        beta=1.0,
        risk_free_rate=0.04,
        equity_risk_premium=0.06,
        cost_of_debt_spread=0.015,
        tax_rate=0.21,
    )
    # rE = 0.10; rD = 0.055; after-tax = 0.04345.
    # (1000/1500)*0.10 + (500/1500)*0.04345 ≈ 0.08115.
    assert wacc == pytest.approx(0.08115, rel=1e-3)


def test_compute_wacc_missing_beta_defaults_to_one():
    wacc = compute_wacc(
        market_cap=1000.0,
        total_debt=0.0,
        beta=None,
        risk_free_rate=0.05,
        equity_risk_premium=0.06,
    )
    assert wacc == pytest.approx(0.11)


def test_compute_wacc_clamps_extreme_beta():
    wacc = compute_wacc(
        market_cap=1000.0,
        total_debt=0.0,
        beta=9.0,
        risk_free_rate=0.05,
        equity_risk_premium=0.06,
    )
    assert wacc == pytest.approx(0.05 + 2.5 * 0.06)


def test_compute_wacc_returns_none_without_market_cap():
    assert compute_wacc(market_cap=None, total_debt=0.0, beta=1.0) is None
    assert compute_wacc(market_cap=0.0, total_debt=0.0, beta=1.0) is None


# ---------------------------------------------------------------------------
# Crecimiento implícito (reverse DCF de Gordon)
# ---------------------------------------------------------------------------


def test_compute_implied_growth_exact_closed_form():
    # g = (EV*WACC - FCF) / (EV + FCF) = (100 - 50) / 1050.
    growth = compute_implied_growth(
        enterprise_value=1000.0,
        free_cash_flow=50.0,
        wacc=0.10,
    )
    assert growth == pytest.approx(50.0 / 1050.0)


def test_compute_implied_growth_requires_positive_fcf_anchor():
    assert (
        compute_implied_growth(enterprise_value=1000.0, free_cash_flow=0.0, wacc=0.10)
        is None
    )
    assert (
        compute_implied_growth(enterprise_value=1000.0, free_cash_flow=-5.0, wacc=0.10)
        is None
    )
    assert (
        compute_implied_growth(enterprise_value=0.0, free_cash_flow=50.0, wacc=0.10)
        is None
    )


# ---------------------------------------------------------------------------
# CAGR
# ---------------------------------------------------------------------------


def test_compute_cagr_basic():
    # 100 -> 121 en 2 periodos = 10% anual.
    assert compute_cagr([100.0, 110.0, 121.0], min_years=3) == pytest.approx(0.10)


def test_compute_cagr_respects_min_years():
    assert compute_cagr([100.0, 121.0], min_years=3) is None
    assert compute_cagr([100.0, 121.0], min_years=2) == pytest.approx(0.21)


def test_compute_cagr_allows_negative_growth():
    growth = compute_cagr([100.0, 50.0, 20.0], min_years=3)
    assert growth is not None
    assert growth < 0


def test_compute_cagr_requires_positive_endpoints():
    assert compute_cagr([-10.0, 100.0, 200.0], min_years=3) is None
    assert compute_cagr([100.0, 200.0, -30.0], min_years=3) is None


# ---------------------------------------------------------------------------
# Gap y clasificación
# ---------------------------------------------------------------------------


def test_compute_expectations_gap():
    assert compute_expectations_gap(0.12, 0.05) == pytest.approx(0.07)
    assert compute_expectations_gap(None, 0.05) is None
    assert compute_expectations_gap(0.12, None) is None


def test_classify_expectations_thresholds():
    assert classify_expectations(None, None) == CLASSIFICATION_NO_ANCHOR
    assert classify_expectations(0.10, None) == CLASSIFICATION_ALIGNED
    assert classify_expectations(0.10, -0.10) == CLASSIFICATION_DISCOUNTED
    assert classify_expectations(0.10, 0.0) == CLASSIFICATION_ALIGNED
    assert classify_expectations(0.10, 0.10) == CLASSIFICATION_PREMIUM


def test_consensus_gap_both_negative_returns_least_negative():
    assert _consensus_gap(-0.10, -0.20) == pytest.approx(-0.10)


def test_consensus_gap_both_positive_returns_least_positive():
    assert _consensus_gap(0.10, 0.20) == pytest.approx(0.10)


def test_consensus_gap_contradictory_returns_zero():
    # Ingresos dicen barato, FCF dice caro → sin señal clara (ALINEADO).
    assert _consensus_gap(-0.10, 0.15) == 0.0
    assert _consensus_gap(0.10, -0.15) == 0.0


def test_consensus_gap_falls_back_when_fcf_missing():
    assert _consensus_gap(-0.10, None) == pytest.approx(-0.10)
    assert _consensus_gap(None, -0.10) == pytest.approx(-0.10)


# ---------------------------------------------------------------------------
# Normalización de FCF y extracción de series anuales
# ---------------------------------------------------------------------------


def test_normalize_fcf_uses_median_of_last_three_positive_years():
    assert _normalize_fcf([None, 10.0, 20.0, 30.0]) == (20.0, 3)
    assert _normalize_fcf([10.0, -5.0, 30.0]) == (20.0, 2)
    assert _normalize_fcf([0.0, -1.0]) == (None, 0)


def test_extract_annual_series_returns_oldest_to_newest():
    statements = pd.DataFrame(
        {
            pd.Timestamp("2023-12-31"): [121.0, 33.0],
            pd.Timestamp("2022-12-31"): [110.0, 22.0],
            pd.Timestamp("2021-12-31"): [100.0, 11.0],
        },
        index=["Total Revenue", "Net Income"],
    )
    values = _extract_annual_series(statements, ("total revenue",))
    assert values == [100.0, 110.0, 121.0]


def test_extract_annual_series_missing_row_returns_empty():
    statements = pd.DataFrame(
        {pd.Timestamp("2023-12-31"): [1.0]},
        index=["Net Income"],
    )
    assert _extract_annual_series(statements, ("Total Revenue",)) == []


def test_extract_annual_series_none_frame_returns_empty():
    assert _extract_annual_series(None, ("Total Revenue",)) == []


# ---------------------------------------------------------------------------
# Análisis por ticker: casos sin red
# ---------------------------------------------------------------------------


def test_analyze_expectations_ticker_empty_symbol_returns_none():
    assert analyze_expectations_ticker("") is None
    assert analyze_expectations_ticker("   ") is None


# ---------------------------------------------------------------------------
# Formateo y reporte
# ---------------------------------------------------------------------------


def _candidate(**overrides) -> ExpectationsCandidate:
    defaults = dict(
        ticker="AAPL",
        company_name="Apple Inc.",
        sector="Technology",
        current_price=190.0,
        market_cap=2_900_000_000_000.0,
        enterprise_value=2_950_000_000_000.0,
        free_cash_flow=100_000_000_000.0,
        fcf_years_used=3,
        beta=1.2,
        wacc=0.085,
        fcf_yield=0.0339,
        implied_growth=0.05,
        realized_revenue_cagr=0.08,
        realized_net_income_cagr=0.07,
        realized_fcf_cagr=0.06,
        history_years=5,
        gap_revenue=-0.03,
        gap_net_income=-0.02,
        gap_fcf=-0.01,
        classification=CLASSIFICATION_ALIGNED,
    )
    defaults.update(overrides)
    return ExpectationsCandidate(**defaults)


def test_format_expectations_candidate_includes_classification():
    text = format_expectations_candidate(_candidate())
    assert "AAPL" in text
    assert CLASSIFICATION_ALIGNED in text


def test_render_expectations_report_empty():
    report = render_expectations_report([])
    assert "No se encontraron empresas" in report


def test_render_expectations_report_contains_rows():
    report = render_expectations_report([_candidate()])
    assert "AAPL" in report
    assert "|" in report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def test_cli_parser_registers_expectations():
    from investmentops.cli import build_parser

    args = build_parser().parse_args(["expectations", "--ticker", "AAPL"])
    assert args.command == "expectations"
    assert args.ticker == "AAPL"


def test_cli_parser_expectations_universe_file():
    from investmentops.cli import build_parser

    args = build_parser().parse_args(
        ["expectations", "--universe", "file", "--file", "tickers.txt"]
    )
    assert args.command == "expectations"
    assert args.universe == "file"
    assert args.file == "tickers.txt"


def test_cli_parser_expectations_defaults_to_market():
    from investmentops.cli import build_parser

    args = build_parser().parse_args(["expectations"])
    assert args.command == "expectations"
    assert args.universe == "market"


# ---------------------------------------------------------------------------
# Payload de IA y resumen
# ---------------------------------------------------------------------------


def test_build_expectations_ai_payload_includes_candidates():
    payload = build_expectations_ai_payload([_candidate()])
    assert payload["candidate_count"] == 1
    assert payload["candidates"][0]["ticker"] == "AAPL"
    assert payload["candidates"][0]["classification"] == CLASSIFICATION_ALIGNED
    assert CLASSIFICATION_PREMIUM in payload["classifications"]


def test_build_expectations_ai_payload_caps_at_30():
    many = [_candidate(ticker=f"T{index:03d}") for index in range(40)]
    payload = build_expectations_ai_payload(many)
    assert payload["candidate_count"] == 30
    assert len(payload["candidates"]) == 30


def test_build_expectations_ai_payload_respects_custom_limit():
    many = [_candidate(ticker=f"T{index:03d}") for index in range(40)]
    payload = build_expectations_ai_payload(many, max_candidates=10)
    assert payload["candidate_count"] == 10
    assert len(payload["candidates"]) == 10


def test_fallback_expectations_summary_lists_discounted_and_premium():
    discounted = _candidate(
        ticker="CHEAP", classification=CLASSIFICATION_DISCOUNTED, gap_revenue=-0.10
    )
    premium = _candidate(
        ticker="RICH", classification=CLASSIFICATION_PREMIUM, gap_revenue=0.10
    )
    summary = _fallback_expectations_summary([discounted, premium])
    assert "CHEAP" in summary
    assert "RICH" in summary


def test_fallback_expectations_summary_excludes_overbought_from_buy():
    cheap_overbought = _candidate(
        ticker="HOT",
        classification=CLASSIFICATION_DISCOUNTED,
        gap_revenue=-0.10,
        entry_signal="OVERBOUGHT",
    )
    summary = _fallback_expectations_summary([cheap_overbought])
    # Sobrecomprado no debe aparecer entre las candidatas a revisar.
    assert "**Candidatas a revisar (expectativa de descuento):**" in summary
    assert "- Ninguna." in summary
    assert "HOT" in summary
    assert "sobrecomprada" in summary.lower()


def test_build_expectations_ai_payload_includes_portfolio_context():
    from types import SimpleNamespace

    portfolio = SimpleNamespace(
        cash=10000.0,
        cash_buffer=1000.0,
        positions=[SimpleNamespace(ticker="AAPL", shares=5.0, average_cost=100.0)],
    )
    payload = build_expectations_ai_payload([_candidate()], portfolio=portfolio)
    assert payload["portfolio_context"]["deployable_cash"] == 9000.0
    assert payload["portfolio_context"]["held_tickers"] == ["AAPL"]
    assert payload["decision_rules"]["no_buy_just_because_cash_available"] is True


def test_build_expectations_ai_payload_includes_fcf_years_used():
    payload = build_expectations_ai_payload([_candidate(fcf_years_used=3)])
    assert payload["candidates"][0]["fcf_years_used"] == 3


def test_fallback_expectations_summary_requires_three_years_of_fcf():
    one_year = _candidate(
        ticker="NEW",
        classification=CLASSIFICATION_DISCOUNTED,
        gap_revenue=-0.20,
        entry_signal="NEUTRAL",
        fcf_years_used=1,
    )
    solid = _candidate(
        ticker="SOLID",
        classification=CLASSIFICATION_DISCOUNTED,
        gap_revenue=-0.15,
        entry_signal="NEUTRAL",
        fcf_years_used=3,
    )
    summary = _fallback_expectations_summary([one_year, solid])
    # Solo la de 3+ años debe salir en "Comprar"; la de 1 año va a "No comprar / esperar".
    assert "- **SOLID**" in summary
    assert "NEW" in summary
    assert "- **NEW**" not in summary


def test_render_expectations_decision_has_short_answer_and_buy_list():
    cheap = _candidate(
        ticker="CHEAP",
        classification=CLASSIFICATION_DISCOUNTED,
        gap_revenue=-0.10,
        gap_fcf=-0.08,
        entry_signal="NEUTRAL",
    )
    decision = render_expectations_decision([cheap])
    assert "**Respuesta corta:**" in decision
    assert "**Candidatas a revisar (expectativa de descuento):**" in decision
    assert "- **CHEAP**" in decision
    assert "**Resto (expectativa no favorable o sin ancla):**" in decision


def test_render_expectations_decision_groups_skip_reasons():
    premium = _candidate(
        ticker="RICH", classification=CLASSIFICATION_PREMIUM, gap_revenue=0.10
    )
    no_anchor = _candidate(
        ticker="EMPTY", classification=CLASSIFICATION_NO_ANCHOR
    )
    decision = render_expectations_decision([premium, no_anchor])
    assert "RICH" in decision
    assert "EMPTY" in decision
    assert "**Candidatas a revisar (expectativa de descuento):**" in decision
    assert "- Ninguna." in decision


def test_extract_ai_reading_parses_single_line():
    assert _extract_ai_reading("Lectura global: el mercado está barato vs expectativas.") == (
        "el mercado está barato vs expectativas"
    )


def test_extract_ai_reading_rejects_messy_text():
    messy = "## Decisión\n\n**Comprar:** - NVDA — razón; ZNZNF — razón; ..."
    assert _extract_ai_reading(messy) is None


def test_render_expectations_report_appends_ai_summary():
    report = render_expectations_report(
        [_candidate()],
        ai_summary="## Resumen de decisiones\n\nPriorizar CHEAP.",
    )
    assert "AAPL" in report
    assert "Resumen de decisiones" in report
    assert "Priorizar CHEAP" in report


# ---------------------------------------------------------------------------
# Cross-listings y listados secundarios
# ---------------------------------------------------------------------------


def test_is_secondary_listing_detects_cdrs():
    assert _is_secondary_listing("ZUR.NE") is True
    assert _is_secondary_listing("zubE.nE") is True
    assert _is_secondary_listing("AAPL") is False
    assert _is_secondary_listing("ZTO") is False


def test_normalize_company_name_groups_cross_listings():
    left = _normalize_company_name("Zurich Insurance Group AG")
    right = _normalize_company_name("Zurich Insurance Group AG")
    assert left == right == "zurich insurance group"
    assert _normalize_company_name("ZTO Express (Cayman) Inc.") == "zto express cayman"


def test_deduplicate_company_listings_keeps_largest_market_cap():
    small = _candidate(ticker="ZTOEF", company_name="ZTO Express (Cayman) Inc.", market_cap=12.9e9)
    large = _candidate(ticker="ZTO", company_name="ZTO Express (Cayman) Inc.", market_cap=16.3e9)
    deduped = _deduplicate_company_listings([small, large])
    assert len(deduped) == 1
    assert deduped[0].ticker == "ZTO"


# ---------------------------------------------------------------------------
# Contexto de entrada (RSI / percentil)
# ---------------------------------------------------------------------------


def test_calculate_entry_context_overbought_on_rising_prices():
    context = calculate_entry_context(list(range(1, 25)))
    assert context["entry_signal"] == "OVERBOUGHT"
    assert context["rsi_14"] is not None
    assert context["price_percentile_52w"] is not None


def test_calculate_entry_context_oversold_on_falling_prices():
    context = calculate_entry_context(list(range(25, 0, -1)))
    assert context["entry_signal"] == "OVERSOLD"


def test_calculate_entry_context_neutral_mid_range():
    closes = [2, 18, 2, 18, 2, 18] + [10, 11, 10, 11, 10, 11, 10, 11, 10, 11, 10, 11, 10, 11]
    context = calculate_entry_context(closes)
    assert context["entry_signal"] == "NEUTRAL"


def test_calculate_entry_context_requires_enough_data():
    context = calculate_entry_context(list(range(1, 14)))
    assert context == {"rsi_14": None, "price_percentile_52w": None, "entry_signal": None}


# ---------------------------------------------------------------------------
# Clasificación revisada (techo de crecimiento perpetuo + CAGR amortiguado)
# ---------------------------------------------------------------------------


def test_damp_growth_caps_positive_boom():
    assert damp_growth(1.00, cap=0.20) == pytest.approx(0.20)
    assert damp_growth(0.10, cap=0.20) == pytest.approx(0.10)
    assert damp_growth(None) is None


def test_damp_growth_preserves_negative_growth():
    assert damp_growth(-0.05, cap=0.20) == pytest.approx(-0.05)


def test_classify_implied_expectations_ceiling_forces_premium():
    # NVDA-like: implied 14.3% es exigente aunque el histórico crezca 100%.
    classification, consensus, gaps = classify_implied_expectations(
        0.143, 1.00, 1.00, 1.00,
        implied_ceiling=0.08,
        sustainable_cap=0.20,
    )
    assert classification == CLASSIFICATION_PREMIUM
    assert consensus is None


def test_classify_implied_expectations_damped_discount():
    # Implied bajo (4%) vs histórico 30% amortiguado a 20% → descuento.
    classification, consensus, gaps = classify_implied_expectations(
        0.04, 0.30, 0.25, 0.30,
        threshold=0.05,
        implied_ceiling=0.08,
        sustainable_cap=0.20,
    )
    assert classification == CLASSIFICATION_DISCOUNTED
    assert consensus == pytest.approx(-0.16)


def test_classify_implied_expectations_no_anchor():
    classification, consensus, gaps = classify_implied_expectations(
        None, 0.10, 0.10, 0.10
    )
    assert classification == CLASSIFICATION_NO_ANCHOR


# ---------------------------------------------------------------------------
# Calidad (filtro de ideas)
# ---------------------------------------------------------------------------


def test_compute_quality_score_averages_available_signals():
    score = compute_quality_score(
        net_income_positive=True,
        debt_ratio=0.30,
        fcf_years_used=3,
        revenue_growth_recent=0.10,
    )
    assert score == pytest.approx(1.0)


def test_compute_quality_score_penalizes_bad_signals():
    score = compute_quality_score(
        net_income_positive=False,
        debt_ratio=0.80,
        fcf_years_used=1,
        revenue_growth_recent=-0.05,
    )
    assert score == pytest.approx(0.0)


def test_compute_quality_score_missing_data_is_neutral():
    score = compute_quality_score(
        net_income_positive=None,
        debt_ratio=None,
        fcf_years_used=3,
        revenue_growth_recent=None,
    )
    assert score == pytest.approx(1.0)


def test_buy_skip_reason_filters_negative_income_and_debt():
    value_trap = _candidate(
        ticker="TRAP",
        classification=CLASSIFICATION_DISCOUNTED,
        entry_signal="NEUTRAL",
        fcf_years_used=3,
        net_income_positive=False,
    )
    assert _buy_skip_reason(value_trap) is not None

    leveraged = _candidate(
        ticker="DEBT",
        classification=CLASSIFICATION_DISCOUNTED,
        entry_signal="NEUTRAL",
        fcf_years_used=3,
        net_income_positive=True,
        debt_ratio=0.80,
    )
    assert _buy_skip_reason(leveraged) is not None

    healthy = _candidate(
        ticker="GOOD",
        classification=CLASSIFICATION_DISCOUNTED,
        entry_signal="NEUTRAL",
        fcf_years_used=3,
        net_income_positive=True,
        debt_ratio=0.30,
        revenue_growth_recent=0.05,
    )
    assert _buy_skip_reason(healthy) is None
