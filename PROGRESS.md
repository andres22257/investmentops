# PROGRESS.md

**Última actualización:** 2026-07-26

## Última tarea completada

Fase 10, "Proveedores de IA adicionales": "Escribir pruebas para
`OpenAIAIProvider` mockeando su llamada HTTP, siguiendo el mismo patrón
de `investmentops/tests/test_ai_providers_anthropic.py`."

Se creó `investmentops/tests/test_ai_providers_openai.py`, siguiendo
exactamente el mismo patrón ya usado por
`test_ai_providers_anthropic.py` (mockeando `requests.post`, sin
llamadas de red reales), adaptado al formato de respuesta de OpenAI
(`choices[0].message.content`). Cubre: cumplimiento del protocolo
`AIProvider`, envío correcto de API key/prompt/datos, manejo de prompt
vacío, fallos de red, 401/403, 429, errores de servidor (≥400), JSON
inválido, respuesta sin `choices`, contenido vacío o solo espacios, y
resolución de credenciales/modelo/base_url desde `config.local.toml`
(explícitas y por defecto). No se modificó `OpenAIAIProvider` ni ningún
otro archivo de producción: tarea puramente de pruebas.

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_ai_providers_openai.py`

Modificados:
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Proveedores de IA adicionales": "Implementar la integración
concreta con Gemini (`GeminiAIProvider`) en
`investmentops/ai_providers/gemini_provider.py`, mismo criterio que
OpenAI."