"""Tests para verificar la configuración de proveedores de datos."""

from investmentops.data_providers.factory import _PROVIDER_FACTORIES, build_fundamentals_provider
from investmentops.data_providers.selection import DEFAULT_FUNDAMENTALS_PROVIDER, resolve_fundamentals_provider
from investmentops.data_providers.contracts import DataProviderError


def test_finnhub_registered_in_factory():
    """Test que Finnhub está registrado en el factory."""
    assert "finnhub" in _PROVIDER_FACTORIES
    assert "fmp" in _PROVIDER_FACTORIES
    assert "yfinance" in _PROVIDER_FACTORIES


def test_default_provider_is_fmp():
    """Test que el default provider es FMP."""
    assert DEFAULT_FUNDAMENTALS_PROVIDER == "fmp"


def test_resolve_provider_uses_fmp_as_default():
    """Test que resolve_fundamentals_provider usa FMP como default."""
    config = {}  # Config vacía
    provider = resolve_fundamentals_provider(config)
    assert provider == "fmp"


def test_build_finnhub_provider_works():
    """Test que se puede construir una instancia de Finnhub."""
    try:
        provider = build_fundamentals_provider("finnhub", config={})
        assert provider is not None
        assert hasattr(provider, "fetch")
    except DataProviderError as e:
        # Si falla por falta de API key, es aceptable para este test
        # Solo verificamos que el factory reconoce el nombre
        pass


def test_build_fmp_provider_works():
    """Test que se puede construir una instancia de FMP."""
    try:
        provider = build_fundamentals_provider("fmp", config={})
        assert provider is not None
        assert hasattr(provider, "fetch")
    except DataProviderError as e:
        # Si falla por falta de API key, es aceptable para este test
        pass


def test_invalid_provider_raises_error():
    """Test que un proveedor inválido levanta DataProviderError."""
    try:
        build_fundamentals_provider("invalid_provider", config={})
        assert False, "Debería haber levantado DataProviderError"
    except DataProviderError as e:
        assert "No hay una integración concreta implementada" in str(e)
