# PROGRESS.md

**Última actualización:** 2026-07-27

## Última tarea completada

Fase 10, "Proveedores de IA adicionales": "Escribir pruebas para
`GeminiAIProvider` mockeando su llamada HTTP."

`investmentops/tests/test_ai_providers_gemini.py` (nuevo). Mismo patrón
de pruebas ya usado por `test_ai_providers_anthropic.py`/
`test_ai_providers_openai.py`, adaptado al formato de request/response
de Gemini (API key como parámetro de consulta `?key=...`, prompt como
`contents[].parts[].text`, respuesta en
`candidates[0].content.parts[].text`, modelo devuelto en
`modelVersion`). Cubre: cumplimiento del protocolo `AIProvider`, envío
correcto de la API key/URL con el modelo/prompt+datos serializados,
prompt vacío, fallos de red, 401/403, 429, errores de servidor (≥400),
JSON inválido, respuesta sin `candidates`, respuesta con `parts` vacío o
con solo espacios, y resolución de `api_key`/`base_url`/`model` desde
`config.local.toml` (sección `[ai_providers.gemini]` y
`[ai_providers.default]`) o sus valores por defecto (`DEFAULT_BASE_URL`,
`DEFAULT_MODEL`). No se modificó `GeminiAIProvider` ni `factory.py`.

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_ai_providers_gemini.py`

Modificados:
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Proveedores de IA adicionales": "Implementar la integración
concreta con Ollama (`OllamaAIProvider`) en
`investmentops/ai_providers/ollama_provider.py`, considerando que corre
localmente y normalmente no requiere `api_key`."