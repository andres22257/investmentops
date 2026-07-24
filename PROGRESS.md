# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 8, "Capa de datos" → "Implementar la función para quitar un ticker
de la watchlist local." (TASKS.md).

### Qué se implementó

`remove_from_watchlist` en `investmentops/data_layer/watchlist.py`
(modificado), reutilizando sin duplicarlas `_resolve_watchlist_path`/
`_read_watchlist`/`_write_watchlist` (ya implementadas para
`add_to_watchlist`):

- **`remove_from_watchlist(ticker, ...)`:** lee la lista ya existente
  (vacía si el archivo no existe todavía), normaliza el ticker a
  mayúsculas, y lo quita solo si está presente, preservando el orden
  relativo de los tickers restantes. Devuelve la lista completa de
  tickers tras la operación. Quitar un ticker ausente es una operación
  idempotente (no es un error, y no reescribe el archivo). Señala
  `WatchlistError` ante ticker vacío, archivo corrupto (JSON inválido o
  sin la clave `"tickers"`), o fallos de E/S — mismo criterio ya usado
  por `add_to_watchlist`.

No se implementó todavía "listar" tickers: es la tarea siguiente y
separada de esta misma sección.

## Archivos creados o modificados

Modificados:
- `investmentops/data_layer/watchlist.py` (se agregó `remove_from_watchlist`)
- `investmentops/tests/test_data_layer_watchlist.py` (se agregaron pruebas de `remove_from_watchlist`)
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 8, "Capa de datos" → "Implementar la función para listar los
tickers actuales en la watchlist." (reutilizando `_resolve_watchlist_path`/
`_read_watchlist`, ya implementadas en
`investmentops/data_layer/watchlist.py`).