# PROGRESS.md

**Última actualización:** 2026-07-28

## Última tarea completada

Fase 10, "Diseño del mecanismo de selección/factory para proveedores de
datos": "Implementar la función de resolución
`resolve_fundamentals_provider(config) -> str` (o equivalente) que lea
`[data_providers.fundamentals].provider` y devuelva `"fmp"` como valor
por defecto si está vacío/ausente, sin necesidad de un mapeo por
agente."

Se creó `investmentops/data_providers/selection.py`, siguiendo la
decisión ya documentada en
`investmentops/data_providers/PROVIDER_SELECTION.md`: una única función
`resolve_fundamentals_provider(config) -> str` que lee
`[data_providers.fundamentals].provider` (sin ningún mapeo por agente,
a diferencia de `resolve_agent_provider` del lado de IA) y devuelve
`DEFAULT_FUNDAMENTALS_PROVIDER` (`"fmp"`) si esa clave está ausente,
vacía, o son solo espacios — el mismo comportamiento ya vigente hoy sin
este mecanismo. No valida que el nombre devuelto tenga una integración
concreta (esa validación ya la hace
`investmentops.data_providers.factory.build_fundamentals_provider`, ya
implementada). No se modificó `investmentops/core/orchestrator.py`: la
conexión de `resolve_fundamentals_provider`/`build_fundamentals_provider`
con `fetch_raw_data`/`fetch_raw_historical_data` es tarea separada y
siguiente de esta misma sección.

## Archivos creados o modificados

Creados:
- `investmentops/data_providers/selection.py`
- `investmentops/tests/test_data_providers_selection.py`

Modificados:
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Diseño del mecanismo de selección/factory para proveedores de
datos": "Escribir pruebas para `build_fundamentals_provider`/
`resolve_fundamentals_provider`, confirmando que el comportamiento por
defecto (sin `provider` configurado) sigue siendo FMP." — Nota: las
pruebas de `resolve_fundamentals_provider` ya quedaron cubiertas en esta
misma tarea (`test_data_providers_selection.py`); la próxima conversación
debería revisar si falta algo adicional (ej. una prueba combinada
`resolve_fundamentals_provider` → `build_fundamentals_provider`
confirmando el comportamiento por defecto de punta a punta) antes de
pasar a "Conexión del factory de datos con el orquestador".