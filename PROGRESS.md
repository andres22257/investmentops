# PROGRESS.md

**Última actualización:** 2026-07-26

## Última tarea completada

Fase 10, "Proveedores de IA adicionales": "Registrar OpenAI en
`investmentops/ai_providers/factory.py`
(`_PROVIDER_FACTORIES["openai"] = OpenAIAIProvider`), sin modificar
`contracts.py` ni `selection.py`."

`OpenAIAIProvider` (`investmentops/ai_providers/openai_provider.py`, ya
implementada en la tarea anterior de esta misma sección) se registró en
`_PROVIDER_FACTORIES` (`investmentops/ai_providers/factory.py`), junto a
`"anthropic"` ya existente. Cambio puramente aditivo: no se tocó
`AnthropicAIProvider`, `contracts.py` ni `selection.py`, conforme al
procedimiento ya documentado en `investmentops/ai_providers/EXTENDING.md`.

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_ai_providers_factory_openai.py`

Modificados:
- `investmentops/ai_providers/factory.py`
- `TASKS.md`

## Próxima tarea recomendada

Fase 10, "Proveedores de IA adicionales": "Escribir pruebas para
`OpenAIAIProvider` mockeando su llamada HTTP, siguiendo el mismo patrón
de `investmentops/tests/test_ai_providers_anthropic.py`."