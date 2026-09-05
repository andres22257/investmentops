"""Pruebas de la barrera anti-basura y el resumen de señal (Fase 7)."""

from investmentops.signals import (
    SignalDecision,
    decide_signal,
    format_signal_summary,
)


def test_decide_signal_requires_multifactor():
    assert decide_signal([]) == SignalDecision.NO_ACTION
    assert decide_signal(["valuation"]) == SignalDecision.WATCH
    assert decide_signal(["valuation", "momentum"]) == SignalDecision.WATCH
    assert decide_signal(["valuation", "momentum", "catalyst"]) == SignalDecision.SIGNAL


def test_decide_signal_insufficient_data_overrides():
    assert decide_signal(["a", "b", "c"], data_sufficient=False) == SignalDecision.INSUFFICIENT_DATA


def test_decide_signal_respects_custom_min_factors():
    assert decide_signal(["a", "b"], min_factors=2) == SignalDecision.SIGNAL
    assert decide_signal(["a", "b"], min_factors=3) == SignalDecision.WATCH


def test_format_signal_summary_starts_with_result():
    text = format_signal_summary(
        SignalDecision.WATCH,
        tickers=["AAPL"],
        evidence=["momento positivo"],
        reason="falta catalizador",
    )

    assert text.startswith("Resultado: WATCH")
    assert "AAPL" in text
    assert "falta catalizador" in text
