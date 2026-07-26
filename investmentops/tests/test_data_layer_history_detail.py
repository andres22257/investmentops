"""Pruebas para la función que recupera el detalle de una investigación
previa específica (investmentops.data_layer.history.get_research_detail).

Cubre la tarea "Implementar una función que recupere el detalle de una
investigación previa específica sin volver a ejecutarlas" (TASKS.md,
Fase 7, "Capa de datos"). No prueba de nuevo el guardado/lectura de cada
sección individual (`financial_statement`, `market_data`, etc., ya
cubiertos en `test_data_layer_cache.py` y sus extensiones) ni
`list_research_history` (ya cubierta en `test_data_layer_history.py`):
usa directamente `save_*` para preparar el estado de la caché.
"""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from investmentops.data_layer import Comparables, FinancialStatement, MarketData, News, PeerComparable
from investmentops.data_layer.cache import (
    CacheError,
    DEFAULT_MAX_AGE,
    save_comparables,
    save_financial_statement,
    save_financial_statement_series,
    save_market_data,
    save_news,
)
from investmentops.data_layer.financial_statement_series import (
    FinancialStatementSeries,
)
from investmentops.data_layer.history import ResearchDetail, get_research_detail


def _statement() -> FinancialStatement:
    return FinancialStatement(
        revenue=1_000_000.0,
        net_income=150_000.0,
        debt=400_000.0,
        source="fmp",
        period_end=date(2025, 12, 31),
    )


def _market_data() -> MarketData:
    return MarketData(
        price=185.5,
        market_cap=2_900_000_000_000.0,
        multiples={},
        source="fmp",
        as_of=date(2025, 12, 31),
    )


def _news_item() -> News:
    return News(
        title="Apple anuncia nuevo producto",
        summary="Resumen de la noticia...",
        source="example_news_site",
        published_at=datetime(2026, 7, 15, 9, 0, 0),
        url="https://example.test/news/1",
    )


def test_returns_none_when_ticker_has_no_cache_file(tmp_path: Path) -> None:
    result = get_research_detail("AAPL", cache_path=tmp_path)

    assert result is None


def test_returns_none_when_file_has_no_recognized_section(tmp_path: Path) -> None:
    (tmp_path / "AAPL.json").write_text('{"unknown_section": {}}')

    result = get_research_detail("AAPL", cache_path=tmp_path)

    assert result is None


def test_returns_detail_with_only_financial_statement(tmp_path: Path) -> None:
    save_financial_statement("AAPL", _statement(), cache_path=tmp_path)

    result = get_research_detail("AAPL", cache_path=tmp_path)

    assert isinstance(result, ResearchDetail)
    assert result.ticker == "AAPL"
    assert result.financial_statement == _statement()
    assert result.market_data is None
    assert result.financial_statement_series is None
    assert result.news is None
    assert result.comparables is None


def test_returns_detail_with_all_sections_present(tmp_path: Path) -> None:
    series = FinancialStatementSeries(ticker="AAPL", statements=[_statement()])
    comparables = Comparables(
        ticker="AAPL",
        peers=[
            PeerComparable(
                ticker="MSFT", financial_statement=_statement(), market_data=_market_data()
            )
        ],
    )

    save_financial_statement("AAPL", _statement(), cache_path=tmp_path)
    save_market_data("AAPL", _market_data(), cache_path=tmp_path)
    save_financial_statement_series("AAPL", series, cache_path=tmp_path)
    save_news("AAPL", [_news_item()], cache_path=tmp_path)
    save_comparables("AAPL", comparables, cache_path=tmp_path)

    result = get_research_detail("AAPL", cache_path=tmp_path)

    assert result.financial_statement == _statement()
    assert result.market_data == _market_data()
    assert result.financial_statement_series == series
    assert result.news == [_news_item()]
    assert result.comparables == comparables


def test_returns_empty_news_list_not_none_when_cached_as_empty(tmp_path: Path) -> None:
    """Una lista de noticias vacía cacheada ([]) es distinta de "nunca se
    cacheó" (None)."""
    save_financial_statement("AAPL", _statement(), cache_path=tmp_path)
    save_news("AAPL", [], cache_path=tmp_path)

    result = get_research_detail("AAPL", cache_path=tmp_path)

    assert result.news == []
    assert result.news is not None


def test_is_case_insensitive_on_ticker(tmp_path: Path) -> None:
    save_financial_statement("AAPL", _statement(), cache_path=tmp_path)

    result = get_research_detail("aapl", cache_path=tmp_path)

    assert result.ticker == "AAPL"
    assert result.financial_statement == _statement()


def test_ignores_normal_staleness_threshold(tmp_path: Path) -> None:
    """A diferencia del uso normal de load_*, esta función debe devolver
    datos cacheados aunque superen DEFAULT_MAX_AGE (24 horas): el
    propósito es ver el detalle histórico, no decidir si refrescar."""
    stale_cached_at = (
        datetime.now(timezone.utc) - DEFAULT_MAX_AGE - timedelta(days=10)
    ).isoformat()
    file_path = tmp_path / "AAPL.json"
    file_path.write_text(
        '{"financial_statement": {'
        '"revenue": 1000000.0, "net_income": 150000.0, "debt": 400000.0, '
        '"source": "fmp", "period_end": "2025-12-31", '
        f'"cached_at": "{stale_cached_at}"'
        "}}"
    )

    result = get_research_detail("AAPL", cache_path=tmp_path)

    assert result is not None
    assert result.financial_statement == _statement()


def test_raises_when_ticker_is_empty(tmp_path: Path) -> None:
    with pytest.raises(CacheError, match="no puede estar vacío"):
        get_research_detail("   ", cache_path=tmp_path)


def test_raises_when_a_section_is_corrupted(tmp_path: Path) -> None:
    file_path = tmp_path / "AAPL.json"
    cached_at = datetime.now(timezone.utc).isoformat()
    file_path.write_text(
        '{"financial_statement": {"revenue": 1000000.0, '
        '"cached_at": "' + cached_at + '"}}',
        encoding="utf-8",
    )

    with pytest.raises(CacheError, match="corrupta o incompleta"):
        get_research_detail("AAPL", cache_path=tmp_path)


def test_reads_cache_path_from_config_when_not_given_explicitly(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path / "from_config")}}
    save_financial_statement("AAPL", _statement(), config=config)

    result = get_research_detail("AAPL", config=config)

    assert result is not None
    assert result.financial_statement == _statement()