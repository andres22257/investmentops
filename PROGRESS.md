# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 7, "Capa de datos" → "Implementar una función que recupere el
detalle de una investigación previa específica sin volver a
ejecutarlas." (TASKS.md).

### Qué se implementó

`get_research_detail`/`ResearchDetail` en
`investmentops/data_layer/history.py`, junto a `list_research_history`
(ya implementada en la tarea anterior de esta misma sección). Dado un
ticker, reconstruye los datos normalizados ya cacheados
(`FinancialStatement`, `MarketData`, `FinancialStatementSeries`, lista
de `News`, `Comparables`), reutilizando sin duplicarlas las funciones
`load_financial_statement`/`load_market_data`/
`load_financial_statement_series`/`load_news`/`load_comparables` ya
existentes en `investmentops.data_layer.cache`, sin disparar ninguna
consulta nueva a un proveedor externo.

Conforme a la limitación ya documentada en `HISTORY_MODEL.md`, este
"detalle" son los datos normalizados de entrada, no un
`ResearchResult`/`AnalysisResult` con hallazgos de IA (que nunca se
persisten en la caché). Las funciones `load_*` se invocan con un
`max_age` deliberadamente grande (~100 años) para que devuelvan la
sección cacheada sin importar su antigüedad: el propósito de esta
función es ver el detalle histórico tal como quedó guardado, no decidir
si hace falta refrescarlo (comportamiento distinto y documentado
respecto al uso normal de `load_*`).

Devuelve `None` si el ticker no tiene ningún archivo de caché, o si el
archivo no contiene ninguna sección reconocida (mismo criterio de
"entrada válida" ya usado por `list_research_history`). Cada sección
ausente se representa como `None` en el campo correspondiente,
distinguiendo explícitamente `None` (nunca cacheado) de `[]` para
`news` (se consultó y no había noticias).

Se re-exportaron `ResearchDetail`/`get_research_detail` desde
`investmentops/data_layer/__init__.py`.

No se modificó `investmentops/data_layer/cache.py` ni ningún modelo de
dominio existente: cambio puramente aditivo.

## Archivos creados o modificados

Modificados:
- `investmentops/data_layer/history.py`
- `investmentops/data_layer/__init__.py`
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

Creados:
- `investmentops/tests/test_data_layer_history_detail.py`

## Próxima tarea recomendada

Fase 7, "CLI" → "Definir la sintaxis del nuevo comando para listar
investigaciones anteriores."