# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 8, "Capa de datos" → "Implementar la función para agregar un ticker
a la watchlist local." (TASKS.md).

### Qué se implementó

`add_to_watchlist`/`WatchlistError`/`_resolve_watchlist_path` en
`investmentops/data_layer/watchlist.py` (nuevo), sobre la estructura ya
decidida en `investmentops/data_layer/WATCHLIST_MODEL.md`:

- **Resolución de ruta:** mismo orden de prioridad ya usado por
  `_resolve_cache_dir` (`investmentops.data_layer.cache`) y
  `_resolve_output_dir` (`investmentops.reports.markdown`): ruta
  explícita → `[watchlist].path` en `config.local.toml` →
  `DEFAULT_WATCHLIST_PATH` (`"watchlist.json"`).
- **`add_to_watchlist(ticker, ...)`:** lee la lista ya existente (vacía
  si el archivo no existe todavía), normaliza el ticker a mayúsculas,
  y lo agrega solo si no está presente (idempotente), preservando el
  orden de inserción. Devuelve la lista completa de tickers tras la
  operación. Señala `WatchlistError` ante ticker vacío, archivo
  corrupto (JSON inválido o sin la clave `"tickers"`), o fallos de E/S.
- Se agregó `[watchlist]` a `config.example.toml` y a la sección
  "Estructura del archivo" de `CONFIGURATION.md`, y el patrón
  `watchlist.json` a `.gitignore` — tal como ya anticipaba
  `WATCHLIST_MODEL.md` que correspondía hacer en esta tarea.

No se implementó todavía "quitar" ni "listar" tickers: son las tareas
siguientes y separadas de esta misma sección.

## Archivos creados o modificados

Creados:
- `investmentops/data_layer/watchlist.py`
- `investmentops/tests/test_data_layer_watchlist.py`

Modificados:
- `config.example.toml` (nueva sección `[watchlist]`)
- `CONFIGURATION.md` (nueva entrada `[watchlist]` en "Estructura del archivo")
- `.gitignore` (nuevo patrón `watchlist.json`)
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 8, "Capa de datos" → "Implementar la función para quitar un ticker
de la watchlist local." (reutilizando `_resolve_watchlist_path`/
`_read_watchlist`/`_write_watchlist`, ya implementadas en
`investmentops/data_layer/watchlist.py`).