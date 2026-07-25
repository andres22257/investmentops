# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 8, "CLI" → "Implementar el comando para agregar una empresa a la
watchlist." (TASKS.md).

### Qué se implementó

Sobre la sintaxis ya fijada en `investmentops/cli/WATCHLIST_CLI.md`:

- `build_parser` (`investmentops/cli/__init__.py`) agrega un quinto
  subcomando de nivel superior, `watchlist`, con su propio
  `add_subparsers(dest="watchlist_action", required=True)`. Esta tarea
  registra únicamente la acción `add TICKER` (reutilizando
  `_validate_ticker` sin cambios); las acciones `remove`/`list` quedan
  como tareas separadas y siguientes de la misma sección, que agregarán
  sus propios sub-subparsers al mismo `watchlist_subparsers` sin tocar
  `add`.
- `dispatch` reconoce `args.command == "watchlist"` y, para
  `args.watchlist_action == "add"`, invoca
  `investmentops.data_layer.watchlist.add_to_watchlist(args.ticker,
  config=config)` (ya implementada), devolviendo la lista completa de
  tickers resultante tal cual. No usa `provider`.
- `format_watchlist` (nueva función pura) traduce esa lista a texto
  simple para consola, indicando explícitamente si la watchlist quedó
  vacía, mismo criterio ya usado por `format_research_history`.
- `investmentops/__main__.py` (`main()`) ahora distingue los resultados
  de `dispatch` **por `args.command`** en vez de solo por `isinstance`:
  tanto `"history"` como `"watchlist"` devuelven un `list` de Python
  (`list[ResearchHistoryEntry]` y `list[str]` respectivamente), por lo
  que un `isinstance(dispatch_result, list)` genérico ya no bastaba para
  diferenciarlos. Se reordenó la lógica para comprobar
  `args.command == "history"` / `"detail"` / `"watchlist"` de forma
  explícita antes de asumir el caso por defecto (`investigate`).

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_cli_watchlist_add.py`

Modificados:
- `investmentops/cli/__init__.py`
- `investmentops/__main__.py`
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 8, "CLI" → "Implementar el comando para quitar una empresa de la
watchlist." (agregar la acción `watchlist remove TICKER` al mismo
`watchlist_subparsers` ya creado, conectada a
`investmentops.data_layer.watchlist.remove_from_watchlist`, ya
implementada, reutilizando `format_watchlist` sin cambios).