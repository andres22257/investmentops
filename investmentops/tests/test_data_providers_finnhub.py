# investmentops/tests/test_data_providers_finnhub.py
"""Pruebas para el cliente mínimo de Finnhub
(investmentops.data_providers.finnhub.FinnhubFundamentalsProvider).

Cubre la tarea "Escribir pruebas para `FinnhubFundamentalsProvider`,
mockeando sus llamadas HTTP, siguiendo el mismo patrón de
`investmentops/tests/test_data_providers_fundamentals.py`" (TASKS.md,
Fase 10, "Primer proveedor de datos fundamentales alternativo
(Finnhub)"). No prueba la transformación del payload al modelo de
dominio normalizado (ya cubierta por `financial_statement_from_raw`/
`market_data_from_raw`, Fase 1): solo el contrato `DataProvider` de este
cliente concreto. Como este cliente hace llamadas HTTP reales a la API
de Finnhub, todas las pruebas simulan (mockean) `requests.get` en vez de
depender de una llamada de red real o de una API key válida.
"""

from unittest.mock import Mock, patch

import pytest
import requests

from investmentops.data_providers import DataProvider
from investmentops.data_providers.contracts import DataProviderError, RawProviderData
from investmentops.data_providers.finnhub import (
    DEFAULT_BASE_URL,
    FinnhubFundamentalsProvider,
)


def _mock_response(json_data: object, status_code: int = 200) -> Mock:
    response = Mock()
    response.status_code = status_code
    response.json.return_value = json_data
    return response


def _reports_response(
    end_date: str = "2025-12-31",
    revenue: float = 1_000_000.0,
    net_income: float = 150_000.0,
    total_debt: float = 400_000.0,
) -> dict:
    return {
        "data": [
            {
                "endDate": end_date,
                "report": {
                    "ic": [
                        {"concept": "us-gaap_Revenues", "value": revenue},
                        {"concept": "us-gaap_NetIncomeLoss", "value": net_income},
                    ],
                    "bs": [
                        {"concept": "us-gaap_Liabilities", "value": total_debt},
                    ],
                },
            }
        ]
    }


def _quote_response(price: float = 150.0, timestamp: int = 1735689600) -> dict:
    return {"c": price, "h": price + 5, "l": price - 5, "o": price, "pc": price, "t": timestamp}


def _profile_response(market_cap_millions: float = 2_000.0) -> dict:
    return {"marketCapitalization": market_cap_millions, "name": "Example Inc."}


def test_provider_satisfies_data_provider_protocol() -> None:
    provider = FinnhubFundamentalsProvider(api_key="fake-key")

    assert isinstance(provider, DataProvider)


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_returns_raw_provider_data_for_valid_ticker(mock_get: Mock) -> None:
    mock_get.side_effect = [
        _mock_response(_reports_response()),
        _mock_response(_quote_response()),
        _mock_response(_profile_response()),
    ]

    provider = FinnhubFundamentalsProvider(api_key="fake-key")
    result = provider.fetch("aapl")

    assert isinstance(result, RawProviderData)
    assert result.ticker == "AAPL"
    assert result.payload["income_statement"] == [
        {"date": "2025-12-31", "revenue": 1_000_000.0, "netIncome": 150_000.0}
    ]
    assert result.payload["balance_sheet_statement"] == [
        {"date": "2025-12-31", "totalDebt": 400_000.0}
    ]
    assert result.payload["quote"] == [
        {"price": 150.0, "marketCap": 2_000_000_000.0, "timestamp": 1735689600}
    ]
    assert result.metadata.source == "finnhub"
    assert result.metadata.reliability == "alta"
    assert mock_get.call_count == 3


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_normalizes_end_date_with_time_to_date_only(mock_get: Mock) -> None:
    mock_get.side_effect = [
        _mock_response(_reports_response(end_date="2025-09-27 00:00:00")),
        _mock_response(_quote_response()),
        _mock_response(_profile_response()),
    ]

    provider = FinnhubFundamentalsProvider(api_key="fake-key")
    result = provider.fetch("AAPL")

    assert result.payload["income_statement"] == [
        {"date": "2025-09-27", "revenue": 1_000_000.0, "netIncome": 150_000.0}
    ]
    assert result.payload["balance_sheet_statement"] == [
        {"date": "2025-09-27", "totalDebt": 400_000.0}
    ]


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_converts_market_cap_from_millions_to_absolute(mock_get: Mock) -> None:
    mock_get.side_effect = [
        _mock_response(_reports_response()),
        _mock_response(_quote_response()),
        _mock_response(_profile_response(market_cap_millions=3_500.25)),
    ]

    provider = FinnhubFundamentalsProvider(api_key="fake-key")
    result = provider.fetch("AAPL")

    assert result.payload["quote"][0]["marketCap"] == pytest.approx(3_500_250_000.0)


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_sends_symbol_and_token_as_query_params(mock_get: Mock) -> None:
    mock_get.side_effect = [
        _mock_response(_reports_response()),
        _mock_response(_quote_response()),
        _mock_response(_profile_response()),
    ]

    provider = FinnhubFundamentalsProvider(api_key="my-secret-key")
    provider.fetch("AAPL")

    reports_call, quote_call, profile_call = mock_get.call_args_list
    assert reports_call.kwargs["params"] == {
        "symbol": "AAPL",
        "freq": "annual",
        "token": "my-secret-key",
    }
    assert quote_call.kwargs["params"] == {"symbol": "AAPL", "token": "my-secret-key"}
    assert profile_call.kwargs["params"] == {"symbol": "AAPL", "token": "my-secret-key"}


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_normalizes_ticker_to_uppercase(mock_get: Mock) -> None:
    mock_get.side_effect = [
        _mock_response(_reports_response()),
        _mock_response(_quote_response()),
        _mock_response(_profile_response()),
    ]

    provider = FinnhubFundamentalsProvider(api_key="fake-key")
    result = provider.fetch("ecopetrol.cl")

    assert result.ticker == "ECOPETROL.CL"
    assert mock_get.call_args_list[0].kwargs["params"]["symbol"] == "ECOPETROL.CL"


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_historical_returns_raw_provider_data_for_valid_ticker(
    mock_get: Mock,
) -> None:
    reports = {
        "data": [
            {
                "endDate": "2025-12-31",
                "report": {
                    "ic": [
                        {"concept": "us-gaap_Revenues", "value": 1_000_000.0},
                        {"concept": "us-gaap_NetIncomeLoss", "value": 150_000.0},
                    ],
                    "bs": [{"concept": "us-gaap_Liabilities", "value": 400_000.0}],
                },
            }
        ]
    }
    mock_get.side_effect = [_mock_response(reports)]

    provider = FinnhubFundamentalsProvider(api_key="fake-key")
    result = provider.fetch_historical("aapl")

    assert isinstance(result, RawProviderData)
    assert result.ticker == "AAPL"
    assert result.payload["income_statement"] == [
        {"date": "2025-12-31", "revenue": 1_000_000.0, "netIncome": 150_000.0, "source": "finnhub", "queried_at": result.payload["income_statement"][0]["queried_at"]}
    ]
    assert result.payload["balance_sheet_statement"] == [
        {"date": "2025-12-31", "totalDebt": 400_000.0, "source": "finnhub", "queried_at": result.payload["balance_sheet_statement"][0]["queried_at"]}
    ]
    assert result.metadata.source == "finnhub"
    assert result.metadata.reliability == "alta"
    assert mock_get.call_count == 1


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_historical_sends_freq_query_param(mock_get: Mock) -> None:
    mock_get.side_effect = [
        _mock_response(_reports_response()),
    ]

    provider = FinnhubFundamentalsProvider(api_key="my-secret-key")
    provider.fetch_historical("AAPL", period="quarter", limit=3)

    assert mock_get.call_args_list[0].kwargs["params"] == {
        "symbol": "AAPL",
        "freq": "quarterly",
        "token": "my-secret-key",
    }


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_historical_normalizes_end_date_with_time_to_date_only(
    mock_get: Mock,
) -> None:
    reports = {
        "data": [
            {
                "endDate": "2025-09-27 00:00:00",
                "report": {
                    "ic": [
                        {"concept": "us-gaap_Revenues", "value": 1_000_000.0},
                        {"concept": "us-gaap_NetIncomeLoss", "value": 150_000.0},
                    ],
                    "bs": [{"concept": "us-gaap_Liabilities", "value": 400_000.0}],
                },
            }
        ]
    }
    mock_get.side_effect = [_mock_response(reports)]

    provider = FinnhubFundamentalsProvider(api_key="fake-key")
    result = provider.fetch_historical("AAPL")

    assert result.payload["income_statement"][0]["date"] == "2025-09-27"
    assert result.payload["balance_sheet_statement"][0]["date"] == "2025-09-27"


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_skips_period_when_revenue_concept_not_found(mock_get: Mock) -> None:
    """Un periodo sin ningún concepto de ingresos/utilidad neta reconocido
    no se incluye en income_statement, pero sí puede aportar a
    balance_sheet_statement si su concepto de deuda sí se encuentra."""
    reports = {
        "data": [
            {
                "endDate": "2025-12-31",
                "report": {
                    "ic": [{"concept": "us-gaap_UnknownConcept", "value": 999.0}],
                    "bs": [{"concept": "us-gaap_Liabilities", "value": 400_000.0}],
                },
            }
        ]
    }
    mock_get.side_effect = [
        _mock_response(reports),
        _mock_response(_quote_response()),
        _mock_response(_profile_response()),
    ]

    provider = FinnhubFundamentalsProvider(api_key="fake-key")
    result = provider.fetch("AAPL")

    assert result.payload["income_statement"] == []
    assert result.payload["balance_sheet_statement"] == [
        {"date": "2025-12-31", "totalDebt": 400_000.0}
    ]


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_uses_first_matching_candidate_concept(mock_get: Mock) -> None:
    """Si el concepto de mayor prioridad no aparece, debe usarse el
    siguiente candidato de la lista (ver _REVENUE_CONCEPTS)."""
    reports = {
        "data": [
            {
                "endDate": "2025-12-31",
                "report": {
                    "ic": [
                        {
                            "concept": "us-gaap_RevenueFromContractWithCustomerExcludingAssessedTax",
                            "value": 777_000.0,
                        },
                        {"concept": "us-gaap_ProfitLoss", "value": 55_000.0},
                    ],
                    "bs": [{"concept": "us-gaap_LiabilitiesCurrent", "value": 111_000.0}],
                },
            }
        ]
    }
    mock_get.side_effect = [
        _mock_response(reports),
        _mock_response(_quote_response()),
        _mock_response(_profile_response()),
    ]

    provider = FinnhubFundamentalsProvider(api_key="fake-key")
    result = provider.fetch("AAPL")

    assert result.payload["income_statement"] == [
        {"date": "2025-12-31", "revenue": 777_000.0, "netIncome": 55_000.0}
    ]
    assert result.payload["balance_sheet_statement"] == [
        {"date": "2025-12-31", "totalDebt": 111_000.0}
    ]


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_quote_empty_when_price_or_market_cap_missing(mock_get: Mock) -> None:
    mock_get.side_effect = [
        _mock_response(_reports_response()),
        _mock_response({"c": None, "t": 1735689600}),
        _mock_response(_profile_response()),
    ]

    provider = FinnhubFundamentalsProvider(api_key="fake-key")
    result = provider.fetch("AAPL")

    assert result.payload["quote"] == []


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_raises_when_no_period_has_usable_concepts(mock_get: Mock) -> None:
    reports = {
        "data": [
            {
                "endDate": "2025-12-31",
                "report": {
                    "ic": [{"concept": "us-gaap_UnknownConcept", "value": 1.0}],
                    "bs": [{"concept": "us-gaap_UnknownConcept", "value": 1.0}],
                },
            }
        ]
    }
    mock_get.return_value = _mock_response(reports)

    provider = FinnhubFundamentalsProvider(api_key="fake-key")

    with pytest.raises(DataProviderError, match="no existe"):
        provider.fetch("NOPE")


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_raises_when_reports_data_is_empty(mock_get: Mock) -> None:
    mock_get.return_value = _mock_response({"data": []})

    provider = FinnhubFundamentalsProvider(api_key="fake-key")

    with pytest.raises(DataProviderError, match="no existe"):
        provider.fetch("NOPE")


def test_fetch_rejects_empty_ticker() -> None:
    provider = FinnhubFundamentalsProvider(api_key="fake-key")

    with pytest.raises(DataProviderError, match="no puede estar vacío"):
        provider.fetch("   ")


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_raises_data_provider_error_on_network_failure(mock_get: Mock) -> None:
    mock_get.side_effect = requests.ConnectionError("boom")

    provider = FinnhubFundamentalsProvider(api_key="fake-key")

    with pytest.raises(DataProviderError, match="No se pudo contactar"):
        provider.fetch("AAPL")


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_raises_data_provider_error_on_unauthorized(mock_get: Mock) -> None:
    mock_get.return_value = _mock_response({}, status_code=401)

    provider = FinnhubFundamentalsProvider(api_key="bad-key")

    with pytest.raises(DataProviderError, match="rechazó"):
        provider.fetch("AAPL")


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_raises_data_provider_error_on_rate_limit(mock_get: Mock) -> None:
    mock_get.return_value = _mock_response({}, status_code=429)

    provider = FinnhubFundamentalsProvider(api_key="fake-key")

    with pytest.raises(DataProviderError, match="límite de tasa"):
        provider.fetch("AAPL")


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_raises_data_provider_error_on_server_error(mock_get: Mock) -> None:
    mock_get.return_value = _mock_response({}, status_code=500)

    provider = FinnhubFundamentalsProvider(api_key="fake-key")

    with pytest.raises(DataProviderError, match="error \\(500\\)"):
        provider.fetch("AAPL")


@patch("investmentops.data_providers.finnhub.requests.get")
def test_fetch_raises_data_provider_error_on_invalid_json(mock_get: Mock) -> None:
    bad_response = Mock()
    bad_response.status_code = 200
    bad_response.json.side_effect = ValueError("not json")
    mock_get.return_value = bad_response

    provider = FinnhubFundamentalsProvider(api_key="fake-key")

    with pytest.raises(DataProviderError, match="no se pudo interpretar"):
        provider.fetch("AAPL")


def test_constructor_raises_without_api_key() -> None:
    with pytest.raises(DataProviderError, match="Falta la API key"):
        FinnhubFundamentalsProvider(
            config={"data_providers": {"fundamentals_finnhub": {}}}
        )


def test_constructor_reads_api_key_and_base_url_from_config() -> None:
    config = {
        "data_providers": {
            "fundamentals_finnhub": {
                "api_key": "from-config",
                "base_url": "https://example.test/api",
            }
        }
    }

    provider = FinnhubFundamentalsProvider(config=config)

    assert provider._api_key == "from-config"
    assert provider._base_url == "https://example.test/api"


def test_constructor_uses_default_base_url_when_not_configured() -> None:
    provider = FinnhubFundamentalsProvider(
        config={"data_providers": {"fundamentals_finnhub": {"api_key": "k"}}}
    )

    assert provider._base_url == DEFAULT_BASE_URL


def test_constructor_does_not_read_from_fundamentals_section() -> None:
    """La API key de [data_providers.fundamentals] (FMP) no debe usarse
    aquí: [data_providers.fundamentals_finnhub] es una sección separada
    (ver FINNHUB_MAPPING.md)."""
    config = {
        "data_providers": {
            "fundamentals": {"api_key": "fmp-key"},
        }
    }

    with pytest.raises(DataProviderError, match="Falta la API key"):
        FinnhubFundamentalsProvider(config=config)