"""Pruebas para la función de consulta del histórico de investigaciones
(investmentops.data_layer.history.list_research_history).

Cubre la tarea "Implementar una función de consulta que liste las
investigaciones previas guardadas en caché/histórico" (TASKS.md, Fase 7,
"Capa de datos"), sobre los campos ya decididos en
`investmentops/data_layer/HISTORY_MODEL.md`. No prueba de nuevo el
guardado/lectura de cada sección individual (`financial_statement`,
`market_data`, etc., ya cubiertos en `test_data_layer_cache.py` y sus
extensiones): usa directamente `save_*` para preparar el estado de la
caché, y también escribe archivos crudos cuando necesita simular un
`cached_at` faltante o inválido.
"""

import json
from datetime import date, datetime
from pathlib import Path

import pytest

from investmentops.data_layer import Comparables, FinancialStatement, MarketData, PeerComparable
from investmentops.data_layer.cache import (
    CacheError,
    save_comparables,
    save_financial_statement,
    save_market_data,
    save_news,
)
from investmentops.data_layer.history import ResearchHistoryEntry, list_research_history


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


def test_returns_empty_list_when_cache_dir_missing(tmp_path: Path) -> None:
    missing_dir = tmp_path / "does_not_exist"

    result = list_research_history(cache_path=missing_dir)

    assert result == []


def test_returns_empty_list_when_cache_dir_has_no_json_files(tmp_path: Path) -> None:
    result = list_research_history(cache_path=tmp_path)

    assert result == []


def test_lists_single_ticker_with_one_section(tmp_path: Path) -> None:
    save_financial_statement("AAPL", _statement(), cache_path=tmp_path)

    result = list_research_history(cache_path=tmp_path)

    assert len(result) == 1
    entry = result[0]
    assert isinstance(entry, ResearchHistoryEntry)
    assert entry.ticker == "AAPL"
    assert entry.available_data == ["datos fundamentales"]
    assert isinstance(entry.last_updated, datetime)


def test_uses_most_recent_cached_at_across_sections(tmp_path: Path) -> None:
    save_financial_statement("AAPL", _statement(), cache_path=tmp_path)
    save_market_data("AAPL", _market_data(), cache_path=tmp_path)

    result = list_research_history(cache_path=tmp_path)

    entry = result[0]
    with (tmp_path / "AAPL.json").open() as f:
        data = json.load(f)
    fs_cached_at = datetime.fromisoformat(data["financial_statement"]["cached_at"])
    md_cached_at = datetime.fromisoformat(data["market_data"]["cached_at"])
    assert entry.last_updated == max(fs_cached_at, md_cached_at)


def test_available_data_follows_fixed_section_order(tmp_path: Path) -> None:
    """El orden de las etiquetas es fijo (fundamentales, mercado, serie,
    noticias, comparables), no el orden en que se guardaron."""
    save_news("AAPL", [], cache_path=tmp_path)
    save_financial_statement("AAPL", _statement(), cache_path=tmp_path)
    save_market_data("AAPL", _market_data(), cache_path=tmp_path)

    result = list_research_history(cache_path=tmp_path)

    entry = result[0]
    assert entry.available_data == ["datos fundamentales", "datos de mercado", "noticias"]


def test_includes_comparables_label(tmp_path: Path) -> None:
    comparables = Comparables(
        ticker="AAPL",
        peers=[
            PeerComparable(
                ticker="MSFT", financial_statement=_statement(), market_data=_market_data()
            )
        ],
    )
    save_comparables("AAPL", comparables, cache_path=tmp_path)

    result = list_research_history(cache_path=tmp_path)

    assert result[0].available_data == ["comparables"]


def test_lists_multiple_tickers_sorted_alphabetically(tmp_path: Path) -> None:
    save_financial_statement("MSFT", _statement(), cache_path=tmp_path)
    save_financial_statement("AAPL", _statement(), cache_path=tmp_path)

    result = list_research_history(cache_path=tmp_path)

    assert [entry.ticker for entry in result] == ["AAPL", "MSFT"]


def test_skips_file_without_any_recognized_section(tmp_path: Path) -> None:
    (tmp_path / "AAPL.json").write_text(json.dumps({"unknown_section": {}}))

    result = list_research_history(cache_path=tmp_path)

    assert result == []


def test_raises_when_a_present_section_is_missing_cached_at(tmp_path: Path) -> None:
    (tmp_path / "AAPL.json").write_text(
        json.dumps({"financial_statement": {"revenue": 1000.0}})
    )

    with pytest.raises(CacheError, match="cached_at"):
        list_research_history(cache_path=tmp_path)


def test_raises_when_a_present_section_has_invalid_cached_at(tmp_path: Path) -> None:
    (tmp_path / "AAPL.json").write_text(
        json.dumps(
            {"financial_statement": {"revenue": 1000.0, "cached_at": "not-a-date"}}
        )
    )

    with pytest.raises(CacheError, match="formato no reconocible"):
        list_research_history(cache_path=tmp_path)


def test_reads_cache_path_from_config_when_not_given_explicitly(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path / "from_config")}}
    save_financial_statement("AAPL", _statement(), config=config)

    result = list_research_history(config=config)

    assert len(result) == 1
    assert result[0].ticker == "AAPL"