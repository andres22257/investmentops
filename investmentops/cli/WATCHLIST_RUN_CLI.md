# investmentops/cli/WATCHLIST_RUN_CLI.md
# Sintaxis del comando para re-investigar toda la watchlist (Fase 8)

Cubre la tarea "Definir la sintaxis del comando para re-investigar
todas las empresas de la watchlist de una sola vez" (TASKS.md, Fase 8,
"CLI").

Esta tarea es de **diseño/documentación**, no de código: decide la
sintaxis del nuevo comando antes de implementarlo (próxima tarea de
esta misma sección, "Implementar ese comando, reutilizando el
orquestador existente para cada ticker de la lista"). No se toca
`investmentops/cli/__init__.py` ni `investmentops/__main__.py` en esta
tarea.

## Punto de entrada

Mismo punto de entrada ya fijado en `investmentops/cli/CLI.md` y
reutilizado por `COMPARE_CLI.md`/`HISTORY_CLI.md`/`DETAIL_CLI.md`/
`WATCHLIST_CLI.md`:

```bash
python -m investmentops <subcomando> [argumentos]
```

## Contexto: qué ya existe para soportar este comando

- `investmentops.data_layer.watchlist.list_watchlist(...)` (Fase 8,
  "Capa de datos", ya implementada) devuelve los tickers actuales de la
  watchlist local, en orden de inserción.
- `investmentops.core.orchestrator.investigate(ticker, ...)` (Fase 1) y
  `investigate_and_generate_reports(ticker, ...)` (Fase 2) ya ejecutan
  el flujo completo de investigación para un único ticker, incluyendo
  el manejo de fallos parciales sin detener el resto del flujo y la
  generación opcional de reportes Markdown/HTML.
- `investmentops.core.orchestrator.compare(tickers, ...)` (Fase 5) ya
  muestra el patrón de "ejecutar `investigate` una vez por ticker de
  una lista y agrupar los resultados", reutilizado en espíritu por el
  comando de esta tarea (aunque `compare` no genera reportes por su
  cuenta: esa composición es parte de la tarea de implementación
  siguiente, no de esta).

Esta tarea solo define **cómo se invoca desde la CLI**, sin tocar
ninguna de estas piezas ni sus contratos.

## Decisión: acción `run`, anidada bajo `watchlist`

`investmentops/cli/WATCHLIST_CLI.md` ya anticipó explícitamente este
momento, al justificar por qué `watchlist` se implementó como un
subcomando de dos niveles en vez de tres verbos planos:

> "Tiene margen natural de extensión: `ROADMAP.md`/`TASKS.md` ya
> anticipan un cuarto comando en esta misma fase ('re-investigar toda
> la watchlist de una sola vez')... que encaja de forma natural como
> una acción más bajo el mismo `watchlist <acción>` (ej. `watchlist
> run`), en vez de un quinto verbo plano sin relación aparente con los
> otros tres a simple vista."

Esta tarea cumple esa anticipación: se agrega una **cuarta** acción,
`run`, al mismo `watchlist_subparsers` ya usado por `add`/`remove`/
`list` (`investmentops/cli/__init__.py`,
`add_subparsers(dest="watchlist_action", required=True)`), sin
modificar ninguna de las tres ya existentes.

- **Nombre de la acción:** `run` (en inglés, mismo criterio ya aplicado
  a `add`/`remove`/`list`: identificadores de código en inglés,
  mensajes al usuario en español). Se descarta `investigate` como
  nombre de la acción (aunque describiría mejor lo que hace) para no
  generar confusión con el subcomando de nivel superior ya existente
  `investigate TICKER` (Fase 1), que opera sobre un único ticker
  explícito, no sobre la watchlist.

## Sintaxis

```bash
python -m investmentops watchlist run
```

- **Sin argumentos posicionales.** Igual criterio que `watchlist list`
  (`WATCHLIST_CLI.md`) y que `history` (`HISTORY_CLI.md`): el comando
  no necesita identificar ningún ticker concreto, ya que opera sobre
  **todos** los tickers actuales de la watchlist (`list_watchlist(...)`
  ya los obtiene por su cuenta).
- **Sin flags en esta tarea**, en particular:
  - **Sin `--format`.** A diferencia de `investigate TICKER`, que ya
    tiene un flag `--format` opcional (Fase 2) para elegir si generar
    reportes y en qué formato, esta tarea de sintaxis no define
    todavía si `watchlist run` genera reportes por defecto, los genera
    siempre, o requiere un flag explícito para hacerlo. Esa decisión es
    parte del contenido de la tarea de implementación siguiente
    ("reutilizando el orquestador existente para cada ticker de la
    lista"), no de esta tarea de sintaxis — mismo criterio ya aplicado
    en `DETAIL_CLI.md` ("si el detalle se muestra como texto plano... o
    si además puede volcarse a un reporte... es explícitamente el
    contenido de la tarea siguiente").
  - **Sin `--config`**, mismo criterio ya aplicado a los demás
    subcomandos: la configuración se resuelve automáticamente por
    convención (`config.local.toml` en la raíz del proyecto).

### Ejemplo de invocación

```bash
python -m investmentops watchlist run
```

## Comportamiento esperado ante una watchlist vacía (alcance de la tarea de implementación siguiente)

Esta tarea no define qué debe imprimirse en consola si
`list_watchlist(...)` devuelve una lista vacía. Queda anotado aquí, a
modo de expectativa mínima para la tarea siguiente, que ese caso debe
indicarse explícitamente (mismo criterio ya usado por
`format_research_history`/`format_watchlist` para "No hay
investigaciones previas guardadas."/"La watchlist está vacía."), en vez
de no hacer nada ni imprimir una salida vacía sin explicación.

## Manejo de fallos parciales (alcance de la tarea de implementación siguiente)

Esta tarea tampoco define, en detalle, cómo se presenta en consola el
resultado de investigar varias empresas a la vez (uno o varios
`ResearchResult`, cada uno potencialmente con sus propios
`ResearchFailure`). Se deja anotado, como expectativa mínima
consistente con el resto del proyecto (`investigate`, `compare`, ambos
ya con manejo de fallos parciales sin detener el resto del flujo), que
un fallo al investigar una empresa de la watchlist **no debe impedir**
que las demás se investiguen y (si aplica) generen su reporte — mismo
principio ya aplicado por `investmentops.core.orchestrator.compare`.

## Fuera de alcance de esta tarea

- Implementar el parseo real con `argparse` de `watchlist run` (tarea
  siguiente, "Implementar ese comando, reutilizando el orquestador
  existente para cada ticker de la lista").
- Decidir si el comando genera reportes por defecto, siempre, o solo
  con un flag explícito, y en qué formato(s): decisión de la tarea de
  implementación siguiente.
- Conectar la acción `run` con `list_watchlist`/`investigate`/
  `investigate_and_generate_reports` en `dispatch`
  (`investmentops/cli/__init__.py`): misma tarea siguiente.
- El formato exacto de impresión en consola del resultado (uno o varios
  `ResearchResult`, rutas de reportes generados, fallos parciales):
  misma tarea siguiente.
- Cualquier lógica de detección de cambios desde la última ejecución
  (ej. "qué cambió desde ayer"): fuera de alcance de la Fase 8,
  corresponde a la Fase 9 ("Automatización diaria"), ver `ROADMAP.md`.