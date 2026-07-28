# PROGRESS.md

**Última actualización:** 2026-07-27

## Última tarea completada

Fase 10, "Proveedores de IA adicionales": "Implementar la integración
concreta con Ollama (`OllamaAIProvider`) en
`investmentops/ai_providers/ollama_provider.py`, considerando que corre
localmente y normalmente no requiere `api_key`."

`investmentops/ai_providers/ollama_provider.py` (nuevo). Mismo patrón ya
usado por `AnthropicAIProvider`/`OpenAIAIProvider`/`GeminiAIProvider`,
adaptado al formato de la API local de Ollama:

- Endpoint: `POST {base_url}/api/chat`, con `"stream": false` (sin
  streaming, para poder devolver una `AIProviderResponse` completa en
  una sola llamada, igual que los demás proveedores).
- Entrada: `messages: [{"role": "user", "content": <prompt + datos
  serializados si aplica>}]`, mismo criterio de serializar `data` a JSON
  y anexarlo al texto del prompt ya usado por los demás proveedores.
- Salida: el texto de respuesta se lee de `message.content`; el modelo
  efectivamente usado se lee de `model` en la respuesta (con el modelo
  configurado como respaldo).

Diferencia clave frente a Anthropic/OpenAI/Gemini: **`api_key` es
opcional**, no obligatoria. El constructor no levanta `AIProviderError`
si falta (Ollama corre localmente y normalmente no requiere
autenticación); si se indica (ej. para un despliegue detrás de un proxy
con autenticación), se envía como header `Authorization: Bearer
<api_key>`. `base_url` por defecto es `http://localhost:11464`... 

(nota: valor correcto `http://localhost:11434`, ya anticipado en
`config.example.toml`, sección `[ai_providers.ollama]`), y el `timeout`
por defecto es mayor (`60.0` vs. `30.0` en los demás proveedores), ya
que un modelo local puede tardar más en responder que un servicio en la
nube con hardware dedicado.

Cualquier fallo (de red -ej. el servicio local de Ollama no está
corriendo-, código HTTP ≥400 -ej. el modelo solicitado no está
descargado localmente-, JSON inválido, respuesta sin texto
interpretable) se traduce a `AIProviderError`, nunca se deja escapar una
excepción específica de `requests` sin traducir.

No se modificó `investmentops/ai_providers/contracts.py`,
`investmentops/ai_providers/selection.py`,
`investmentops/ai_providers/factory.py` ni ningún proveedor de IA ya
existente (`AnthropicAIProvider`, `OpenAIAIProvider`,
`GeminiAIProvider`): cambio puramente aditivo.

## Archivos creados o modificados

Creados:
- `investmentops/ai_providers/ollama_provider.py`

Modificados:
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Proveedores de IA adicionales": "Registrar Ollama en
`investmentops/ai_providers/factory.py`."