# investmentops/tests/test_core_change_detection.py
"""Pruebas para la comparación entre la investigación actual y el
histórico de la ejecución anterior (investmentops.core.change_detection).

Cubre la tarea "Implementar la comparación entre el resultado de
investigación actual y el guardado en el histórico de la ejecución
anterior para el mismo ticker" (TASKS.md, Fase 9, "Detección de
cambios"), sobre los criterios ya fijados en
`investmentops/core/CHANGE_DETECTION.md`. No prueba el marcado de qué
elementos cambiaron en una estructura más rica: es la tarea separada y
siguiente de la misma sección.
"""

from datetime import date, datetime
from pathlib import Path

import pytest

from investmentops.core.change_detection import (
    DEFAULT_VALUATION_CHANGE_THRESHOLD,
    ChangeDetectionResult,
    NewsChangeResult,
    ValuationChangeResult,
    detect_changes,
    detect_news_changes,
    detect_valuation_change,
)
from investmentops.data_layer import MarketData, News
from investmentops.data_layer.cache import save_market_data, save_news


def _news(url: str, title: str = "Noticia") -> News:
    return News(
        title=title,
        summary="Resumen",
        source="example_news_site",
        published_at=datetime(2026, 7, 20, 9, 0, 0),
        url=url,
    )


def _market_data(price: float = 100.0) -> MarketData:
    return MarketData(
        price=price,
        market_cap=1_000_000.0,
        multiples={},
        source="fmp",
        as_of=date(2025, 12, 31),
    )


# --- detect_news_changes -------------------------------------------------------


def test_no_previous_news_means_no_comparison_base() -> None:
    result = detect_news_changes([_news("https://example.test/1")], None)

    assert isinstance(result, NewsChangeResult)
    assert result.has_comparison_base is False
    assert result.new_news == []


def test_empty_previous_news_is_a_valid_comparison_base() -> None:
    result = detect_news_changes([_news("https://example.test/1")], [])

    assert result.has_comparison_base is True
    assert len(result.new_news) == 1


def test_news_with_url_already_cached_is_not_new() -> None:
    previous = [_news("https://example.test/1")]
    current = [_news("https://example.test/1")]

    result = detect_news_changes(current, previous)

    assert result.new_news == []


def test_news_with_new_url_is_flagged_as_new() -> None:
    previous = [_news("https://example.test/1")]
    current = [_news("https://example.test/1"), _news("https://example.test/2")]

    result = detect_news_changes(current, previous)

    assert [item.url for item in result.new_news] == ["https://example.test/2"]


def test_current_news_none_with_previous_present_returns_no_new_items() -> None:
    result = detect_news_changes(None, [_news("https://example.test/1")])

    assert result.has_comparison_base is True
    assert result.new_news == []


# --- detect_valuation_change -----------------------------------------------------


def test_no_previous_market_data_means_no_comparison_base() -> None:
    result = detect_valuation_change(_market_data(), None)

    assert isinstance(result, ValuationChangeResult)
    assert result.has_comparison_base is False
    assert result.price_change is None
    assert result.is_relevant is False


def test_no_current_market_data_means_no_comparison_base() -> None:
    result = detect_valuation_change(None, _market_data())

    assert result.has_comparison_base is False


def test_price_old_zero_is_not_calculable() -> None:
    result = detect_valuation_change(_market_data(price=10.0), _market_data(price=0.0))

    assert result.has_comparison_base is True
    assert result.price_change is None
    assert result.is_relevant is False


def test_does_not_raise_zero_division_error_when_price_old_is_zero() -> None:
    try:
        detect_valuation_change(_market_data(price=10.0), _market_data(price=0.0))
    except ZeroDivisionError:
        pytest.fail("No debe lanzarse ZeroDivisionError; debe devolver None.")


def test_variation_above_threshold_is_relevant() -> None:
    result = detect_valuation_change(
        _market_data(price=110.0), _market_data(price=100.0), threshold=0.05
    )

    assert result.price_change == pytest.approx(0.1)
    assert result.is_relevant is True


def test_variation_below_threshold_is_not_relevant() -> None:
    result = detect_valuation_change(
        _market_data(price=102.0), _market_data(price=100.0), threshold=0.05
    )

    assert result.price_change == pytest.approx(0.02)
    assert result.is_relevant is False


def test_negative_variation_uses_absolute_value_against_threshold() -> None:
    result = detect_valuation_change(
        _market_data(price=80.0), _market_data(price=100.0), threshold=0.05
    )

    assert result.price_change == pytest.approx(-0.2)
    assert result.is_relevant is True


def test_uses_five_percent_as_default_threshold() -> None:
    assert DEFAULT_VALUATION_CHANGE_THRESHOLD == 0.05

    result = detect_valuation_change(_market_data(price=104.0), _market_data(price=100.0))

    assert result.is_relevant is False


# --- detect_changes ------------------------------------------------------------


def test_detect_changes_returns_result_with_ticker_normalized(tmp_path: Path) -> None:
    result = detect_changes("aapl", cache_path=tmp_path)

    assert isinstance(result, ChangeDetectionResult)
    assert result.ticker == "AAPL"


def test_detect_changes_with_no_cache_has_no_comparison_base(tmp_path: Path) -> None:
    result = detect_changes(
        "AAPL",
        current_news=[_news("https://example.test/1")],
        current_market_data=_market_data(),
        cache_path=tmp_path,
    )

    assert result.news_change.has_comparison_base is False
    assert result.valuation_change.has_comparison_base is False


def test_detect_changes_detects_new_news_and_valuation_change(tmp_path: Path) -> None:
    save_news("AAPL", [_news("https://example.test/1")], cache_path=tmp_path)
    save_market_data("AAPL", _market_data(price=100.0), cache_path=tmp_path)

    result = detect_changes(
        "AAPL",
        current_news=[_news("https://example.test/1"), _news("https://example.test/2")],
        current_market_data=_market_data(price=120.0),
        cache_path=tmp_path,
    )

    assert result.news_change.has_comparison_base is True
    assert [n.url for n in result.news_change.new_news] == ["https://example.test/2"]
    assert result.valuation_change.has_comparison_base is True
    assert result.valuation_change.price_change == pytest.approx(0.2)
    assert result.valuation_change.is_relevant is True


def test_detect_changes_propagates_custom_threshold(tmp_path: Path) -> None:
    save_market_data("AAPL", _market_data(price=100.0), cache_path=tmp_path)

    result = detect_changes(
        "AAPL",
        current_market_data=_market_data(price=103.0),
        threshold=0.1,
        cache_path=tmp_path,
    )

    assert result.valuation_change.is_relevant is False


def test_detect_changes_reads_cache_path_from_config_when_not_given_explicitly(
    tmp_path: Path,
) -> None:
    config = {"cache": {"path": str(tmp_path / "from_config")}}
    save_news("AAPL", [], config=config)

    result = detect_changes("AAPL", current_news=[_news("https://example.test/1")], config=config)

    assert result.news_change.has_comparison_base is True
    assert len(result.news_change.new_news) == 1