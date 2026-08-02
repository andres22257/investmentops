# investmentops/tests/test_data_providers_news_selection.py
"""Pruebas para la resolución y construcción del proveedor de noticias.

Cubre la selección de proveedor de noticias en
`investmentops.data_providers.news`, incluyendo el valor por defecto
`DEFAULT_NEWS_PROVIDER` y la fábrica `build_news_provider`.
"""

import pytest

from investmentops.data_providers.contracts import DataProviderError
from investmentops.data_providers.news import (
    DEFAULT_NEWS_PROVIDER,
    FMPNewsProvider,
    FinnhubNewsProvider,
    YahooFinanceNewsProvider,
    build_news_provider,
    resolve_news_provider,
)


def test_resolves_explicit_news_provider_from_config() -> None:
    config = {"data_providers": {"news": {"provider": "fmp"}}}

    result = resolve_news_provider(config)

    assert result == "fmp"


def test_defaults_to_yfinance_when_provider_key_missing() -> None:
    config = {"data_providers": {"news": {"api_key": "fake-key"}}}

    result = resolve_news_provider(config)

    assert result == "yfinance"
    assert result == DEFAULT_NEWS_PROVIDER


def test_defaults_to_yfinance_when_provider_value_is_empty_string() -> None:
    config = {"data_providers": {"news": {"provider": ""}}}

    result = resolve_news_provider(config)

    assert result == "yfinance"


def test_defaults_to_yfinance_when_provider_value_is_only_whitespace() -> None:
    config = {"data_providers": {"news": {"provider": "   "}}}

    result = resolve_news_provider(config)

    assert result == "yfinance"


def test_defaults_to_yfinance_when_news_section_missing() -> None:
    config = {"data_providers": {}}

    result = resolve_news_provider(config)

    assert result == "yfinance"


def test_defaults_to_yfinance_when_data_providers_section_missing() -> None:
    config: dict = {}

    result = resolve_news_provider(config)

    assert result == "yfinance"


def test_strips_whitespace_around_configured_provider_name() -> None:
    config = {"data_providers": {"news": {"provider": "  yfinance  "}}}

    result = resolve_news_provider(config)

    assert result == "yfinance"


def test_builds_default_finnhub_provider_from_config() -> None:
    config = {"data_providers": {"news": {"api_key": "fake-key"}}}

    provider = build_news_provider("finnhub", config=config)

    assert isinstance(provider, FinnhubNewsProvider)


def test_builds_default_fmp_provider_from_config() -> None:
    config = {"data_providers": {"news": {"api_key": "fake-key"}}}

    provider = build_news_provider("fmp", config=config)

    assert isinstance(provider, FMPNewsProvider)


def test_builds_yfinance_provider_from_config() -> None:
    config = {"data_providers": {"news": {"api_key": "fake-key"}}}

    provider = build_news_provider("yfinance", config=config)

    assert isinstance(provider, YahooFinanceNewsProvider)


def test_build_news_provider_rejects_unknown_provider() -> None:
    with pytest.raises(DataProviderError, match="No hay una integración concreta"):
        build_news_provider("unknown", config={"data_providers": {"news": {}}})
