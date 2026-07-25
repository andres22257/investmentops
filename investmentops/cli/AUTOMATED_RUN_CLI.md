# investmentops/cli/AUTOMATED_RUN_CLI.md
# Sintaxis del comando "automatizado" de la watchlist, incorporando
# detección de cambios (Fase 9)

Cubre la tarea "Definir la sintaxis del comando que ejecuta la
investigación completa de la watchlist en modo 'automatizado' (sin
intervención manual)" (TASKS.md, Fase 9, "Orquestador y CLI").

Esta tarea es de **diseño/documentación**, no de código: decide qué
comando de CLI invoca el scheduler del sistema operativo (ya elegido en
`AUTOMATION.md`) para ejecutar la watchlist completa incorporando la
detección de cambios ya implementada (`investmentops.core.change_detection`,
Fase 9, "Detección de cambios"), antes de conectar esa detección al flujo
real (tarea siguiente de esta misma sección, "Implementar ese comando
reutilizando el flujo de la Fase 8, incorporando la detección de
cambios"). No se toca `investmentops/cli/__init__.py`,
`investmentops/core/orchestrator.py` ni `investmentops/__main__.py` en
esta tarea.

## Contexto: qué ya existe para soportar este comando

- **`watchlist run`** (Fase 8, ver `WATCHLIST_RUN_CLI.md`, ya
  implementado): re-investiga todas las empresas de la watchlist local
  de una sola vez y genera sus reportes, reutilizando
  `list_watchlist`/`investigate_and_generate_reports`. Ya es, por
  diseño, un comando que se invoca, hace su trabajo y termina — sin
  ningún prompt interactivo ni entrada manual durante su ejecución.
- **`AUTOMATION.md`** (Fase 9, "Diseño de la ejecución programada", ya
  decidido): el mecanismo de automatización es el scheduler del sistema
  operativo (`cron`/`launchd`/`systemd` timers/Task Scheduler), que
  invoca un comando de CLI ya existente. Ese documento ya señala
  explícitamente: *"`watchlist run`... ya es, por diseño, exactamente el
  tipo de comando que un scheduler de sistema operativo necesita"*, y
  deja abierta la posibilidad de que el comando final "difiera" de
  `watchlist run` si la detección de cambios lo requiere, como decisión
  de esta tarea (y de la siguiente), no de `AUTOMATION.md`.
- **`detect_changes`/`mark_changes`** (Fase 9, "Detección de cambios",
  ya implementados en `investmentops/core/change_detection.py`): dado un
  ticker y los datos normalizados actuales (noticias, datos de mercado),
  comparan contra el histórico cacheado (`get_research_detail`, Fase 7)
  y producen un `ChangeSummary` legible (nuevas noticias, variación de
  valoración relevante). Todavía **no están conectados** a
  `run_watchlist`, `investigate`, ni a ningún comando de CLI: viven como
  piezas puras, invocables por separado.

Esta tarea solo define **qué comando invoca el usuario/scheduler** y
**qué debe incorporar ese comando en espíritu**, sin tocar ninguna de
las piezas ya existentes.

## Decisión: no se introduce un subcomando nuevo — `watchlist run` se extiende para incorporar la detección de cambios

Se decide que **no existe un comando "automatizado" separado y
distinto** de `watchlist run`. En su lugar, `watchlist run` (ya
existente, Fase 8) se **extiende en la tarea de implementación
siguiente** para que, además de re-investigar y generar reportes, invoque
también `detect_changes`/`mark_changes` para cada ticker antes de
sobrescribir su histórico, incorporando el resumen de cambios a la
salida en consola.

La sintaxis, por lo tanto, **no cambia**:

```bash
python -m investmentops watchlist run
```

### Por qué no se introduce un subcomando/flag nuevo

- **`ROADMAP.md`, Fase 9, ya describe la automatización como una
  extensión de comportamiento, no como un comando nuevo**: *"Los
  reportes generados automáticamente pueden resaltar qué cambió desde
  la última ejecución... El usuario obtiene un flujo de 'investigación
  continua' de bajo esfuerzo"* — no se menciona un comando separado
  "modo automatizado" vs. "modo manual"; la única diferencia es que la
  ejecución ocurre sin intervención humana (ya resuelto por
  `AUTOMATION.md`, "el scheduler invoca el mismo comando que el usuario
  ya podría correr manualmente").
- **No hay ninguna razón funcional para que "ejecutar la watchlist
  manualmente" y "ejecutarla vía scheduler" sean comandos distintos.**
  El propio `AUTOMATION.md` ya lo señala: *"cualquier mecanismo de
  programación del sistema operativo ya puede ejecutar `python -m
  investmentops watchlist run` tal cual existe hoy"*. Introducir un
  segundo comando (ej. `watchlist automated-run`) que hiciera
  exactamente lo mismo más detección de cambios sería duplicar
  funcionalidad: un usuario que ejecuta `watchlist run` manualmente
  también se beneficia de saber qué cambió desde la última vez, no solo
  cuando lo dispara un scheduler.
- **Consistente con el criterio de "no sobre-diseñar antes de tener el
  caso de uso real"** ya aplicado repetidamente en el proyecto (ver
  `investmentops/data_layer/market_data.py`,
  `investmentops/data_layer/CACHE.md`): no hay hoy ningún caso de uso que
  distinga "modo manual" de "modo automatizado" más allá de quién dispara
  la ejecución (el usuario o el scheduler), y eso ya está resuelto sin
  ningún cambio de código (`AUTOMATION.md`).
- **Evita fragmentar el comportamiento del comando ya documentado en
  `WATCHLIST_RUN_CLI.md`** (que ya fija "siempre genera reportes, sin
  flag para omitirlos"): agregar ahora una bifurcación de comportamiento
  (con detección de cambios vs. sin ella) introduciría una decisión de
  diseño no pedida por `TASKS.md`, que solo habla de "el comando que
  ejecuta la investigación completa de la watchlist en modo
  'automatizado'" — no de dos variantes del mismo comando.

## Qué debe incorporar `watchlist run` en la tarea de implementación siguiente

Esta tarea no implementa nada, pero deja fijada, a modo de contrato
mínimo para la tarea siguiente ("Implementar ese comando reutilizando
el flujo de la Fase 8, incorporando la detección de cambios"):

- Para **cada ticker** de la watchlist, antes (o como parte) de generar
  sus reportes, se debe invocar `detect_changes`/`mark_changes` (Fase 9,
  ya implementados) comparando los datos normalizados recién obtenidos
  contra el histórico cacheado de la ejecución anterior (vía
  `get_research_detail`, Fase 7), y mostrar el `ChangeSummary` resultante
  en la salida de consola de ese ticker (reutilizando
  `format_watchlist_run_result`/`format_research_result`, extendidos si
  hace falta).
- **Sin base de comparación** (primera ejecución para un ticker de la
  watchlist): `mark_changes` ya devuelve `has_changes=False` sin
  descripciones (ver `investmentops/core/change_detection.py`); el
  comando debe reflejar honestamente esa ausencia, no inventar "sin
  cambios" como si hubiera habido una comparación real. La forma exacta
  de esa distinción en el texto de consola es una decisión de la tarea
  de implementación, no de esta.
- **Un fallo al detectar cambios para un ticker no debe impedir** que se
  generen sus reportes ni que se investiguen los demás tickers de la
  watchlist — mismo principio de "un ticker problemático no detiene a
  los demás" ya aplicado por `compare`/`run_watchlist`.
- **La detección de cambios usa datos ya normalizados de la ejecución
  actual** (noticias, `MarketData`), no requiere ninguna consulta nueva a
  un proveedor externo más allá de las que `investigate(...)` ya realiza
  para producir esos mismos datos.

## Fuera de alcance de esta tarea

- Implementar la conexión real entre `run_watchlist`/`investigate` y
  `detect_changes`/`mark_changes`: tarea siguiente y separada de esta
  misma sección ("Implementar ese comando reutilizando el flujo de la
  Fase 8, incorporando la detección de cambios").
- El formato exacto de presentación del `ChangeSummary` en la salida de
  consola (`format_watchlist_run_result`) o en los reportes Markdown/HTML
  (sección "Añadir a la plantilla de reporte... una sección opcional de
  'cambios desde la última ejecución'"): tareas separadas y posteriores
  de "Orquestador y CLI"/"Reportes" en esta misma fase.
- Cualquier cambio a `investmentops/cli/__init__.py`,
  `investmentops/core/orchestrator.py` o
  `investmentops/__main__.py`: ninguno se modifica en esta tarea de
  sintaxis.