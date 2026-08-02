"""Pruebas para la resolución de proveedor/modelo de IA por agente
(investmentops.ai_providers.selection.resolve_agent_provider).

Cubre la tarea "Definir el mecanismo de selección de proveedor/modelo por
agente vía configuración local" (TASKS.md, Fase 1, "Interfaz de
proveedores de IA"). Hasta ahora esta pieza solo se ejercía de forma
indirecta a través de `test_analysis_engines_financial_health_invoke.py`;
este archivo la prueba de forma directa y aislada. No prueba la
construcción de la instancia concreta de `AIProvider` (ver
`investmentops.ai_providers.factory`, `test_ai_providers_factory.py`):
solo la resolución de qué proveedor y modelo le corresponden a un agente.
"""

import pytest

from investmentops.ai_providers.selection import (
    AgentProviderSelection,
    AgentProviderSelectionError,
    resolve_agent_provider,
)


def test_resolves_explicit_provider_from_agents_section() -> None:
    config = {
        "agents": {"financial_health": "anthropic"},
        "ai_providers": {"default": {"provider": "gemini", "model": "gemini-pro"}},
    }

    result = resolve_agent_provider("financial_health", config)

    assert isinstance(result, AgentProviderSelection)
    assert result.agent_id == "financial_health"
    assert result.provider == "anthropic"


def test_falls_back_to_default_provider_when_agent_not_mapped() -> None:
    config = {
        "agents": {},
        "ai_providers": {"default": {"provider": "anthropic", "model": "claude-sonnet-5"}},
    }

    result = resolve_agent_provider("valuation", config)

    assert result.provider == "anthropic"
    assert result.model == "claude-sonnet-5"


def test_falls_back_to_default_provider_when_agent_value_is_literally_default() -> None:
    config = {
        "agents": {"financial_health": "default"},
        "ai_providers": {"default": {"provider": "anthropic", "model": "claude-sonnet-5"}},
    }

    result = resolve_agent_provider("financial_health", config)

    assert result.provider == "anthropic"


def test_default_model_does_not_leak_to_another_provider() -> None:
    """Un modelo pertenece a su proveedor: no debe imponerse a otro.

    Antes, `[ai_providers.default].model` se devolvía siempre, así que un
    agente enrutado a Anthropic recibía el modelo de Gemini y fallaba con
    "modelo no encontrado". Es el escenario normal al mezclar proveedores
    vía `[agents]` (ej. unos agentes en Ollama local y otros en Gemini).
    """
    config = {
        "agents": {"valuation": "anthropic"},
        "ai_providers": {"default": {"provider": "gemini", "model": "gemini-pro"}},
    }

    result = resolve_agent_provider("valuation", config)

    assert result.provider == "anthropic"
    # `None` deja que `AnthropicAIProvider` aplique su propio DEFAULT_MODEL.
    assert result.model is None


def test_model_comes_from_provider_section_when_present() -> None:
    config = {
        "agents": {"valuation": "ollama"},
        "ai_providers": {
            "ollama": {"model": "llama3.2"},
            "default": {"provider": "gemini", "model": "gemini-flash-latest"},
        },
    }

    result = resolve_agent_provider("valuation", config)

    assert result.provider == "ollama"
    assert result.model == "llama3.2"


def test_provider_section_model_wins_over_default_section() -> None:
    config = {
        "agents": {"valuation": "gemini"},
        "ai_providers": {
            "gemini": {"model": "gemini-pro-latest"},
            "default": {"provider": "gemini", "model": "gemini-flash-latest"},
        },
    }

    result = resolve_agent_provider("valuation", config)

    assert result.model == "gemini-pro-latest"


def test_default_model_applies_to_the_default_provider() -> None:
    """Retrocompatibilidad: configuración de un solo proveedor."""
    config = {
        "agents": {"valuation": "gemini"},
        "ai_providers": {"default": {"provider": "gemini", "model": "gemini-pro"}},
    }

    result = resolve_agent_provider("valuation", config)

    assert result.model == "gemini-pro"


def test_default_model_applies_when_default_provider_is_absent() -> None:
    """Retrocompatibilidad: `[ai_providers.default]` sin `provider`."""
    config = {
        "agents": {"valuation": "anthropic"},
        "ai_providers": {"default": {"model": "claude-sonnet-5"}},
    }

    result = resolve_agent_provider("valuation", config)

    assert result.model == "claude-sonnet-5"


def test_model_is_none_when_default_section_has_no_model() -> None:
    config = {
        "agents": {"valuation": "anthropic"},
        "ai_providers": {"default": {"provider": "anthropic"}},
    }

    result = resolve_agent_provider("valuation", config)

    assert result.model is None


def test_raises_when_no_provider_can_be_resolved() -> None:
    config: dict = {"agents": {}, "ai_providers": {}}

    with pytest.raises(AgentProviderSelectionError, match="No se pudo resolver"):
        resolve_agent_provider("financial_health", config)


def test_raises_when_agents_section_missing_entirely() -> None:
    config: dict = {"ai_providers": {"default": {}}}

    with pytest.raises(AgentProviderSelectionError):
        resolve_agent_provider("valuation", config)


def test_agent_provider_selection_error_is_a_runtime_error() -> None:
    assert issubclass(AgentProviderSelectionError, RuntimeError)