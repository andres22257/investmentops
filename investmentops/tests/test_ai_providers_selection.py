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


def test_model_always_comes_from_default_section() -> None:
    config = {
        "agents": {"valuation": "anthropic"},
        "ai_providers": {"default": {"provider": "gemini", "model": "gemini-pro"}},
    }

    result = resolve_agent_provider("valuation", config)

    assert result.model == "gemini-pro"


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