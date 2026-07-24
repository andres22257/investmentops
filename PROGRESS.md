# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 7, "Capa de datos" → "Implementar una función de consulta que liste
las investigaciones previas guardadas en caché/histórico." (TASKS.md).

### Qué se implementó

`investmentops/data_layer/history.py` (nuevo): `list_research_history`/
`ResearchHistoryEntry`, sobre los tres campos ya decididos en
`investmentops/data_layer/HISTORY_MODEL.md` (Fase 7, tarea anterior):
empresa (`ticker`, del nombre del archivo), fecha (`last_updated`, el
`cached_at` más reciente entre las secciones presentes en
`<TICKER>.json`) y "análisis ejecutados" (`available_data`, interpretado
como los tipos de datos disponibles: qué secciones —
`financial_statement`, `market_data`, `financial_statement_series`,
`news`, `comparables` — están presentes, traducidas a una etiqueta
legible en el orden fijo ya documentado).

`list_research_history` recorre el directorio de caché ya usado por
`investmentops.data_layer.cache`, reutilizando sin duplicarlas
`_resolve_cache_dir`/`_read_existing` (misma resolución de ruta y misma
lectura de archivo ya usadas por `save_*`/`load_*`). Un archivo sin
ninguna sección reconocida se omite del listado; una sección presente
sin `cached_at` interpretable levanta `CacheError`, mismo criterio ya
aplicado en el resto de `investmentops.data_layer` ("no inventar un
dato"). Devuelve las entradas ordenadas alfabéticamente por ticker.

Se re-exportó `ResearchHistoryEntry`/`list_research_history` desde
`investmentops/data_layer/__init__.py`.

No se modificó `investmentops/data_layer/cache.py` ni ningún modelo de
dominio existente: cambio puramente aditivo.

## Archivos creados o modificados

Modificados:
- `investmentops/data_layer/__init__.py`
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

Creados:
- `investmentops/data_layer/history.py`
- `investmentops/tests/test_data_layer_history.py`

## Próxima tarea recomendada

Fase 7, "Capa de datos" → "Implementar una función que recupere el
detalle de una investigación previa específica sin volver a
ejecutarlas."