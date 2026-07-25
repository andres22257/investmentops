# PROGRESS.md

**Última actualización:** 2026-07-25

## Última tarea completada

Fase 9, "Detección de cambios" → "Implementar el marcado de qué
elementos cambiaron respecto a la ejecución previa." (TASKS.md).

### Qué se implementó

`ChangeSummary`/`mark_changes` en `investmentops/core/change_detection.py`
(módulo ya existente, extendido). Traduce un `ChangeDetectionResult` ya
calculado (salida de `detect_changes`, Fase 9, tarea anterior) a un
resumen legible en español, generado por plantilla determinista — mismo
criterio ya aplicado por `_describe_trend`
(`investmentops.analysis_engines.trends`) y
`_describe_relevant_news_count`
(`investmentops.analysis_engines.news_relevance`): no invoca IA ni
inventa datos, solo describe lo que el resultado ya calculado expone.

- `ChangeSummary`: `has_changes: bool`, `descriptions: Sequence[str]`.
- `mark_changes(result)`: agrega una descripción por noticias nuevas
  (solo si hay base de comparación y `new_news` no está vacío) y otra
  por variación de valoración relevante (solo si `is_relevant` es
  `True`, indicando si el precio subió o bajó, el porcentaje y el
  umbral usado). Nunca marca un cambio cuando no hay base de
  comparación para ese criterio (no confunde "sin histórico previo"
  con "todo cambió").

No se modificó ningún otro módulo. Se agregó
`investmentops/tests/test_core_change_detection_marking.py`.

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_core_change_detection_marking.py` (nuevo)

Modificados:
- `investmentops/core/change_detection.py` (se agregó `ChangeSummary`/`mark_changes` y se actualizó el docstring del módulo)
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 9, "Orquestador y CLI" → "Definir la sintaxis del comando que
ejecuta la investigación completa de la watchlist en modo
'automatizado' (sin intervención manual)" (siguiente tarea pendiente de
esa sección).