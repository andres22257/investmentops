# PROGRESS.md

**Última actualización:** 2026-07-28

## Última tarea completada

Fase 10, "Conexión del factory de datos con el orquestador": "Aplicar el
mismo cambio mínimo a `fetch_raw_historical_data` (mismo criterio: solo
el punto donde se construye el proveedor por defecto)."

`fetch_raw_historical_data` en `investmentops/core/orchestrator.py` ya
no instancia `FMPFundamentalsProvider(config=config)` directamente
cuando no se inyecta un `provider` explícito: ahora resuelve la
configuración (`config` recibido, o `load_config()` si no se indicó),
resuelve el nombre del proveedor con `resolve_fundamentals_provider(cfg)`
(por defecto `"fmp"` si `[data_providers.fundamentals].provider` está
vacío/ausente) y construye la instancia concreta con
`build_fundamentals_provider(provider_name, config=cfg)` — exactamente
el mismo cambio ya aplicado a `fetch_raw_data` en la tarea anterior de
esta misma sección. La firma pública no cambió, y un `provider`
inyectado explícitamente sigue teniendo prioridad absoluta, sin pasar
por esta rama nueva, preservando sin cambios el comportamiento de todas
las pruebas ya existentes que inyectan un proveedor de prueba con
`fetch_historical` (ej. `test_core_orchestrator_trend_analysis.py`).

No se modificó `fetch_raw_data`, `fetch_and_normalize`,
`fetch_and_normalize_historical` ni ningún proveedor/motor existente.

## Archivos creados o modificados

Modificados:
- `investmentops/core/orchestrator.py`
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Conexión del factory de datos con el orquestador": "Confirmar
(sin cambiar código, solo revisión) que todas las pruebas existentes de
`investigate`/`fetch_and_normalize`/`fetch_and_normalize_historical`/
`compare`/`run_watchlist` que inyectan un `DataProvider` de prueba siguen
pasando sin modificación, ya que la inyección explícita sigue teniendo
prioridad sobre el factory."