# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 8, "CLI" → "Implementar el comando para quitar una empresa de la
watchlist." (TASKS.md).

### Qué se implementó

Sobre la sintaxis ya fijada en `investmentops/cli/WATCHLIST_CLI.md` y el
mismo patrón ya usado por la tarea anterior (`watchlist add`):

- `build_parser` (`investmentops/cli/__init__.py`) agrega la acción
  `remove TICKER` al mismo `watchlist_subparsers` ya creado por
  `watchlist add`, sin tocar esa acción. Reutiliza `_validate_ticker`
  sin cambios.
- `dispatch` reconoce `args.watchlist_action == "remove"` e invoca
  `investmentops.data_layer.watchlist.remove_from_watchlist(args.ticker,
  config=config)` (ya implementada), devolviendo la lista completa de
  tickers restantes tal cual. No usa `provider`.
- `format_watchlist` se reutiliza sin ningún cambio: `add`/`remove`
  devuelven la misma forma de dato (`list[str]`).
- `investmentops/__main__.py` no requirió cambios: ya distingue
  `args.command == "watchlist"` de forma explícita (independiente de la
  acción concreta) desde la tarea anterior.

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_cli_watchlist_remove.py`

Modificados:
- `investmentops/cli/__init__.py`
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 8, "CLI" → "Implementar el comando para listar la watchlist
actual." (agregar la acción `watchlist list` al mismo
`watchlist_subparsers` ya creado, sin argumentos, conectada a
`investmentops.data_layer.watchlist.list_watchlist`, ya implementada,
reutilizando `format_watchlist` sin cambios).