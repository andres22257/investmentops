# investmentops/tests/test_data_providers_selection.py
"""Pruebas para la resolución de proveedor de datos fundamentales
(investmentops.data_providers.selection.resolve_fundamentals_provider).

Cubre la tarea "Implementar la función de resolución
`resolve_fundamentals_provider(config) -> str` (o equivalente)..."
(TASKS.md, Fase 10, "Diseño del mecanismo de selección/factory para
proveedores de datos"), sobre la decisión ya documentada en
`investmentops/data_providers/PROVIDER_SELECTION.md`. Mismo patrón de
pruebas ya usado en `test_ai_providers_selection.py`. No prueba
`build_fundamentals_provider` (ya cubierta en
`test_data_providers_factory.py`): solo la resolución del nombre.
"""

from investmentops.data_providers.selection import (
    DEFAULT_FUNDAMENTALS_PROVIDER,
    resolve_fundamentals_provider,
)


def test_resolves_explicit_provider_from_config() -> None:
    config = {"data_providers": {"fundamentals": {"provider": "finnhub"}}}

    result = resolve_fundamentals_provider(config)

    assert result == "finnhub"


def test_defaults_to_yfinance_when_provider_key_missing() -> None:
    config = {"data_providers": {"fundamentals": {"api_key": "fake-key"}}}

    result = resolve_fundamentals_provider(config)

    assert result == "yfinance"
    assert result == DEFAULT_FUNDAMENTALS_PROVIDER


def test_defaults_to_yfinance_when_provider_value_is_empty_string() -> None:
    config = {"data_providers": {"fundamentals": {"provider": ""}}}

    result = resolve_fundamentals_provider(config)

    assert result == "yfinance"


def test_defaults_to_yfinance_when_provider_value_is_only_whitespace() -> None:
    config = {"data_providers": {"fundamentals": {"provider": "   "}}}

    result = resolve_fundamentals_provider(config)

    assert result == "yfinance"


def test_defaults_to_yfinance_when_fundamentals_section_missing() -> None:
    config = {"data_providers": {}}

    result = resolve_fundamentals_provider(config)

    assert result == "yfinance"


def test_defaults_to_yfinance_when_data_providers_section_missing() -> None:
    config: dict = {}

    result = resolve_fundamentals_provider(config)

    assert result == "yfinance"


def test_strips_whitespace_around_configured_provider_name() -> None:
    config = {"data_providers": {"fundamentals": {"provider": "  finnhub  "}}}

    result = resolve_fundamentals_provider(config)

    assert result == "finnhub"


def test_does_not_read_from_other_data_provider_sections() -> None:
    """No debe leer [data_providers.news]/[data_providers.comparables],
    solo [data_providers.fundamentals]."""
    config = {
        "data_providers": {
            "news": {"provider": "some_news_provider"},
            "fundamentals": {},
        }
    }

    result = resolve_fundamentals_provider(config)

    assert result == "yfinance"