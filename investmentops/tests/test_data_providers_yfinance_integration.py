# investmentops/tests/test_data_providers_yfinance_integration.py
"""Pruebas de la integración con yfinance como proveedor de datos.

Cubre tres puntos de la integración del stack Ollama + Gemini + yfinance
que antes no tenían cobertura:

1. `YahooFinanceComparablesProvider` es una clase de nivel de módulo y
   descubre pares reales a partir de la industria del emisor. Antes
   estaba anidada dentro de `FMPComparablesProvider` (por lo que el
   `import` de `investmentops.core.orchestrator.fetch_peer_tickers`
   fallaba) y siempre devolvía `peersList: []`, lo que dejaba el motor de
   comparables sin datos con los que trabajar.
2. `_resolve_quote_timestamp` usa la marca de tiempo real del mercado en
   vez de la hora actual.
3. `_describe_yfinance_failure` traduce un fallo de TLS a un mensaje
   accionable en vez de propagar el texto crudo de `curl_cffi`.

Todas las llamadas de red se simulan (mockean): la suite no debe depender
de conectividad ni de que Yahoo responda.
"""

from datetime import datetime, timezone
from unittest.mock import Mock, patch

import pytest

from investmentops.data_providers.comparables import (
    DEFAULT_YFINANCE_PEER_LIMIT,
    YahooFinanceComparablesProvider,
    _extract_peer_symbols,
)
from investmentops.data_providers.contracts import DataProvider, DataProviderError
from investmentops.data_providers.yfinance import (
    _describe_yfinance_failure,
    _resolve_quote_timestamp,
)


class _FakeIndex:
    """Sustituto mínimo del índice de un `DataFrame` de pandas."""

    def __init__(self, symbols: list[str]) -> None:
        self.index = symbols


def _fake_yf(
    info: dict,
    *,
    industry_symbols: list[str] | None = None,
    sector_symbols: list[str] | None = None,
) -> Mock:
    fake = Mock()
    fake.Ticker.return_value = Mock(info=info)

    if industry_symbols is None:
        fake.Industry.side_effect = Exception("sin datos de industria")
    else:
        fake.Industry.return_value = Mock(top_companies=_FakeIndex(industry_symbols))

    if sector_symbols is None:
        fake.Sector.side_effect = Exception("sin datos de sector")
    else:
        fake.Sector.return_value = Mock(top_companies=_FakeIndex(sector_symbols))

    return fake


# ---------------------------------------------------------------------------
# Comparables
# ---------------------------------------------------------------------------


def test_comparables_provider_satisfies_data_provider_protocol() -> None:
    assert isinstance(YahooFinanceComparablesProvider(), DataProvider)


def test_comparables_provider_is_importable_at_module_level() -> None:
    """Regresión: la clase estaba anidada dentro de `FMPComparablesProvider`.

    `fetch_peer_tickers` la importa desde el módulo cuando se configura
    `[data_providers.comparables].provider = "yfinance"`; anidada, ese
    import fallaba con `ImportError` en tiempo de ejecución.
    """
    from investmentops.data_providers import comparables as module

    assert isinstance(getattr(module, "YahooFinanceComparablesProvider"), type)


def test_comparables_provider_rejects_empty_ticker() -> None:
    with pytest.raises(DataProviderError, match="ticker no puede estar vacío"):
        YahooFinanceComparablesProvider().fetch("   ")


def test_comparables_provider_returns_industry_peers() -> None:
    fake = _fake_yf(
        {"industryKey": "consumer-electronics", "sectorKey": "technology"},
        industry_symbols=["AAPL", "SONY", "GPRO"],
    )

    with patch.dict("sys.modules", {"yfinance": fake}):
        result = YahooFinanceComparablesProvider().fetch("aapl")

    assert result.ticker == "AAPL"
    assert result.metadata.source == "yfinance"
    # La empresa analizada nunca es par de sí misma.
    assert result.payload[0]["peersList"] == ["SONY", "GPRO"]
    fake.Industry.assert_called_once_with("consumer-electronics")


def test_comparables_provider_prefers_industry_over_sector() -> None:
    """El sector agrupa negocios no comparables entre sí; la industria no."""
    fake = _fake_yf(
        {"industryKey": "consumer-electronics", "sectorKey": "technology"},
        industry_symbols=["SONY"],
        sector_symbols=["MSFT"],
    )

    with patch.dict("sys.modules", {"yfinance": fake}):
        result = YahooFinanceComparablesProvider().fetch("AAPL")

    assert result.payload[0]["peersList"] == ["SONY"]
    fake.Sector.assert_not_called()


def test_comparables_provider_falls_back_to_sector() -> None:
    fake = _fake_yf(
        {"sectorKey": "technology"},
        industry_symbols=None,
        sector_symbols=["MSFT", "GOOG"],
    )

    with patch.dict("sys.modules", {"yfinance": fake}):
        result = YahooFinanceComparablesProvider().fetch("AAPL")

    assert result.payload[0]["peersList"] == ["MSFT", "GOOG"]


def test_comparables_provider_respects_peer_limit() -> None:
    fake = _fake_yf(
        {"industryKey": "banks"},
        industry_symbols=[f"P{index}" for index in range(30)],
    )

    with patch.dict("sys.modules", {"yfinance": fake}):
        result = YahooFinanceComparablesProvider(peer_limit=3).fetch("BAC")

    assert result.payload[0]["peersList"] == ["P0", "P1", "P2"]


def test_comparables_provider_default_limit_is_applied() -> None:
    fake = _fake_yf(
        {"industryKey": "banks"},
        industry_symbols=[f"P{index}" for index in range(30)],
    )

    with patch.dict("sys.modules", {"yfinance": fake}):
        result = YahooFinanceComparablesProvider().fetch("BAC")

    assert len(result.payload[0]["peersList"]) == DEFAULT_YFINANCE_PEER_LIMIT


def test_comparables_provider_returns_empty_list_without_classification() -> None:
    """Sin clasificación no se inventan pares: se devuelve una lista vacía.

    El motor de comparables ya sabe manejar ese caso emitiendo su
    limitación explícita, así que no debe levantarse una excepción.
    """
    fake = _fake_yf({}, industry_symbols=None, sector_symbols=None)

    with patch.dict("sys.modules", {"yfinance": fake}):
        result = YahooFinanceComparablesProvider().fetch("XYZ")

    assert result.payload[0]["peersList"] == []


def test_comparables_provider_survives_network_failure() -> None:
    fake = Mock()
    fake.Ticker.side_effect = Exception("sin conexión")

    with patch.dict("sys.modules", {"yfinance": fake}):
        result = YahooFinanceComparablesProvider().fetch("AAPL")

    assert result.payload[0]["peersList"] == []


def test_comparables_payload_carries_provenance() -> None:
    fake = _fake_yf({"industryKey": "banks"}, industry_symbols=["JPM"])

    with patch.dict("sys.modules", {"yfinance": fake}):
        result = YahooFinanceComparablesProvider().fetch("BAC")

    item = result.payload[0]
    assert item["source"] == "yfinance"
    assert item["queried_at"] == result.metadata.queried_at.isoformat()


@pytest.mark.parametrize("top_companies", [None, object()])
def test_extract_peer_symbols_handles_missing_data(top_companies: object) -> None:
    assert _extract_peer_symbols(top_companies) == []


# ---------------------------------------------------------------------------
# Marca de tiempo de la cotización
# ---------------------------------------------------------------------------


def test_quote_timestamp_prefers_regular_market_time() -> None:
    assert _resolve_quote_timestamp({"regularMarketTime": 1700000000}) == 1700000000


def test_quote_timestamp_accepts_datetime() -> None:
    moment = datetime(2024, 5, 1, 20, 0, tzinfo=timezone.utc)

    assert _resolve_quote_timestamp({"regularMarketTime": moment}) == int(
        moment.timestamp()
    )


def test_quote_timestamp_falls_back_to_now_when_absent() -> None:
    before = int(datetime.now(timezone.utc).timestamp())

    resolved = _resolve_quote_timestamp({})

    assert resolved >= before


@pytest.mark.parametrize("value", [None, 0, True])
def test_quote_timestamp_ignores_invalid_values(value: object) -> None:
    before = int(datetime.now(timezone.utc).timestamp())

    resolved = _resolve_quote_timestamp({"regularMarketTime": value})

    assert resolved >= before


# ---------------------------------------------------------------------------
# Traducción de errores
# ---------------------------------------------------------------------------


def test_tls_failure_message_is_actionable() -> None:
    """El fallo de TLS por interceptación corporativa es muy común.

    Sin traducción, el usuario recibe el texto crudo de `curl_cffi`, que
    no indica qué hacer.
    """
    message = _describe_yfinance_failure(
        "AAPL",
        Exception("curl: (60) SSL certificate: self signed certificate in chain"),
    )

    assert "AAPL" in message
    assert "CURL_CA_BUNDLE" in message
    # El diagnóstico original nunca se oculta.
    assert "self signed certificate" in message


def test_generic_failure_message_keeps_original_detail() -> None:
    message = _describe_yfinance_failure("AAPL", Exception("404 not found"))

    assert message == "No se pudo consultar yfinance para 'AAPL': 404 not found"
