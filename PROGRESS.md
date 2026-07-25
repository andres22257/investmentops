# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 8, "CLI" → "Definir la sintaxis de los comandos de watchlist
(agregar, quitar, listar)." (TASKS.md).

### Qué se implementó

`investmentops/cli/WATCHLIST_CLI.md` (nuevo), tarea de
diseño/documentación, sin cambios de código. Decisión: un subcomando
anidado `watchlist <acción>` sobre el mismo parser raíz ya fijado en
`CLI.md` (`add_subparsers` anidados), con tres acciones:

- `watchlist add TICKER` — agrega un ticker (idempotente, reutiliza
  `_validate_ticker` ya existente).
- `watchlist remove TICKER` — quita un ticker (idempotente, misma
  validación).
- `watchlist list` — lista los tickers actuales, sin argumentos (mismo
  criterio ya usado por `history`).

Se prefirió esta estructura anidada frente a tres verbos planos
(`watchlist-add`/`watchlist-remove`/`watchlist-list`) porque agrupa un
mismo recurso bajo un nombre común y deja espacio natural para el cuarto
comando ya anticipado en esta misma fase (re-investigar toda la
watchlist de una sola vez), que se documentará y conectará en tareas
separadas y posteriores.

No se implementó ningún parseo real con `argparse` ni ninguna conexión
con `investmentops.data_layer.watchlist` (`add_to_watchlist`/
`remove_from_watchlist`/`list_watchlist`, ya completadas): eso
corresponde a las tres tareas de implementación siguientes de esta misma
sección, una por acción.

## Archivos creados o modificados

Creados:
- `investmentops/cli/WATCHLIST_CLI.md`

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 8, "CLI" → "Implementar el comando para agregar una empresa a la
watchlist." (sobre la sintaxis ya fijada en
`investmentops/cli/WATCHLIST_CLI.md`: subcomando `watchlist add TICKER`,
conectado a `investmentops.data_layer.watchlist.add_to_watchlist`, ya
implementada).