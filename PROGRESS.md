# PROGRESS.md

**Última actualización:** 2026-07-28

## Última tarea completada

Actualización de documentación (no listada como tarea de `TASKS.md`):
alinear `README.md` con el soporte multiproveedor introducido en la Fase
10 (`investmentops.data_providers.factory`/`selection`,
`investmentops.ai_providers.factory` ya extendidos con Finnhub/OpenAI/
Gemini/Ollama). Se actualizaron únicamente las secciones "Requisitos",
"Arquitectura resumida", "Cómo obtener las API Keys" y "Cómo configurar
las API Keys": ya no asumen FMP/Anthropic como únicos proveedores,
explican el mecanismo de selección por configuración
(`[data_providers.fundamentals].provider`,
`[ai_providers.default].provider`), y los ejemplos de
`config.local.toml` muestran tanto el par por defecto (FMP + Anthropic)
como las alternativas (Finnhub para fundamentales; OpenAI, Gemini u
Ollama para IA). El resto del README (comandos, formatos de reporte,
flujo de reportes) no se modificó, ya que no hacía ningún supuesto de
proveedor único.

## Archivos creados o modificados

Modificados:
- `README.md`
- `PROGRESS.md`

## Próxima tarea recomendada

No quedan tareas pendientes (`- [ ]`) en `TASKS.md`. Cualquier trabajo
siguiente requeriría primero definir una nueva fase o extender
`ROADMAP.md`/`TASKS.md` con alcance nuevo.