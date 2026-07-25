# investmentops/tests/test_core_orchestrator_watchlist_changes.py
"""Pruebas para la incorporación de la detección de cambios en
`investmentops.core.orchestrator.run_watchlist` (Fase 9, "Orquestador y
CLI" > "Implementar ese comando reutilizando el flujo de la Fase 8,
incorporando la detección de cambios").

No prueba de nuevo `detect_changes`/`mark_changes` en detalle (ya
cubiertos en `test_core_change_detection.py`/
`test_core_change_detection_marking.py`) ni `list_watchlist`/
`investigate_and_generate_reports` (ya cubiertos en sus propios
archivos de prueba de Fase 8): solo la conexión nueva entre
`run_watchlist`, la detección de cambios y el guardado en caché de los
datos normalizados de cada ejecución.
"""

from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock, patch

from investmentops.core.change_detection import ChangeSummary
from investmentops.core.orchestrator import WatchlistRunResult, run_watchlist
from investmentops.data_layer.cache import (
    load_financial_statement,
    load_market_data,
    load_news,
)
from investmentops.data_layer.watchlist import add_to_watchlist
from investmentops.data_providers.contracts import ProviderMetadata, RawProviderData


class _DummyProvider:
    """Proveedor mínimo de prueba con la misma forma que `FMPFundamentalsProvider`."""

    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def fetch(self, ticker: str) -> RawProviderData:
        return RawProviderData(
            ticker=ticker,
            payload=self._payload,
            metadata=ProviderMetadata(
                source="dummy_provider",
                queried_at=datetime.now(timezone.utc),
                reliability="alta",
            ),
        )


class _DummyNewsProvider:
    """Proveedor mínimo de prueba con la misma forma que `FMPNewsProvider`."""

    def __init__(self, payload: list[dict]) -> None:
        self._payload = payload

    def fetch(self, ticker: str) -> RawProviderData:
        return RawProviderData(
            ticker=ticker,
            payload=self._payload,
            metadata=ProviderMetadata(
                source="dummy_news_provider",
                queried_at=datetime.now(timezone.utc),
                reliability="alta",
            ),
        )


def _complete_payload(price: float = 100.0) -> dict:
    return {
        "income_statement": [
            {"date": "2025-12-31", "revenue": 1_000_000.0, "netIncome": 150_000.0}
        ],
        "balance_sheet_statement": [{"date": "2025-12-31", "totalDebt": 400_000.0}],
        "quote": [
            {"price": price, "marketCap": 2_900_000_000_000.0, "timestamp": 1735689600}
        ],
    }


def _news_item(url: str = "https://example.test/news/1") -> dict:
    return {
        "symbol": "AAPL",
        "title": "Noticia",
        "text": "Resumen",
        "site": "example_news_site",
        "publishedDate": "2026-07-18 09:00:00",
        "url": url,
        "source": "dummy_news_provider",
        "queried_at": "2026-07-21T00:00:00+00:00",
    }


def _mock_anthropic_response(text: str = "hallazgo") -> Mock:
    response = Mock()
    response.status_code = 200
    response.json.return_value = {
        "model": "claude-sonnet-5",
        "content": [{"type": "text", "text": text}],
    }
    return response


def _analysis_config(**overrides: object) -> dict:
    config: dict = {
        "agents": {"financial_health": "anthropic", "valuation": "anthropic"},
        "ai_providers": {
            "anthropic": {"api_key": "fake-key"},
            "default": {"provider": "anthropic", "model": "claude-sonnet-5"},
        },
    }
    config.update(overrides)
    return config


@patch("investmentops.ai_providers.anthropic_provider.requests.post")
def test_run_watchlist_returns_one_change_summary_per_ticker(
    mock_post: Mock, tmp_path: Path
) -> None:
    mock_post.side_effect = [
        _mock_anthropic_response("hallazgo salud financiera"),
        _mock_anthropic_response("hallazgo valoración"),
    ]
    config = _analysis_config(
        watchlist={"path": str(tmp_path / "watchlist.json")},
        cache={"path": str(tmp_path / "cache")},
    )
    add_to_watchlist("AAPL", config=config)

    result = run_watchlist(
        config=config,
        provider=_DummyProvider(_complete_payload()),
        news_provider=_DummyNewsProvider([]),
        output_dir=tmp_path / "reports",
    )

    assert isinstance(result, WatchlistRunResult)
    assert len(result.change_summaries) == 1
    assert isinstance(result.change_summaries[0], ChangeSummary)


@patch("investmentops.ai_providers.anthropic_provider.requests.post")
def test_run_watchlist_first_run_has_no_changes_without_previous_cache(
    mock_post: Mock, tmp_path: Path
) -> None:
    mock_post.side_effect = [
        _mock_anthropic_response("hallazgo salud financiera"),
        _mock_anthropic_response("hallazgo valoración"),
    ]
    config = _analysis_config(
        watchlist={"path": str(tmp_path / "watchlist.json")},
        cache={"path": str(tmp_path / "cache")},
    )
    add_to_watchlist("AAPL", config=config)

    result = run_watchlist(
        config=config,
        provider=_DummyProvider(_complete_payload()),
        news_provider=_DummyNewsProvider([_news_item()]),
        output_dir=tmp_path / "reports",
    )

    assert result.change_summaries[0].has_changes is False


@patch("investmentops.ai_providers.anthropic_provider.requests.post")
def test_run_watchlist_saves_normalized_data_to_cache_for_future_runs(
    mock_post: Mock, tmp_path: Path
) -> None:
    mock_post.side_effect = [
        _mock_anthropic_response("hallazgo salud financiera"),
        _mock_anthropic_response("hallazgo valoración"),
    ]
    cache_path = tmp_path / "cache"
    config = _analysis_config(
        watchlist={"path": str(tmp_path / "watchlist.json")},
        cache={"path": str(cache_path)},
    )
    add_to_watchlist("AAPL", config=config)

    run_watchlist(
        config=config,
        provider=_DummyProvider(_complete_payload()),
        news_provider=_DummyNewsProvider([_news_item()]),
        output_dir=tmp_path / "reports",
    )

    assert load_financial_statement("AAPL", cache_path=cache_path) is not None
    assert load_market_data("AAPL", cache_path=cache_path) is not None
    assert load_news("AAPL", cache_path=cache_path) is not None


@patch("investmentops.ai_providers.anthropic_provider.requests.post")
def test_run_watchlist_second_run_detects_new_news_and_price_change(
    mock_post: Mock, tmp_path: Path
) -> None:
    cache_path = tmp_path / "cache"
    config = _analysis_config(
        watchlist={"path": str(tmp_path / "watchlist.json")},
        cache={"path": str(cache_path)},
    )
    add_to_watchlist("AAPL", config=config)

    mock_post.side_effect = [
        _mock_anthropic_response("hallazgo 1"),
        _mock_anthropic_response("hallazgo 2"),
    ]
    run_watchlist(
        config=config,
        provider=_DummyProvider(_complete_payload(price=100.0)),
        news_provider=_DummyNewsProvider([_news_item("https://example.test/news/1")]),
        output_dir=tmp_path / "reports",
    )

    mock_post.side_effect = [
        _mock_anthropic_response("hallazgo 3"),
        _mock_anthropic_response("hallazgo 4"),
    ]
    result = run_watchlist(
        config=config,
        provider=_DummyProvider(_complete_payload(price=130.0)),
        news_provider=_DummyNewsProvider(
            [
                _news_item("https://example.test/news/1"),
                _news_item("https://example.test/news/2"),
            ]
        ),
        output_dir=tmp_path / "reports",
    )

    summary = result.change_summaries[0]
    assert summary.has_changes is True
    assert any("noticia nueva" in description for description in summary.descriptions)
    assert any("subió" in description for description in summary.descriptions)
    assert any("30.0%" in description for description in summary.descriptions)


def test_run_watchlist_returns_empty_change_summaries_for_empty_watchlist(
    tmp_path: Path,
) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}

    result = run_watchlist(config=config)

    assert result.tickers == []
    assert result.results == []
    assert result.report_paths == []
    assert result.change_summaries == []