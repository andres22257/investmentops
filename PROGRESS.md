# PROGRESS.md

**Última actualización:** 2026-07-25

## Última tarea completada

Fase 9, "Orquestador y CLI" → "Implementar ese comando reutilizando el
flujo de la Fase 8, incorporando la detección de cambios" (TASKS.md).

### Qué se implementó

`WatchlistRunResult`/`run_watchlist` en `investmentops/core/orchestrator.py`,
extendidos sobre la decisión ya fijada en
`investmentops/cli/AUTOMATED_RUN_CLI.md`: no se introduce ningún comando
ni flag nuevo — `watchlist run` (Fase 8) se extiende para incorporar,
por cada ticker, la detección de cambios (Fase 9, "Detección de
cambios", ya implementada en `investmentops/core/change_detection.py`).

Para cada ticker, `run_watchlist` ahora: (1) obtiene los datos
normalizados actuales (`FinancialStatement`/`MarketData` vía
`fetch_and_normalize`, `News` vía `fetch_and_normalize_news`), sin que un
fallo de esa consulta detenga el resto del flujo para ese ticker; (2)
compara esos datos contra el histórico cacheado (`detect_changes`) y
produce un resumen legible (`mark_changes`), **antes** de sobrescribir
ese histórico; (3) guarda en caché local los datos obtenidos con éxito
(`save_financial_statement`/`save_market_data`/`save_news`), para que la
siguiente ejecución tenga base de comparación; (4) ejecuta
`investigate_and_generate_reports` tal cual ya existía en la Fase 8, sin
modificarla. `WatchlistRunResult` ganó un nuevo campo,
`change_summaries: Sequence[ChangeSummary]`.

`format_watchlist_run_result` (`investmentops/cli/__init__.py`) ahora
muestra, para cada empresa, una sección "Cambios desde la última
ejecución:" con las descripciones ya generadas por `mark_changes`, o un
mensaje explícito si no hay cambios (o no hay histórico previo con el
que comparar).

Nota de implementación aceptada conscientemente: los datos normalizados
de cada ticker se consultan dos veces (una para la detección de
cambios, otra dentro de `investigate`), ya que `investigate(...)` no
expone los datos que consume internamente; se prefirió esta duplicación
antes que modificar el contrato de `investigate`, ya usado por múltiples
piezas del sistema.

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_core_orchestrator_watchlist_changes.py`
- `investmentops/tests/test_cli_watchlist_run_changes.py`

Modificados:
- `investmentops/core/orchestrator.py` (`WatchlistRunResult`, `run_watchlist`)
- `investmentops/cli/__init__.py` (`format_watchlist_run_result`)
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 9, "Reportes" → "Añadir a la plantilla de reporte (Markdown y
HTML) una sección opcional de 'cambios desde la última ejecución'"
(TASKS.md), sobre el `ChangeSummary` ya disponible desde
`run_watchlist`.