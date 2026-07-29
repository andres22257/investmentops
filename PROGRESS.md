# PROGRESS.md

**Última actualización:** 2026-07-28

## Última tarea completada

Fase 10, "Primer proveedor de datos fundamentales alternativo
(Finnhub)": "Confirmar (documentado, no necesariamente implementado en
esta tarea) si `FinnhubFundamentalsProvider` soporta series históricas
(`fetch_historical`); si no las soporta, dejar explícito que el
orquestador ya maneja esa ausencia sin fallar (`hasattr(provider,
"fetch_historical")`, ya implementado desde la Fase 3), sin necesidad de
ningún cambio adicional."

`investmentops/data_providers/FINNHUB_HISTORICAL_SUPPORT.md` (nuevo)
confirma que `FinnhubFundamentalsProvider` (`investmentops/data_providers/finnhub.py`)
no implementa `fetch_historical`: solo cumple el contrato `DataProvider`
básico (`fetch(ticker)`). Aunque el endpoint `/stock/financials-reported`
que ya usa `fetch()` en principio permitiría implementarlo (ya devuelve
varios periodos y acepta `freq`), no hay hoy un caso de uso que lo
requiera, por lo que no se implementa (criterio de no sobre-diseñar ya
aplicado en el resto del proyecto). Se confirma que el orquestador
(`investigate`, `investmentops/core/orchestrator.py`) ya maneja esta
ausencia sin fallar, vía el chequeo genérico `provider is None or
hasattr(provider, "fetch_historical")` ya implementado desde la Fase 3
para el motor de tendencia y reutilizado sin cambios en la Fase 6 para
el agente `growth`: si Finnhub está configurado como proveedor activo,
ambos motores simplemente se omiten para esa investigación, sin
registrar ningún `ResearchFailure`. No se modificó ningún código: es una
tarea puramente de confirmación/documentación.

## Archivos creados o modificados

Creados:
- `investmentops/data_providers/FINNHUB_HISTORICAL_SUPPORT.md`

Modificados:
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Con esta tarea se completa la sección "Primer proveedor de datos
fundamentales alternativo (Finnhub)" y, con ella, toda la Fase 10
("Soporte multiproveedor (datos financieros e IA)") de `TASKS.md`. No
quedan tareas pendientes (`- [ ]`) en el documento: cualquier trabajo
siguiente requeriría primero definir una nueva fase o extender
`ROADMAP.md`/`TASKS.md` con alcance nuevo, lo cual está fuera de lo que
esta conversación puede decidir por sí sola.