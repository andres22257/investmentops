# PROGRESS.md

**Última actualización:** 2026-07-25

## Última tarea completada

Fase 9, "Reportes" → "Añadir a la plantilla de reporte (Markdown y
HTML) una sección opcional de 'cambios desde la última ejecución'"
(TASKS.md).

### Qué se implementó

`render_markdown` (`investmentops/reports/markdown.py`) y `render_html`
(`investmentops/reports/html.py`) ganaron un parámetro opcional nuevo,
`change_summary: ChangeSummary | None = None`
(`investmentops.core.change_detection.ChangeSummary`, ya producido por
`mark_changes`, Fase 9, "Detección de cambios", implementada en una
tarea anterior).

A diferencia de las demás secciones del reporte (todas derivadas de un
`AnalysisResult` dentro de `ResearchResult.analysis_results`), este
`ChangeSummary` no forma parte de `ResearchResult`: se calcula por
separado (hoy, solo dentro de
`investmentops.core.orchestrator.run_watchlist`), por lo que se pasa
como parámetro explícito en vez de intentar derivarlo del propio
resultado.

- **`change_summary=None` (por defecto):** la sección se omite por
  completo (ni siquiera se imprime un encabezado vacío), preservando
  sin cambios la salida de todo el código ya existente que invoca
  `render_markdown`/`render_html` sin este parámetro.
- **`change_summary` presente:** se agrega como **última sección** del
  documento (`## Cambios desde la última ejecución` en Markdown,
  `<h2>Cambios desde la última ejecución</h2>` en HTML), con una lista
  de las descripciones ya generadas por `mark_changes` (`- descripción`
  en Markdown, `<li>descripción</li>` en HTML) si
  `change_summary.has_changes` es `True`, o el mensaje explícito
  `NO_CHANGES_MESSAGE` ("(sin cambios detectados, o sin histórico
  previo con el que comparar)") en caso contrario — mismo texto ya
  usado por `investmentops.cli.format_watchlist_run_result`, ahora
  reexportado desde `investmentops.reports.markdown` para no
  duplicarlo.

Esta sección solo contextualiza los cambios ya detectados por
`mark_changes` (texto generado por plantilla determinista, sin ningún
proveedor de IA involucrado): no se agregó ninguna interpretación,
síntesis ni sugerencia de acción — confirmar esto explícitamente es la
tarea separada y siguiente de la misma sección ("Confirmar que esta
sección solo contextualiza cambios, sin emitir ninguna sugerencia de
acción").

No se conectó `render_markdown(..., change_summary=...)`/
`render_html(..., change_summary=...)` con `run_watchlist`/
`format_watchlist_run_result`: esa conexión no forma parte de esta
tarea (que solo agrega la sección a la plantilla), y sería una
extensión separada y posterior si se decide que los reportes en disco
de `watchlist run` también deben incluir esta sección.

## Archivos creados o modificados

Creados:
- `investmentops/tests/test_reports_markdown_changes.py`
- `investmentops/tests/test_reports_html_changes.py`

Modificados:
- `investmentops/reports/markdown.py` (`render_markdown`,
  `NO_CHANGES_MESSAGE`)
- `investmentops/reports/html.py` (`render_html`)
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 9, "Reportes" → "Confirmar que esta sección solo contextualiza
cambios, sin emitir ninguna sugerencia de acción" (TASKS.md).