# PROGRESS.md

**Última actualización:** 2026-07-28

## Última tarea completada

Fase 10, "Primer proveedor de datos fundamentales alternativo
(Finnhub)": "Elegir y documentar el mapeo de endpoints de Finnhub a los
tres tipos de datos crudos que ya combina `FMPFundamentalsProvider.fetch`
(estado de resultados, balance general, cotización), en un documento
nuevo `investmentops/data_providers/FINNHUB_MAPPING.md`, sin implementar
código todavía."

Tarea de **diseño/documentación pura**, sin cambios de código. Se creó
`investmentops/data_providers/FINNHUB_MAPPING.md`, fijando:

- `income_statement`/`balance_sheet_statement`: ambos provienen de una
  única llamada a `/stock/financials-reported` (`freq` equivalente a
  `period`), leyendo `"report"."ic"`/`"report"."bs"` — listas de
  conceptos por línea (formato tipo XBRL), a diferencia de los campos
  con nombre fijo que ya entrega FMP. El cliente concreto (tarea
  siguiente) deberá traducir esos conceptos a los campos fijos
  `"revenue"`/`"netIncome"`/`"totalDebt"` ya esperados por
  `financial_statement_from_raw`, sin que la capa de normalización
  tenga que cambiar.
- `quote`: combina dos llamadas — `/quote` (precio, timestamp) y
  `/stock/profile2` (`marketCapitalization`) — en un único elemento de
  la lista `"quote"` del payload, mismo criterio ya usado por
  `FMPFundamentalsProvider.fetch` para combinar varios endpoints propios
  en un único `payload`.

No se implementó ningún código (`FinnhubFundamentalsProvider`, su
registro en `factory.py`, sus pruebas, y la confirmación de soporte de
series históricas quedan como tareas separadas y siguientes de esta
misma sección, ya reflejadas sin cambios en `TASKS.md`).

## Archivos creados o modificados

Creados:
- `investmentops/data_providers/FINNHUB_MAPPING.md`

Modificados:
- `TASKS.md`
- `PROGRESS.md`

(Ningún archivo de código fuente se modificó, conforme al alcance de
esta tarea de diseño/documentación.)

## Próxima tarea recomendada

Fase 10, "Primer proveedor de datos fundamentales alternativo
(Finnhub)": "Implementar `FinnhubFundamentalsProvider` en
`investmentops/data_providers/finnhub.py`, cumpliendo el contrato
`DataProvider` (`fetch(ticker) -> RawProviderData`), leyendo sus
credenciales desde una sección nueva y separada
`[data_providers.fundamentals_finnhub]` (o el nombre que se decida en la
tarea de mapeo) para no mezclar credenciales con
`[data_providers.fundamentals]` cuando el proveedor activo sea FMP."