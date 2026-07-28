# PROGRESS.md

**Última actualización:** 2026-07-27

## Última tarea completada

Fase 10, "Diseño del mecanismo de selección/factory para proveedores de
datos": "Documentar la decisión de mecanismo de selección de proveedor
de datos fundamentales vía configuración local..."

Se creó `investmentops/data_providers/PROVIDER_SELECTION.md`, decidiendo
el mecanismo antes de implementarlo: una única lectura de
`[data_providers.fundamentals].provider` (con `"fmp"` como valor por
defecto si está vacío o ausente, preservando el comportamiento actual
sin ningún cambio), sin mapeo por agente (a diferencia de `[agents]` en
`investmentops.ai_providers`, ya que solo existe un proveedor de datos
fundamentales activo a la vez para todo el sistema, no uno por agente).
Documenta la misma división de responsabilidades ya probada del lado de
IA: `resolve_fundamentals_provider(config) -> str` (resuelve el nombre)
vs. `build_fundamentals_provider(provider_name, *, config=None) ->
DataProvider` (traduce el nombre a la clase concreta, en
`investmentops/data_providers/factory.py`, todavía no implementado).
Ningún código Python se modificó en esta tarea.

## Archivos creados o modificados

Creados:
- `investmentops/data_providers/PROVIDER_SELECTION.md`

Modificados:
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Diseño del mecanismo de selección/factory para proveedores de
datos": "Implementar `investmentops/data_providers/factory.py` con
`build_fundamentals_provider(provider_name, *, config=None) ->
DataProvider`..."