# PROGRESS.md

**Última actualización:** 2026-07-28

## Última tarea completada

Fase 10, "Primer proveedor de datos fundamentales alternativo
(Finnhub)": "Escribir pruebas para `FinnhubFundamentalsProvider`,
mockeando sus llamadas HTTP, siguiendo el mismo patrón de
`investmentops/tests/test_data_providers_fundamentals.py`."

`investmentops/tests/test_data_providers_finnhub.py` (nuevo) cubre el
contrato `DataProvider` completo de `FinnhubFundamentalsProvider`:
cumplimiento del protocolo, éxito de punta a punta combinando las tres
llamadas HTTP (`/stock/financials-reported`, `/quote`,
`/stock/profile2`), parámetros de consulta enviados (`symbol`, `freq`,
`token`), normalización del ticker a mayúsculas, conversión de
`marketCapitalization` de millones a unidades absolutas, selección del
primer concepto XBRL candidato disponible (`_find_concept_value`),
periodos sin concepto de ingresos/utilidad neta reconocido (se omiten
de `income_statement` sin afectar `balance_sheet_statement` si su
concepto de deuda sí se encuentra), `quote` vacío cuando falta
precio/capitalización, ticker sin ningún periodo utilizable (o
`"data"` vacío) tratado como "no existe", ticker vacío, fallos de red,
401/403, 429, errores de servidor (≥400), JSON inválido, y resolución
de credenciales desde la sección separada
`[data_providers.fundamentals_finnhub]` (sin leer accidentalmente de
`[data_providers.fundamentals]`, que sigue siendo la de FMP). No se
modificó `investmentops/data_providers/finnhub.py` ni ningún otro
módulo: es una tarea puramente de pruebas.

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_data_providers_finnhub.py`

Modificados:
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Primer proveedor de datos fundamentales alternativo
(Finnhub)": "Confirmar (documentado, no necesariamente implementado en
esta tarea) si `FinnhubFundamentalsProvider` soporta series históricas
(`fetch_historical`); si no las soporta, dejar explícito que el
orquestador ya maneja esa ausencia sin fallar (`hasattr(provider,
"fetch_historical")`, ya implementado desde la Fase 3), sin necesidad
de ningún cambio adicional."