# Revisión: la sección "Cambios desde la última ejecución" solo contextualiza (Fase 9)

Cubre la tarea "Confirmar que esta sección solo contextualiza cambios,
sin emitir ninguna sugerencia de acción" (TASKS.md, Fase 9, "Reportes").

Esta tarea es de **revisión/documentación**, no de código: audita el
estado actual del sistema (generación de las descripciones, plantillas
de reporte, presentación en consola) para confirmar que la sección
"Cambios desde la última ejecución" (agregada en la tarea anterior de
esta misma sección, ver `render_markdown`/`render_html` en
`investmentops/reports/markdown.py`/`investmentops/reports/html.py`)
respeta el mismo principio rector ya auditado para el resto del sistema
en `investmentops/reports/VERDICT_REVIEW.md` (Fase 6): informar, nunca
decidir ni sugerir una acción (ver `GOALS.md`, "el sistema informa y
contextualiza, nunca recomienda comprar o vender").

## Qué se revisó

### 1. Generación de las descripciones (`mark_changes`)

`investmentops.core.change_detection.mark_changes` (Fase 9, "Detección
de cambios", ya implementado) es la única fuente de las descripciones
que aparecen en esta sección. Sus dos plantillas, ambas deterministas
(no generadas por ningún proveedor de IA — no hay ninguna invocación a
`AIProvider` en todo `change_detection.py`):

- Noticias nuevas: `"Se encontraron {count} {noun} desde la última
  ejecución."` — una afirmación puramente cuantitativa (cuántas noticias
  nuevas hay), sin calificar su importancia ni sugerir leerlas, actuar
  sobre ellas, o revisarlas con urgencia.
- Variación de valoración: `"El precio {direction} un {pct}% desde la
  última ejecución (umbral: {threshold}%)."` — describe la dirección
  (`"subió"`/`"bajó"`) y la magnitud exacta del cambio, junto con el
  umbral usado para considerarlo relevante, sin ningún calificativo
  como "significativo", "preocupante", "atractivo", ni ninguna palabra
  que oriente hacia una lectura positiva o negativa del movimiento.

Ninguna de las dos plantillas usa verbos de acción ("considera",
"revisa", "aprovecha", "vende", "compra") ni juicios de valor. Mismo
criterio ya verificado para los agentes de estrategia en
`VERDICT_REVIEW.md`: la ausencia de esas palabras no es casualidad, es
consistente con que esta sección, igual que las demás, se limita a
reportar un hecho ya calculado.

### 2. Presentación en los reportes (`render_markdown`/`render_html`)

`render_markdown`/`render_html` (sección "Cambios desde la última
ejecución", ver docstrings de ambos módulos) vuelcan las descripciones
de `ChangeSummary.descriptions` **tal cual**, sin envolverlas en ningún
texto adicional propio del generador — ni un encabezado interpretativo,
ni una frase de cierre, ni ningún elemento que combine varios cambios en
una conclusión (mismo principio ya verificado en `VERDICT_REVIEW.md`
para las demás secciones del reporte: "no existe... ningún paso
posterior que combine el contenido de varias secciones en... una frase
de cierre tipo 'en conclusión...'"). Cuando no hay cambios relevantes, se
usa `NO_CHANGES_MESSAGE` ("(sin cambios detectados, o sin histórico
previo con el que comparar)"), una constatación neutral de ausencia, no
una sugerencia de que "todo está bien" o "no hace falta revisar nada".

### 3. Presentación en consola (`format_watchlist_run_result`)

`investmentops.cli.format_watchlist_run_result` (Fase 8/9) reutiliza las
mismas descripciones ya generadas por `mark_changes`, con el mismo
criterio: las imprime bajo el encabezado "Cambios desde la última
ejecución:", o el mismo mensaje explícito de ausencia si no hay cambios,
sin agregar ningún texto interpretativo adicional.

### 4. Pruebas ya existentes

`investmentops/tests/test_reports_markdown_changes.py`,
`investmentops/tests/test_reports_html_changes.py` y
`investmentops/tests/test_cli_watchlist_run_changes.py` ya verifican el
contenido exacto de las descripciones mostradas (texto literal
esperado), lo que de forma indirecta ya fija que el texto no incluye
ningún lenguaje prescriptivo: cualquier cambio futuro que introdujera una
sugerencia de acción rompería esas aserciones de texto exacto.

## Conclusión

No se encontró ningún punto del sistema — ni en `mark_changes` (la
fuente de las descripciones), ni en los generadores de reporte
(`render_markdown`/`render_html`), ni en la presentación de consola
(`format_watchlist_run_result`) — que emita una sugerencia de acción,
una recomendación de compra/venta, o cualquier juicio de valor sobre los
cambios detectados. La sección se limita, por construcción, a reportar
hechos ya calculados de forma determinista (cantidad de noticias nuevas,
dirección y magnitud de la variación de precio), consistente con
`GOALS.md` y con el mismo principio ya auditado para el resto del
sistema en `VERDICT_REVIEW.md`.

No se requirió ningún cambio de código para esta tarea: es una auditoría
que confirma un comportamiento ya correcto, documentada aquí como
registro explícito, mismo criterio ya aplicado en `VERDICT_REVIEW.md`
(Fase 6) y `PORTFOLIO_DATA_REVIEW.md` (Fase 7).

## Fuera de alcance de esta tarea

- Cualquier cambio de código: no se detectó ningún problema que lo
  requiriera.
- Conectar `render_markdown(..., change_summary=...)`/
  `render_html(..., change_summary=...)` con
  `run_watchlist`/`format_watchlist_run_result` (los reportes en disco de
  `watchlist run` no incluyen hoy esta sección): fuera de alcance de esta
  tarea, ya señalado como pendiente en `PROGRESS.md` de la tarea
  anterior.