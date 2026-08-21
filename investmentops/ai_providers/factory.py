# investmentops/ai_providers/factory.py
"""Fábrica de instancias concretas de `AIProvider` a partir de su nombre.

`investmentops.ai_providers.selection.resolve_agent_provider` resuelve
*qué nombre* de proveedor (ej. ``"anthropic"``) le corresponde a un
agente según `config.local.toml`, pero -tal como deja documentado
`investmentops/ai_providers/EXTENDING.md`, sección "Quién decide qué
clase concreta instanciar"- no existía todavía un mecanismo genérico
que tradujera ese nombre a la clase `AIProvider` concreta a instanciar
(`AnthropicAIProvider`, y las que se sumen a futuro). Este módulo cubre
esa pieza, necesaria para poder invocar realmente al proveedor de IA
configurado (ver TASKS.md, "Agente de análisis: salud financiera" >
"Implementar la invocación al proveedor de IA configurado con esas
métricas + el prompt").

Se implementa como un mapeo explícito `{nombre: fábrica}` en vez de un
registro dinámico o un mecanismo de plugins, mismo criterio ya aplicado
en otros módulos del proyecto.

## Registro de OpenAI (Fase 10)

Cubre la tarea "Registrar OpenAI en
`investmentops/ai_providers/factory.py`
(`_PROVIDER_FACTORIES["openai"] = OpenAIAIProvider`), sin modificar
`contracts.py` ni `selection.py`" (TASKS.md, Fase 10, "Proveedores de IA
adicionales"). `OpenAIAIProvider`
(`investmentops/ai_providers/openai_provider.py`, ya implementada) se
agrega como una entrada más de `_PROVIDER_FACTORIES`, sin modificar
`AnthropicAIProvider` ni ninguna entrada ya existente: cambio puramente
aditivo, siguiendo el procedimiento ya documentado en
`investmentops/ai_providers/EXTENDING.md`.

## Registro de Gemini (Fase 10)

Cubre la tarea "Registrar Gemini en
`investmentops/ai_providers/factory.py`" (TASKS.md, Fase 10,
"Proveedores de IA adicionales"). `GeminiAIProvider`
(`investmentops/ai_providers/gemini_provider.py`, ya implementada) se
agrega como una entrada más de `_PROVIDER_FACTORIES`
(`"gemini": GeminiAIProvider`), sin modificar `AnthropicAIProvider`,
`OpenAIAIProvider` ni ninguna entrada ya existente: mismo cambio
puramente aditivo ya aplicado para OpenAI, sin tocar `contracts.py` ni
`selection.py`.

## Registro de Ollama (Fase 10, esta tarea)

Cubre la tarea "Registrar Ollama en
`investmentops/ai_providers/factory.py`" (TASKS.md, Fase 10,
"Proveedores de IA adicionales"). `OllamaAIProvider`
(`investmentops/ai_providers/ollama_provider.py`, ya implementada) se
agrega como una entrada más de `_PROVIDER_FACTORIES`
(`"ollama": OllamaAIProvider`), sin modificar `AnthropicAIProvider`,
`OpenAIAIProvider`, `GeminiAIProvider` ni ninguna entrada ya existente:
mismo cambio puramente aditivo ya aplicado para OpenAI/Gemini, sin tocar
`contracts.py` ni `selection.py`. A diferencia de los otros tres
proveedores, `OllamaAIProvider` no exige `api_key` en su constructor
(ver su propio docstring), pero eso no afecta a esta fábrica: simplemente
instancia la clase pasándole `config`, igual que las demás entradas.

Fuera de alcance de este módulo:
- Resolver *qué* proveedor le corresponde a un agente: eso ya lo hace
  `investmentops.ai_providers.selection.resolve_agent_provider`; este
  módulo solo instancia la clase concreta a partir de ese resultado.
"""

from __future__ import annotations

from typing import Any, Callable, Mapping

from investmentops.ai_providers.anthropic_provider import AnthropicAIProvider
from investmentops.ai_providers.contracts import AIProvider, AIProviderError
from investmentops.ai_providers.deepseek_provider import DeepSeekAIProvider
from investmentops.ai_providers.gemini_provider import GeminiAIProvider
from investmentops.ai_providers.ollama_provider import OllamaAIProvider
from investmentops.ai_providers.openai_provider import OpenAIAIProvider
from investmentops.ai_providers.openrouter_provider import OpenRouterAIProvider

#: Mapeo de nombre de proveedor (tal como lo devuelve
#: `resolve_agent_provider`, y tal como se configura en
#: `config.local.toml` bajo `[ai_providers.<nombre>]`) a la clase
#: concreta que implementa `AIProvider` para ese proveedor. Sumar un
#: proveedor nuevo (ver `investmentops/ai_providers/EXTENDING.md`) es
#: añadir una entrada aquí, un cambio puramente aditivo.
_PROVIDER_FACTORIES: Mapping[str, Callable[..., AIProvider]] = {
    "anthropic": AnthropicAIProvider,
    "openai": OpenAIAIProvider,
    "gemini": GeminiAIProvider,
    "ollama": OllamaAIProvider,
    "deepseek": DeepSeekAIProvider,
    "openrouter": OpenRouterAIProvider,
}


def build_ai_provider(
    provider_name: str,
    *,
    config: dict[str, Any] | None = None,
    timeout: float | None = None,
) -> AIProvider:
    """Construye la instancia concreta de `AIProvider` para `provider_name`.

    Parameters
    ----------
    provider_name:
        Nombre del proveedor de IA a instanciar (ej. ``"anthropic"``,
        ``"openai"``, ``"gemini"``, ``"ollama"``), típicamente el
        `provider` devuelto por
        `investmentops.ai_providers.selection.resolve_agent_provider`.
    config:
        Configuración ya cargada (como la que devuelve
        `investmentops.config.load_config`), que la implementación
        concreta usará para resolver sus propias credenciales (ej.
        `[ai_providers.anthropic].api_key`,
        `[ai_providers.openai].api_key`,
        `[ai_providers.gemini].api_key`,
        `[ai_providers.ollama].base_url`). Si no se indica, cada
        implementación concreta decide cómo resolverlo (típicamente
        llamando a `load_config()` internamente).

    Returns
    -------
    AIProvider
        Una instancia lista para invocar mediante `.complete(...)`.

    Raises
    ------
    AIProviderError
        Si `provider_name` no tiene una integración concreta
        implementada todavía (ver `_PROVIDER_FACTORIES` y
        `investmentops/ai_providers/EXTENDING.md`), o si la propia
        construcción de la instancia falla (ej. falta una credencial
        imprescindible; cada implementación concreta señala esto
        levantando `AIProviderError` en su propio constructor).
    """
    factory = _PROVIDER_FACTORIES.get(provider_name)
    if factory is None:
        supported = ", ".join(sorted(_PROVIDER_FACTORIES)) or "ninguno todavía"
        raise AIProviderError(
            "No hay una integración concreta implementada para el "
            f"proveedor de IA '{provider_name}'. Proveedores soportados "
            f"actualmente: {supported}. Ver "
            "investmentops/ai_providers/EXTENDING.md para el "
            "procedimiento para sumar uno nuevo."
        )

    if timeout is not None:
        return factory(config=config, timeout=timeout)

    return factory(config=config)
