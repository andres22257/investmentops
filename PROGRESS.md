# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 7, "CLI" → "Definir la sintaxis del nuevo comando para listar
investigaciones anteriores." (TASKS.md).

### Qué se implementó

`investmentops/cli/HISTORY_CLI.md` (nuevo). Tarea de diseño/documentación,
siguiendo el mismo patrón ya usado en `investmentops/cli/CLI.md` (Fase 1)
y `investmentops/cli/COMPARE_CLI.md` (Fase 5). Decisión: nuevo subcomando
`history`, agregado como tercer subparser junto a los ya existentes
`investigate`/`compare`, sin argumentos posicionales ni flags (no se
necesita identificar una empresa concreta para listar todo el histórico;
eso lo cubre el comando de detalle, tarea separada y siguiente de esta
misma sección). Sintaxis: `python -m investmentops history`.

Se apoya en `investmentops.data_layer.history.list_research_history`
(ya implementada en la sección "Capa de datos" de esta misma fase), sin
modificarla. Documenta la expectativa mínima de salida (ticker + fecha
por entrada, mensaje explícito si no hay histórico) para la tarea de
implementación siguiente, sin fijar su formato exacto ni tocar
`investmentops/cli/__init__.py`/`investmentops/__main__.py` todavía.

No se implementó ningún parseo real ni conexión con el orquestador: eso
es la tarea siguiente ("Implementar el comando de listado...").

## Archivos creados o modificados

Creados:
- `investmentops/cli/HISTORY_CLI.md`

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 7, "CLI" → "Implementar el comando de listado (empresa, fecha de
la última investigación)."