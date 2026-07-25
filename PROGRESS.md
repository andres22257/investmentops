# PROGRESS.md

**Última actualización:** 2026-07-25

## Última tarea completada

Fase 9, "Orquestador y CLI" → "Definir la sintaxis del comando que
ejecuta la investigación completa de la watchlist en modo
'automatizado' (sin intervención manual)" (TASKS.md).

### Qué se implementó

`investmentops/cli/AUTOMATED_RUN_CLI.md` (nuevo). Tarea de
diseño/documentación, no de código: decide que **no se introduce ningún
comando ni flag nuevo** para el modo "automatizado". `watchlist run`
(Fase 8, ya implementado) ya cumple, por diseño, todo lo que un
scheduler del sistema operativo necesita invocar (`AUTOMATION.md`, Fase
9, ya decidido): se ejecuta sin intervención manual, hace su trabajo, y
termina. Esta tarea fija que ese mismo comando se **extenderá** (tarea
siguiente de esta misma sección, "Implementar ese comando reutilizando
el flujo de la Fase 8, incorporando la detección de cambios") para
invocar `detect_changes`/`mark_changes` (Fase 9, "Detección de cambios",
ya implementados en `investmentops/core/change_detection.py`) por cada
ticker de la watchlist, mostrando el resumen de cambios en la salida de
consola, en vez de duplicar el comportamiento de re-investigación en un
segundo comando ("modo manual" vs. "modo automatizado"). La sintaxis
(`python -m investmentops watchlist run`) no cambia.

No se modificó ningún código (`investmentops/cli/__init__.py`,
`investmentops/core/orchestrator.py`, `investmentops/__main__.py` siguen
intactos): esta es puramente una decisión de diseño documentada, sobre
la cual actuará la tarea de implementación siguiente.

## Archivos creados o modificados

Creados:
- `investmentops/cli/AUTOMATED_RUN_CLI.md` (nuevo)

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 9, "Orquestador y CLI" → "Implementar ese comando reutilizando el
flujo de la Fase 8, incorporando la detección de cambios" (TASKS.md),
sobre la decisión ya documentada en `investmentops/cli/AUTOMATED_RUN_CLI.md`:
extender `run_watchlist`/`format_watchlist_run_result` (o las piezas que
la tarea de implementación determine necesarias) para invocar
`detect_changes`/`mark_changes` por cada ticker, sin introducir ningún
comando ni flag de CLI nuevo.