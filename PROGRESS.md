# PROGRESS.md

**Última actualización:** 2026-07-24

## Última tarea completada

Fase 7, "CLI" → "Definir la sintaxis del nuevo comando para ver el
detalle de una investigación anterior específica." (TASKS.md).

### Qué se implementó

Tarea de diseño/documentación, no de código (mismo tipo de tarea ya
aplicado en `CLI.md`/`COMPARE_CLI.md`/`HISTORY_CLI.md`).

`investmentops/cli/DETAIL_CLI.md` (nuevo). Decisión: un cuarto
subcomando, `detail TICKER` (un único ticker obligatorio, reutilizando
`_validate_ticker` ya existente), agregado junto a
`investigate`/`compare`/`history` sin modificar ninguno de los tres.
Reutiliza, sin tocarla, `investmentops.data_layer.history.get_research_detail`
(ya implementada en la tarea anterior de "Capa de datos"). Sin flags en
esta tarea: si el comando reutiliza los generadores de reporte
existentes (`render_markdown`/`render_html`) queda deliberadamente
abierto para la tarea de implementación siguiente ("Implementar el
comando de detalle, reutilizando los generadores de reporte existentes
si aplica"). Documenta la distinción con `history` (resumen de todas
las empresas vs. contenido completo de una) y deja anotada la
expectativa de un mensaje explícito para un ticker sin histórico.

No se modificó `investmentops/cli/__init__.py` ni
`investmentops/__main__.py`: el parseo real, la conexión con
`get_research_detail` y el formato de salida son la tarea siguiente.

## Archivos creados o modificados

Creados:
- `investmentops/cli/DETAIL_CLI.md`

Modificados:
- `TASKS.md` (una tarea marcada como completada)
- `PROGRESS.md` (este archivo)

## Próxima tarea recomendada

Fase 7, "CLI" → "Implementar el comando de detalle, reutilizando los
generadores de reporte existentes si aplica."