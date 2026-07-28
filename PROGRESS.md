# PROGRESS.md

**Última actualización:** 2026-07-28

## Última tarea completada

Fase 10, "Primer proveedor de datos fundamentales alternativo
(Finnhub)": "Implementar `FinnhubFundamentalsProvider` en
`investmentops/data_providers/finnhub.py`, cumpliendo el contrato
`DataProvider` (`fetch(ticker) -> RawProviderData`), leyendo sus
credenciales desde una sección nueva y separada
`[data_providers.fundamentals_finnhub]`..."

Se creó `FinnhubFundamentalsProvider` en
`investmentops/data_providers/finnhub.py`, implementando el contrato
`DataProvider` sobre el mapeo ya fijado en
`investmentops/data_providers/FINNHUB_MAPPING.md`:

- `fetch(ticker)` hace una única llamada a
  `/stock/financials-reported?symbol=<ticker>&freq=annual` para
  construir `income_statement`/`balance_sheet_statement`: por cada
  periodo de `"data"`, busca dentro de `"report"."ic"`/`"report"."bs"`
  (listas de conceptos XBRL, no campos con nombre fijo como en FMP) los
  valores de ingresos, utilidad neta y deuda total, usando una lista de
  identificadores de concepto candidatos en orden de prioridad
  (`_find_concept_value`). Un periodo sin el concepto buscado
  simplemente no se incluye en esa sección, sin inventar un valor.
- Combina `/quote` (precio, timestamp) y `/stock/profile2`
  (`marketCapitalization`, convertida de millones a unidades absolutas)
  en un único elemento de `payload["quote"]`.
- El `payload` resultante tiene exactamente la misma forma ya esperada
  por `financial_statement_from_raw`/`market_data_from_raw` (Fase 1):
  no se requiere ningún cambio en la capa de normalización para que
  este proveedor sea intercambiable con `FMPFundamentalsProvider`.
- Las credenciales se leen desde una sección nueva y separada,
  `[data_providers.fundamentals_finnhub]` (agregada a
  `config.example.toml`), distinta de `[data_providers.fundamentals]`
  (que sigue siendo la de FMP).
- Cualquier fallo de red, autenticación, límite de tasa, error de
  servidor o JSON inválido se traduce a `DataProviderError`, mismo
  criterio ya aplicado por `FMPFundamentalsProvider`/
  `FMPComparablesProvider`. Si ningún periodo produjo datos utilizables,
  se señala como si el ticker no existiera.

No se registró `"finnhub"` en `investmentops/data_providers/factory.py`
ni se escribieron sus pruebas (mockeando `requests.get`): son tareas
separadas y siguientes de esta misma sección, ya reflejadas sin cambios
en `TASKS.md`.

## Archivos creados o modificados

Creados:
- `investmentops/data_providers/finnhub.py`

Modificados:
- `config.example.toml` (nueva sección `[data_providers.fundamentals_finnhub]`, comentario actualizado en `[data_providers.fundamentals].provider`)
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Primer proveedor de datos fundamentales alternativo
(Finnhub)": "Registrar `'finnhub'` en
`investmentops/data_providers/factory.py` (`_PROVIDER_FACTORIES` de
datos), sin modificar `FMPFundamentalsProvider` ni el resto del
factory."