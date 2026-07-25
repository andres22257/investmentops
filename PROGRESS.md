# PROGRESS.md

**Última actualización:** 2026-07-25

## Última tarea completada

Fase 9, "Detección de cambios" → "Definir qué se considera 'cambio
relevante' desde la última ejecución (ej. nuevas noticias, variación de
valoración por encima de un umbral)." (TASKS.md).

### Qué se implementó

`investmentops/core/CHANGE_DETECTION.md` (nuevo). Decisión: la
detección de cambios se basa exclusivamente en los datos normalizados
ya cacheados por la Fase 7 (`ResearchDetail`, vía
`investmentops.data_layer.history.get_research_detail`), no en
hallazgos de IA (que nunca se persisten, limitación ya documentada en
`HISTORY_MODEL.md`). Dos criterios para el MVP:

1. **Nuevas noticias**: una `News` de la investigación actual es
   "nueva" si su `url` no aparece entre las noticias del
   `ResearchDetail.news` cacheado de la ejecución anterior. Sin base de
   comparación (`ResearchDetail.news is None`) se declara
   explícitamente como tal, sin asumir que todo es nuevo.
2. **Variación de valoración por encima de un umbral**: variación
   relativa de `MarketData.price` (no de P/E ni P/S, que pueden ser
   `None` según los datos financieros del periodo) entre el snapshot
   cacheado y el actual, con un umbral por defecto del 5% (parámetro
   explícito de la futura función de comparación, no una clave nueva de
   `config.local.toml`). Sin base de comparación
   (`ResearchDetail.market_data is None`) o con `price_old == 0` (no
   calculable), se declara explícitamente, sin inventar un valor.

Quedan fuera del MVP los cambios en `FinancialStatement`/
`FinancialStatementSeries`/`Comparables` y cualquier filtrado temático
de noticias, mismo criterio de "no sobre-diseñar sin caso de uso
concreto" ya aplicado repetidamente en el proyecto. Es una tarea
puramente de diseño/documentación: no se modificó ningún código.

## Archivos creados o modificados

Creados:
- `investmentops/core/CHANGE_DETECTION.md` (nuevo)

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 9, "Detección de cambios" → "Implementar la comparación entre el
resultado de investigación actual y el guardado en el histórico de la
ejecución anterior para el mismo ticker" (siguiente tarea pendiente de
esa sección).