# PROGRESS.md

**Última actualización:** 2026-07-25

## Última tarea completada

Fase 9, "Detección de cambios" → "Implementar la comparación entre el
resultado de investigación actual y el guardado en el histórico de la
ejecución anterior para el mismo ticker." (TASKS.md).

### Qué se implementó

`investmentops/core/change_detection.py` (nuevo). Implementa los dos
criterios ya decididos en `investmentops/core/CHANGE_DETECTION.md`:

- `detect_news_changes(current_news, previous_news)`: una `News` actual
  se marca como nueva si su `url` no aparece entre las noticias del
  histórico cacheado. Sin base de comparación (`previous_news is None`)
  se declara explícitamente, sin asumir que todo es nuevo.
- `detect_valuation_change(current_market_data, previous_market_data,
  threshold=0.05)`: variación relativa de `MarketData.price` contra un
  umbral por defecto del 5%; sin base de comparación si falta algún
  `MarketData`; "no calculable" (sin `ZeroDivisionError`) si
  `price_old == 0`.
- `detect_changes(ticker, current_news=..., current_market_data=...,
  ...)`: obtiene el histórico cacheado vía
  `investmentops.data_layer.history.get_research_detail` (Fase 7, sin
  disparar ninguna consulta externa) y encadena ambas comparaciones en
  un `ChangeDetectionResult`.

No se modificó ningún módulo existente: es un archivo nuevo y
puramente aditivo. Se agregó `investmentops/tests/test_core_change_detection.py`.

## Archivos creados o modificados

Creados:
- `investmentops/core/change_detection.py` (nuevo)
- `investmentops/tests/test_core_change_detection.py` (nuevo)

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 9, "Detección de cambios" → "Implementar el marcado de qué
elementos cambiaron respecto a la ejecución previa" (siguiente tarea
pendiente de esa sección).