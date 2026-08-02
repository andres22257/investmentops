# investmentops/tests/test_ai_providers_factory_openai.py
"""Pruebas para el registro de OpenAI en la fábrica de `AIProvider`
(investmentops.ai_providers.factory).

Cubre la tarea "Registrar OpenAI en
investmentops/ai_providers/factory.py
(_PROVIDER_FACTORIES['openai'] = OpenAIAIProvider), sin modificar
contracts.py ni selection.py" (TASKS.md, Fase 10, "Proveedores de IA
adicionales"). No prueba de nuevo el comportamiento ya cubierto en
`test_ai_providers_factory.py` para "anthropic" (sigue intacto); solo
confirma que "openai" ya resuelve a `OpenAIAIProvider`, sin ninguna
llamada de red real.
"""

import pytest

from investmentops.ai_providers.contracts import AIProvider, AIProviderError
from investmentops.ai_providers.factory import build_ai_provider
from investmentops.ai_providers.openai_provider import OpenAIAIProvider


def test_build_ai_provider_returns_openai_instance_for_openai() -> None:
    provider = build_ai_provider(
        "openai",
        config={"ai_providers": {"openai": {"api_key": "fake-key"}}},
    )

    assert isinstance(provider, OpenAIAIProvider)
    assert isinstance(provider, AIProvider)


def test_build_ai_provider_propagates_construction_errors_for_openai() -> None:
    """Si falta la API key, el error debe venir de la propia clase concreta."""
    with pytest.raises(AIProviderError, match="Falta la API key"):
        build_ai_provider("openai", config={"ai_providers": {"openai": {}}})


def test_build_ai_provider_error_message_lists_openai_as_supported() -> None:
    # "cohere" no está registrado en `_PROVIDER_FACTORIES`; el mensaje de
    # error debe enumerar los que sí lo están, incluido "openai". No se
    # usa aquí "gemini"/"ollama" como ejemplo de proveedor no soportado:
    # ambos ya tienen integración concreta.
    with pytest.raises(AIProviderError, match="openai"):
        build_ai_provider("cohere", config={})


def test_anthropic_registration_still_intact_alongside_openai() -> None:
    """Regresión: agregar 'openai' no debe afectar la entrada ya
    existente de 'anthropic'."""
    from investmentops.ai_providers.anthropic_provider import AnthropicAIProvider

    provider = build_ai_provider(
        "anthropic",
        config={"ai_providers": {"anthropic": {"api_key": "fake-key"}}},
    )

    assert isinstance(provider, AnthropicAIProvider)