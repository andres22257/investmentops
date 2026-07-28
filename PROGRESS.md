# PROGRESS.md

**Última actualización:** 2026-07-28

## Última tarea completada

Fase 10, "Primer proveedor de datos fundamentales alternativo
(Finnhub)": "Registrar `'finnhub'` en
`investmentops/data_providers/factory.py` (`_PROVIDER_FACTORIES` de
datos), sin modificar `FMPFundamentalsProvider` ni el resto del
factory."

`_PROVIDER_FACTORIES` en `investmentops/data_providers/factory.py`
ahora incluye `"finnhub": FinnhubFundamentalsProvider`, junto a
`"fmp": FMPFundamentalsProvider` ya existente. Cambio puramente
aditivo: no se modificó `FMPFundamentalsProvider`, ni
`build_fundamentals_provider`, ni ninguna entrada previa del mapeo.
Mismo patrón ya usado en `investmentops.ai_providers.factory` al
registrar OpenAI/Gemini/Ollama.

## Archivos creados o modificados

Modificados:
- `investmentops/data_providers/factory.py`
- `TASKS.md`
- `PROGRESS.md`

## Próxima tarea recomendada

Fase 10, "Primer proveedor de datos fundamentales alternativo
(Finnhub)": "Escribir pruebas para `FinnhubFundamentalsProvider`,
mockeando sus llamadas HTTP, siguiendo el mismo patrón de
`investmentops/tests/test_data_providers_fundamentals.py`."