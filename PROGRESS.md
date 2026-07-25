# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 8, "Capa de datos" → "Implementar la función para listar los
tickers actuales en la watchlist." (TASKS.md).

### Qué se implementó

`list_watchlist` en `investmentops/data_layer/watchlist.py`
(modificado), reutilizando sin duplicarlas `_resolve_watchlist_path`/
`_read_watchlist` (ya implementadas para `add_to_watchlist`/
`remove_from_watchlist`):

- **`list_watchlist(...)`:** función de solo lectura que resuelve la
  ruta del archivo de watchlist y devuelve la lista de tickers ya
  persistida, en el mismo orden de inserción, sin modificar el archivo
  en ningún caso. Devuelve una lista vacía si el archivo todavía no
  existe (mismo criterio ya usado por `add_to_watchlist`/
  `remove_from_watchlist`). Señala `WatchlistError` si el archivo existe
  pero está corrupto (JSON inválido o sin la clave `"tickers"`).

Con esta función, las tres piezas de la capa de datos de la Fase 8
("Capa de datos") quedan completas. Los comandos de CLI para exponer
agregar/quitar/listar quedan como la sección siguiente y separada de
esta misma fase.

## Archivos creados o modificados

Modificados:
- `investmentops/data_layer/watchlist.py` (se agregó `list_watchlist`)
- `investmentops/tests/test_data_layer_watchlist.py` (se agregaron pruebas de `list_watchlist`)
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 8, "CLI" → "Definir la sintaxis de los comandos de watchlist
(agregar, quitar, listar)." (tarea de diseño, sobre las tres funciones
de capa de datos ya completadas en `investmentops/data_layer/watchlist.py`).