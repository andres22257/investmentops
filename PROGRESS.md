# PROGRESS.md

**Última actualización:** 2026-07-28

## Última tarea completada

Fase 10, "Conexión del factory de datos con el orquestador": "Confirmar
(sin cambiar código, solo revisión) que todas las pruebas existentes de
`investigate`/`fetch_and_normalize`/`fetch_and_normalize_historical`/
`compare`/`run_watchlist` que inyectan un `DataProvider` de prueba siguen
pasando sin modificación, ya que la inyección explícita sigue teniendo
prioridad sobre el factory."

Tarea de **revisión pura**, sin cambios de código. Se confirmó, mediante
inspección del código real de `fetch_raw_data`/`fetch_raw_historical_data`
(`investmentops/core/orchestrator.py`, ya modificados en las dos tareas
anteriores de esta misma sección), que la rama de
`resolve_fundamentals_provider`/`build_fundamentals_provider` solo se
ejecuta cuando `provider is None`. Cualquier `provider` inyectado
explícitamente se usa tal cual, sin pasar por el factory, y se propaga
sin transformar a través de toda la cadena
(`fetch_and_normalize`/`fetch_and_normalize_historical` →
`investigate`/`run_trend_analysis_engine` → `compare`/`run_watchlist`).

Se revisaron los proveedores de prueba usados en `test_core_orchestrator.py`,
`test_core_orchestrator_trend_analysis.py`, `test_core_orchestrator_strategies.py`,
`test_core_orchestrator_strategies_integration.py`,
`test_core_orchestrator_watchlist_changes.py`, `test_core_orchestrator_news.py`,
`test_core_orchestrator_news_integration.py`, `test_core_orchestrator_comparables.py`,
`test_cli_dispatch.py`, `test_cli_dispatch_compare.py` y `test_cli_format.py`:
todos construyen sus propios `DataProvider` de prueba (`_DummyProvider`/
`_FailingProvider`, con `fetch`/`fetch_historical` según el caso) y los
pasan como `provider=...` explícito, sin depender de ninguna resolución
por configuración. Ninguno requiere modificación.

## Archivos creados o modificados

Modificados:
- `TASKS.md`
- `PROGRESS.md`

(Ningún archivo de código fuente se modificó, conforme al alcance de
esta tarea de revisión.)

## Próxima tarea recomendada

Fase 10, "Primer proveedor de datos fundamentales alternativo (Finnhub)":
"Elegir y documentar el mapeo de endpoints de Finnhub a los tres tipos de
datos crudos que ya combina `FMPFundamentalsProvider.fetch` (estado de
resultados, balance general, cotización), en un documento nuevo
`investmentops/data_providers/FINNHUB_MAPPING.md`, sin implementar código
todavía."