"""Tests unitarios (sin red) de la fuerza relativa vs S&P 500."""

from __future__ import annotations

from investmentops.earnings_screener import (
    _interpret_rs_signal,
    calculate_relative_strength,
)


def test_calculate_relative_strength_subtracts_benchmark_return():
    # window=2: stock 100->120 (+20%), benchmark 100->110 (+10%) => RS +10%.
    rs = calculate_relative_strength(
        [100.0, 110.0, 120.0],
        [100.0, 105.0, 110.0],
        window=2,
    )
    assert rs is not None
    assert abs(rs - 0.10) < 1e-9


def test_calculate_relative_strength_can_be_negative():
    # stock +5%, benchmark +15% => RS -10%.
    rs = calculate_relative_strength(
        [100.0, 100.0, 105.0],
        [100.0, 110.0, 115.0],
        window=2,
    )
    assert rs is not None
    assert abs(rs - (-0.10)) < 1e-9


def test_calculate_relative_strength_requires_enough_data():
    assert calculate_relative_strength([100.0, 110.0], [100.0, 110.0], window=2) is None
    assert calculate_relative_strength([], [], window=2) is None


def test_interpret_rs_signal_thresholds():
    assert _interpret_rs_signal(None) is None
    assert _interpret_rs_signal(0.06) == "strong"
    assert _interpret_rs_signal(0.02) == "positive"
    assert _interpret_rs_signal(-0.02) == "neutral"
    assert _interpret_rs_signal(-0.06) == "negative"
