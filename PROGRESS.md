# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 8, "CLI" → "Definir la sintaxis del comando para re-investigar
todas las empresas de la watchlist de una sola vez." (TASKS.md).

### Qué se implementó

Tarea de diseño/documentación, análoga a `COMPARE_CLI.md`/
`HISTORY_CLI.md`/`DETAIL_CLI.md`/`WATCHLIST_CLI.md`: se creó
`investmentops/cli/WATCHLIST_RUN_CLI.md`, que decide la sintaxis del
nuevo comando antes de implementarlo.

Decisión: se agrega una cuarta acción, `run`, al mismo
`watchlist_subparsers` ya usado por `add`/`remove`/`list`
(`investmentops/cli/__init__.py`), sin modificar ninguna de las tres ya
existentes — tal como ya anticipaba `WATCHLIST_CLI.md` al justificar la
estructura anidada de dos niveles. Sintaxis:

```bash
python -m investmentops watchlist run
```

Sin argumentos ni flags en esta tarea (en particular, sin `--format`
todavía): se deja explícitamente para la tarea de implementación
siguiente decidir si el comando genera reportes por defecto, siempre, o
solo con un flag explícito, así como el formato exacto de impresión en
consola y el manejo de una watchlist vacía/fallos parciales (con
expectativas mínimas ya anotadas en el documento, mismo criterio ya
usado en las decisiones de sintaxis anteriores de esta fase).

No se modificó ningún archivo de código
(`investmentops/cli/__init__.py`, `investmentops/__main__.py`): esta
tarea es puramente de diseño.

## Archivos creados o modificados

Creados:
- `investmentops/cli/WATCHLIST_RUN_CLI.md`

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 8, "CLI" → "Implementar ese comando, reutilizando el orquestador
existente para cada ticker de la lista." Implementará la acción
`watchlist run` en `build_parser`/`dispatch`
(`investmentops/cli/__init__.py`), conectándola con
`list_watchlist(...)` e `investigate`/`investigate_and_generate_reports`
(reutilizados sin modificarlos), sobre la sintaxis ya fijada en
`investmentops/cli/WATCHLIST_RUN_CLI.md`.