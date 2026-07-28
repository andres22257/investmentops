# investmentops/tests/test_data_providers_factory.py
"""Pruebas para la fábrica de instancias concretas de `DataProvider`
(investmentops.data_providers.factory).

Cubre la tarea "Implementar `investmentops/data_providers/factory.py`
con `build_fundamentals_provider(provider_name, *, config=None) ->
DataProvider`..." (TASKS.md, Fase 10, "Diseño del mecanismo de
selección/factory para proveedores de datos"), sobre la decisión ya
documentada en `investmentops/data_providers/PROVIDER_SELECTION.md`.
Mismo patrón de pruebas ya usado en `test_ai_providers_factory.py`. No
prueba ninguna llamada de red real: usa `FMPFundamentalsProvider` solo
para confirmar el tipo de instancia devuelta, sin invocar `.fetch(...)`.
"""

import pytest

from investmentops.data_providers.contracts import DataProvider, DataProviderError
from investmentops.data_providers.factory import build_fundamentals_provider
from investmentops.data_providers.fundamentals import FMPFundamentalsProvider


def test_build_fundamentals_provider_returns_fmp_instance_for_fmp() -> None:
    provider = build_fundamentals_provider(
        "fmp",
        config={"data_providers": {"fundamentals": {"api_key": "fake-key"}}},
    )

    assert isinstance(provider, FMPFundamentalsProvider)
    assert isinstance(provider, DataProvider)


def test_build_fundamentals_provider_raises_for_unsupported_provider() -> None:
    with pytest.raises(DataProviderError, match="No hay una integración concreta"):
        build_fundamentals_provider("finnhub", config={})


def test_build_fundamentals_provider_error_message_lists_supported_providers() -> None:
    with pytest.raises(DataProviderError, match="fmp"):
        build_fundamentals_provider("finnhub", config={})


def test_build_fundamentals_provider_propagates_construction_errors() -> None:
    """Si falta la API key, el error debe venir de la propia clase concreta."""
    with pytest.raises(DataProviderError, match="Falta la API key"):
        build_fundamentals_provider(
            "fmp", config={"data_providers": {"fundamentals": {}}}
        )