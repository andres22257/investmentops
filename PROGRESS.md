# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 7, "CLI" → "Implementar el comando de listado (empresa, fecha de
la última investigación)." (TASKS.md).

### Qué se implementó

En `investmentops/cli/__init__.py`:
- `build_parser` agrega el tercer subparser, `history` (sin argumentos
  posicionales ni flags, sobre la sintaxis ya fijada en `HISTORY_CLI.md`).
- `dispatch` reconoce `args.command == "history"`, invocando
  `investmentops.data_layer.history.list_research_history(config=config)`
  (ya implementada en Fase 7, "Capa de datos") y devolviendo la lista de
  `ResearchHistoryEntry` obtenida tal cual. No usa `provider`: listar el
  histórico no consulta ningún proveedor externo. El tipo de retorno de
  `dispatch` se amplió a
  `ResearchResult | tuple[ResearchResult, list[Path]] | ComparisonResult
  | list[ResearchHistoryEntry]`.
- Se agregó `format_research_history(entries)`, que traduce la lista a
  texto simple para consola (ticker, fecha de la última investigación en
  ISO 8601, y tipos de datos disponibles), indicando explícitamente
  "No hay investigaciones previas guardadas." cuando la lista está
  vacía, mismo criterio ya usado por `format_research_result` para
  "No se completó ningún análisis.".

En `investmentops/__main__.py`:
- `main()` ahora distingue el caso en que `dispatch(args)` devuelve una
  `list` (subcomando `history`), imprimiendo
  `format_research_history(dispatch_result)` en vez de
  `format_research_result(...)`, sin la sección "Reportes generados:"
  (que solo aplica a `investigate --format`).

Se agregó `investmentops/tests/test_cli_history.py` (parseo del
subcomando, `dispatch` con caché vacía/con datos, `format_research_history`
con una y varias entradas, y el caso sin histórico) y dos pruebas nuevas
en `investmentops/tests/test_main.py` (`main()` con `history`, con y sin
entradas).

No se implementó el comando de **detalle** de una investigación
específica (`get_research_detail`): sigue siendo la tarea separada y
siguiente de esta misma sección.

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_cli_history.py`

Modificados:
- `investmentops/cli/__init__.py`
- `investmentops/__main__.py`
- `investmentops/tests/test_main.py` (dos pruebas nuevas agregadas al final)
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 7, "CLI" → "Definir la sintaxis del nuevo comando para ver el
detalle de una investigación anterior específica."