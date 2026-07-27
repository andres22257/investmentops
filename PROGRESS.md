# PROGRESS.md

**Última actualización:** 2026-07-26

## Última tarea completada

Fase 10, "Proveedores de IA adicionales": "Registrar Gemini en
`investmentops/ai_providers/factory.py`."

`_PROVIDER_FACTORIES` en `investmentops/ai_providers/factory.py` ahora
incluye `"gemini": GeminiAIProvider`, junto a las entradas ya existentes
`"anthropic"` y `"openai"`. Cambio puramente aditivo: no se modificó
`contracts.py`, `selection.py`, `AnthropicAIProvider`, `OpenAIAIProvider`
ni `GeminiAIProvider`, siguiendo el procedimiento ya documentado en
`investmentops/ai_providers/EXTENDING.md`. `build_ai_provider("gemini",
config=...)` ya resuelve correctamente a una instancia de
`GeminiAIProvider`.

## Archivos creados o modificados

Modificados:
- `investmentops/ai_providers/factory.py`
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Proveedores de IA adicionales": "Escribir pruebas para
`GeminiAIProvider` mockeando su llamada HTTP."