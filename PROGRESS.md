# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 8, "CLI" → "Implementar el comando para listar la watchlist
actual." (TASKS.md).

### Qué se implementó

Sobre la sintaxis ya fijada en `investmentops/cli/WATCHLIST_CLI.md` y el
mismo patrón ya usado por las tareas anteriores (`watchlist add`/
`watchlist remove`):

- `build_parser` (`investmentops/cli/__init__.py`) agrega la acción
  `list` (sin argumentos posicionales, mismo criterio ya usado por el
  subcomando `history`) al mismo `watchlist_subparsers` ya creado por
  `watchlist add`/`watchlist remove`, sin tocar ninguna de esas dos
  acciones.
- `dispatch` reconoce `args.watchlist_action == "list"` e invoca
  `investmentops.data_layer.watchlist.list_watchlist(config=config)`
  (ya implementada), devolviendo la lista actual de tickers tal cual,
  sin modificar el archivo de watchlist (función de solo lectura). No
  usa `provider`.
- `format_watchlist` se reutiliza sin ningún cambio: `add`/`remove`/
  `list` devuelven la misma forma de dato (`list[str]`).
- `investmentops/__main__.py` no requirió cambios: ya distingue
  `args.command == "watchlist"` de forma explícita (independiente de la
  acción concreta) desde la tarea de `watchlist add`.

Con esta tarea, las tres acciones de watchlist (`add`/`remove`/`list`)
quedan completas en la CLI.

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_cli_watchlist_list.py`

Modificados:
- `investmentops/cli/__init__.py`
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 8, "CLI" → "Definir la sintaxis del comando para re-investigar
todas las empresas de la watchlist de una sola vez." (tarea de
diseño/documentación, análoga a `COMPARE_CLI.md`/`HISTORY_CLI.md`/
`DETAIL_CLI.md`/`WATCHLIST_CLI.md`, antes de implementar su parseo y
conexión reales en la tarea siguiente).