# PROGRESS.md

**Última actualización:** 2026-07-27

## Última tarea completada

Fase 10, "Diseño del mecanismo de selección/factory para proveedores de
datos": "Implementar `investmentops/data_providers/factory.py` con
`build_fundamentals_provider(provider_name, *, config=None) ->
DataProvider`, mapeando nombre de proveedor a clase concreta..."

Se creó `investmentops/data_providers/factory.py`, siguiendo exactamente
el mismo patrón ya usado en
`investmentops.ai_providers.factory.build_ai_provider`: un mapeo
explícito `_PROVIDER_FACTORIES = {"fmp": FMPFundamentalsProvider}` y una
función `build_fundamentals_provider(provider_name, *, config=None) ->
DataProvider` que instancia la clase concreta correspondiente, levantando
`DataProviderError` (con la lista de proveedores soportados) si el
nombre no tiene una integración implementada. No se modificó
`FMPFundamentalsProvider`, `investmentops/data_providers/contracts.py`
ni `investmentops/core/orchestrator.py`: esta pieza todavía no está
conectada al flujo real (esa conexión, y la función de resolución
`resolve_fundamentals_provider`, son tareas separadas y siguientes de
esta misma sección de `TASKS.md`).

## Archivos creados o modificados

Creados:
- `investmentops/data_providers/factory.py`
- `investmentops/tests/test_data_providers_factory.py`

Modificados:
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Diseño del mecanismo de selección/factory para proveedores de
datos": "Implementar la función de resolución `resolve_fundamentals_provider(config)
-> str` (o equivalente) que lea `[data_providers.fundamentals].provider`
y devuelva `"fmp"` como valor por defecto si está vacío/ausente."