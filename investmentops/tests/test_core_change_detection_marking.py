# investmentops/tests/test_core_change_detection_marking.py
"""Pruebas para el marcado de qué elementos cambiaron respecto a la
ejecución previa (investmentops.core.change_detection.mark_changes).

Cubre la tarea "Implementar el marcado de qué elementos cambiaron
respecto a la ejecución previa" (TASKS.md, Fase 9, "Detección de
cambios"). No prueba de nuevo `detect_news_changes`/
`detect_valuation_change`/`detect_changes` (ya cubiertos en
`test_core_change_detection.py`): construye directamente los
`ChangeDetectionResult`/`NewsChangeResult`/`ValuationChangeResult` de
entrada.
"""

from datetime import datetime

import pytest

from investmentops.core.change_detection import (
    ChangeDetectionResult,
    ChangeSummary,
    NewsChangeResult,
    ValuationChangeResult,
    mark_changes,
)
from investmentops.data_layer import News


def _news(url: str) -> News:
    return News(
        title="Noticia",
        summary="Resumen",
        source="example_news_site",
        published_at=datetime(2026, 7, 20, 9, 0, 0),
        url=url,
    )


def _result(
    news_change: NewsChangeResult,
    valuation_change: ValuationChangeResult,
    ticker: str = "AAPL",
) -> ChangeDetectionResult:
    return ChangeDetectionResult(
        ticker=ticker, news_change=news_change, valuation_change=valuation_change
    )


def _no_valuation_change(threshold: float = 0.05) -> ValuationChangeResult:
    return ValuationChangeResult(
        has_comparison_base=False,
        price_old=None,
        price_new=None,
        price_change=None,
        is_relevant=False,
        threshold=threshold,
    )


def _no_news_change() -> NewsChangeResult:
    return NewsChangeResult(has_comparison_base=False, new_news=[])


# --- Sin ninguna base de comparación -----------------------------------------


def test_no_comparison_base_at_all_has_no_changes() -> None:
    result = _result(_no_news_change(), _no_valuation_change())

    summary = mark_changes(result)

    assert isinstance(summary, ChangeSummary)
    assert summary.has_changes is False
    assert summary.descriptions == []


# --- Noticias nuevas ----------------------------------------------------------


def test_new_news_present_marks_a_change() -> None:
    news_change = NewsChangeResult(
        has_comparison_base=True, new_news=[_news("https://example.test/1")]
    )
    result = _result(news_change, _no_valuation_change())

    summary = mark_changes(result)

    assert summary.has_changes is True
    assert len(summary.descriptions) == 1
    assert "1 noticia nueva" in summary.descriptions[0]


def test_multiple_new_news_use_plural() -> None:
    news_change = NewsChangeResult(
        has_comparison_base=True,
        new_news=[_news("https://example.test/1"), _news("https://example.test/2")],
    )
    result = _result(news_change, _no_valuation_change())

    summary = mark_changes(result)

    assert "2 noticias nuevas" in summary.descriptions[0]


def test_comparison_base_present_but_no_new_news_marks_no_change() -> None:
    news_change = NewsChangeResult(has_comparison_base=True, new_news=[])
    result = _result(news_change, _no_valuation_change())

    summary = mark_changes(result)

    assert summary.has_changes is False
    assert summary.descriptions == []


def test_no_comparison_base_never_marks_news_as_changed() -> None:
    """Sin histórico, no debe asumirse que 'todo es nuevo'."""
    news_change = NewsChangeResult(has_comparison_base=False, new_news=[])
    result = _result(news_change, _no_valuation_change())

    summary = mark_changes(result)

    assert summary.has_changes is False


# --- Variación de valoración ---------------------------------------------------


def test_relevant_price_increase_marks_a_change_with_direction_up() -> None:
    valuation_change = ValuationChangeResult(
        has_comparison_base=True,
        price_old=100.0,
        price_new=120.0,
        price_change=0.2,
        is_relevant=True,
        threshold=0.05,
    )
    result = _result(_no_news_change(), valuation_change)

    summary = mark_changes(result)

    assert summary.has_changes is True
    assert "subió" in summary.descriptions[0]
    assert "20.0%" in summary.descriptions[0]
    assert "5%" in summary.descriptions[0]


def test_relevant_price_decrease_marks_a_change_with_direction_down() -> None:
    valuation_change = ValuationChangeResult(
        has_comparison_base=True,
        price_old=100.0,
        price_new=80.0,
        price_change=-0.2,
        is_relevant=True,
        threshold=0.05,
    )
    result = _result(_no_news_change(), valuation_change)

    summary = mark_changes(result)

    assert "bajó" in summary.descriptions[0]
    assert "20.0%" in summary.descriptions[0]


def test_non_relevant_valuation_change_marks_no_change() -> None:
    valuation_change = ValuationChangeResult(
        has_comparison_base=True,
        price_old=100.0,
        price_new=102.0,
        price_change=0.02,
        is_relevant=False,
        threshold=0.05,
    )
    result = _result(_no_news_change(), valuation_change)

    summary = mark_changes(result)

    assert summary.has_changes is False
    assert summary.descriptions == []


def test_non_calculable_valuation_change_marks_no_change() -> None:
    """price_old == 0: is_relevant es False y price_change es None."""
    valuation_change = ValuationChangeResult(
        has_comparison_base=True,
        price_old=0.0,
        price_new=10.0,
        price_change=None,
        is_relevant=False,
        threshold=0.05,
    )
    result = _result(_no_news_change(), valuation_change)

    summary = mark_changes(result)

    assert summary.has_changes is False


# --- Ambos criterios a la vez ---------------------------------------------------


def test_both_criteria_relevant_produce_two_descriptions_in_order() -> None:
    news_change = NewsChangeResult(
        has_comparison_base=True, new_news=[_news("https://example.test/1")]
    )
    valuation_change = ValuationChangeResult(
        has_comparison_base=True,
        price_old=100.0,
        price_new=120.0,
        price_change=0.2,
        is_relevant=True,
        threshold=0.05,
    )
    result = _result(news_change, valuation_change)

    summary = mark_changes(result)

    assert summary.has_changes is True
    assert len(summary.descriptions) == 2
    assert "noticia nueva" in summary.descriptions[0]
    assert "subió" in summary.descriptions[1]


# --- Inmutabilidad --------------------------------------------------------------


def test_change_summary_is_immutable() -> None:
    summary = mark_changes(_result(_no_news_change(), _no_valuation_change()))

    with pytest.raises(AttributeError):
        summary.has_changes = True  # type: ignore[misc]