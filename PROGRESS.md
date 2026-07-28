# PROGRESS.md

**Última actualización:** 2026-07-27

## Última tarea completada

Fase 10, "Proveedores de IA adicionales": "Registrar Ollama en
`investmentops/ai_providers/factory.py`."

`_PROVIDER_FACTORIES` en `investmentops/ai_providers/factory.py` ahora
incluye `"ollama": OllamaAIProvider` (ya implementada en la tarea
anterior, `investmentops/ai_providers/ollama_provider.py`), junto a
`"anthropic"`, `"openai"` y `"gemini"` ya existentes. Cambio puramente
aditivo: no se modificó `contracts.py`, `selection.py`,
`OllamaAIProvider` ni ninguna entrada ya existente del mapeo, mismo
patrón ya usado al registrar OpenAI/Gemini en tareas anteriores de esta
misma fase.

## Archivos creados o modificados

Modificados:
- `investmentops/ai_providers/factory.py`
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Proveedores de IA adicionales": "Escribir pruebas para
`OllamaAIProvider` mockeando su llamada HTTP."