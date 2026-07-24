# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 7, "Modelo de histórico" → "Definir qué campos del histórico ya
guardado (desde la capa de normalización/caché) se expondrán al usuario
(empresa, fecha, análisis ejecutados)." (TASKS.md).

### Qué se implementó

`investmentops/data_layer/HISTORY_MODEL.md` (nuevo): documento de
diseño, no código. Sobre la base ya existente de la caché de datos
normalizados (`investmentops.data_layer.cache`, ver `CACHE.md`), decide
qué tres campos se expondrán al usuario en el futuro listado de
investigaciones previas:

1. **Empresa (`ticker`)**: tomado del nombre del archivo
   `<TICKER>.json`.
2. **Fecha**: el `cached_at` más reciente entre todas las secciones
   presentes para ese ticker, como aproximación a la fecha de la última
   investigación (no idéntica a `ResearchResult.generated_at`, que no se
   persiste).
3. **Análisis ejecutados**: interpretado, dada una limitación
   documentada explícitamente, como los *tipos de datos disponibles*
   para esa empresa (qué secciones de caché están presentes), no como
   una garantía de qué agentes de IA completaron su interpretación — la
   caché nunca guardó `AnalysisResult`/hallazgos, solo los datos de
   entrada de los agentes.

También documenta explícitamente qué NO se expone (cifras crudas,
hallazgos de IA, fechas por sección, datos de portafolio), dejando la
confirmación formal de la ausencia de datos de portafolio como la tarea
separada y siguiente de la misma sección.

No se modificó ningún módulo de código (`investmentops/data_layer/cache.py`
u otro): tarea puramente de documentación/diseño, análoga a `CACHE.md`,
`REPORT_MODEL.md` y `TREND_INTEGRATION.md`.

## Archivos creados o modificados

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

Creados:
- `investmentops/data_layer/HISTORY_MODEL.md`

## Próxima tarea recomendada

Fase 7, "Modelo de histórico" → "Confirmar que el histórico no incluye
datos de portafolio (posiciones, montos, rendimientos), conforme a
`GOALS.md`."