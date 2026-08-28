"""Pruebas unitarias cortas para las correcciones de consistencia aplicadas.

Cada test valida un bug concreto corregido en los flujos de los 6 comandos,
sin depender de red ni de proveedores externos.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd

from investmentops.data_layer.news import News
from investmentops.earnings_screener import (
    EarningsOpportunityCandidate,
    _candidate_has_operable_setup,
    _compute_surprise_statistics,
    _estimate_suggested_entry_price,
    _estimate_suggested_exit_price,
    _growth_from_financials,
    _interpret_bollinger_position,
    _interpret_order_flow,
    calculate_earnings_opportunity_score,
    classify_earnings_opportunity,
)
from investmentops.news_trading import compress_news_events


def _base_candidate(**overrides):
    values = dict(
        ticker="TEST",
        company_name="Test Co",
        earnings_date=None,
        days_to_earnings=None,
        score=0.0,
        classification="WATCH",
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_eps_surprise=None,
        avg_revenue_surprise=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=None,
        volatility=None,
        current_price=None,
        suggested_entry_price=None,
        rsi_14=None,
        ema_signal=None,
        rvol_signal=None,
        order_flow_signal=None,
        bollinger_position=None,
        analysis_confidence=None,
    )
    values.update(overrides)
    return EarningsOpportunityCandidate(**values)


def test_exit_price_is_none_without_current_price() -> None:
    """No se fabrica un precio de salida a partir del market cap."""
    result = _estimate_suggested_exit_price(
        None,
        avg_next_day_return=0.02,
        positive_next_day_rate=0.6,
        momentum=0.03,
        volatility=0.2,
        market_cap=3_000_000_000.0,
    )
    assert result is None


def test_entry_price_is_none_without_current_price() -> None:
    """No se fabrica un precio de entrada a partir del market cap."""
    result = _estimate_suggested_entry_price(
        None,
        volatility=0.2,
        momentum=0.03,
        eps_beat_rate=None,
        revenue_beat_rate=None,
        market_cap=3_000_000_000.0,
    )
    assert result is None


def test_interpret_order_flow_is_neutral_near_one() -> None:
    """Un bid/ask normal (~1.0) no debe interpretarse como señal de venta."""
    assert _interpret_order_flow(1.0) == "neutral"
    assert _interpret_order_flow(1.01) == "buy"
    assert _interpret_order_flow(0.5) == "strong_sell"


def test_bollinger_position_returns_between() -> None:
    """La posición 'neutral' real de Bollinger se llama 'between'."""
    assert _interpret_bollinger_position(105.0, 110.0, 90.0) == "between"


def test_compute_surprise_statistics_empty_does_not_crash() -> None:
    """Con listas vacías no debe lanzar ValueError (max/min de lista vacía)."""
    stats = _compute_surprise_statistics([], [])
    assert stats["avg_surprise"] is None
    assert stats["max_surprise"] is None
    assert stats["min_surprise"] is None


def test_candidate_has_operable_setup_requires_confidence() -> None:
    """La confianza numérica baja debe bloquear el setup operable."""
    operable = _base_candidate(
        current_price=100.0,
        suggested_entry_price=100.0,
        rsi_14=55.0,
        ema_signal="bullish",
        rvol_signal="high",
        order_flow_signal="buy",
        bollinger_position="between",
        momentum=0.03,
        analysis_confidence=0.6,
    )
    low_confidence = _base_candidate(
        current_price=100.0,
        suggested_entry_price=100.0,
        rsi_14=55.0,
        ema_signal="bullish",
        rvol_signal="high",
        order_flow_signal="buy",
        bollinger_position="between",
        momentum=0.03,
        analysis_confidence=0.2,
    )
    assert _candidate_has_operable_setup(operable) is True
    assert _candidate_has_operable_setup(low_confidence) is False


def test_strong_setup_scores_high_and_classifies_opportunity() -> None:
    """Un setup técnico fuerte con momentum debe superar el umbral de OPPORTUNITY."""
    score = calculate_earnings_opportunity_score(
        days_to_earnings=None,
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=0.06,
        risk=0.15,
        rsi_14=55.0,
        rsi_signal="neutral",
        ema_signal="bullish",
        bollinger_position="between",
        rvol_signal="very_high",
        order_flow_signal="strong_buy",
        short_interest_signal="high",
        put_call_signal="bullish",
        iv_signal="normal",
        news_sentiment_label="positive",
        recent_news_count=5,
    )
    assert score >= 70
    assert classify_earnings_opportunity(score) in {"OPPORTUNITY", "STRONG_OPPORTUNITY"}


def test_growth_from_financials_uses_diluted_eps() -> None:
    """eps_growth debe calcularse desde Diluted EPS, no desde Net Income."""
    class FakeAsset:
        quarterly_financials = pd.DataFrame(
            {
                pd.Timestamp("2024-06-30"): {"Total Revenue": 100.0, "Diluted EPS": 1.0},
                pd.Timestamp("2023-06-30"): {"Total Revenue": 80.0, "Diluted EPS": 0.5},
            }
        )
        financials = None
        quarterly_income_stmt = None

    revenue_growth, eps_growth = _growth_from_financials(FakeAsset())
    assert revenue_growth == 0.25
    assert eps_growth == 1.0


def test_news_impact_does_not_flag_commission_as_negative() -> None:
    """'commission' no debe clasificarse como impacto negativo por 'miss'."""
    now = datetime(2026, 8, 28, tzinfo=timezone.utc)
    items = [
        News(
            title="Company pays sales commission",
            summary="Quarterly report shows stable performance",
            source="Reuters",
            published_at=now,
            url="https://example.com/1",
        )
    ]
    events = compress_news_events(items, days=10, max_items=5, now=now)
    assert events[0]["impact"] != "negative"
