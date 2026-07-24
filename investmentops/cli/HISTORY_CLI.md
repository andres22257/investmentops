# Sintaxis del comando de listado de investigaciones anteriores (Fase 7)

Cubre la tarea "Definir la sintaxis del nuevo comando para listar
investigaciones anteriores" (TASKS.md, Fase 7, "CLI").

Esta tarea es de **diseño/documentación**, no de código: decide la
sintaxis del nuevo subcomando antes de implementar su parseo y conexión
reales (próxima tarea, "Implementar el comando de listado (empresa,
fecha de la última investigación)"). No se toca
`investmentops/cli/__init__.py` ni `investmentops/__main__.py` en esta
tarea.

## Punto de entrada

Mismo punto de entrada ya fijado en `investmentops/cli/CLI.md` y
reutilizado por `investmentops/cli/COMPARE_CLI.md`:

```bash
python -m investmentops <subcomando> [argumentos]
```

## Contexto: qué ya existe para soportar este comando

`investmentops.data_layer.history.list_research_history` (Fase 7, "Capa
de datos", ya implementada — ver PROGRESS.md) ya recorre el directorio
de caché y devuelve una lista de `ResearchHistoryEntry` (`ticker`,
`last_updated`, `available_data`), exactamente los campos que
`HISTORY_MODEL.md` decidió exponer al usuario. Esta tarea solo define
**cómo se invoca desde la CLI**, sin tocar esa función ni su contrato.

## Decisión: subcomando `history`, coherente con la estructura de subcomandos ya fijada

`investmentops/cli/CLI.md` (Fase 1) ya fijó una estructura de
**subcomandos** (`argparse` con `add_subparsers`), reutilizada sin
cambios por `compare` (Fase 5, ver `COMPARE_CLI.md`). Esta tarea agrega
un **tercer** subparser, `history`, junto a los ya existentes
`investigate`/`compare`, sin modificar ninguno de los dos.

- **Nombre del subcomando:** `history` (en inglés, mismo criterio ya
  aplicado a `investigate`/`compare`: identificadores de código en
  inglés, mensajes al usuario en español).
- Reutiliza el mismo `ArgumentParser` raíz (`build_parser`,
  `investmentops/cli/__init__.py`) y el mismo mecanismo de
  `add_subparsers(dest="command", required=True)` ya usado por los
  otros dos subcomandos.

## Sintaxis del subcomando `history`

```bash
python -m investmentops history
```

- **Sin argumentos posicionales.** A diferencia de `investigate TICKER`
  o `compare TICKER1 TICKER2 [...]`, listar el histórico no necesita
  identificar ninguna empresa concreta: `list_research_history` ya
  recorre *todo* el directorio de caché por su cuenta. Pedir un ticker
  aquí no tendría sentido — para ver el detalle de **una** empresa
  concreta ya existe el comando separado que define la tarea siguiente
  de esta misma sección ("Definir la sintaxis del nuevo comando para
  ver el detalle de una investigación anterior específica").
- **Sin flags en esta tarea.** No se introduce, por ejemplo, un flag de
  ordenamiento (`--sort-by`) ni de filtrado (`--ticker`): no hay hoy un
  caso de uso concreto que lo justifique (mismo criterio de "no
  inventar un umbral/opción sin caso de uso que lo justifique" ya
  aplicado repetidamente en el proyecto, ver `TREND_METRICS.md`,
  `NEWS_RELEVANCE.md`, `COMPARE_CLI.md`). `list_research_history` ya
  devuelve las entradas ordenadas alfabéticamente por `ticker`, lo cual
  es un orden por defecto razonable sin necesidad de una opción
  adicional.
- **Sin `--config`**, mismo criterio ya aplicado a `investigate`/
  `compare`: la configuración se resuelve automáticamente por
  convención (`config.local.toml` en la raíz del proyecto).

### Ejemplo de invocación

```bash
python -m investmentops history
```

## Salida esperada (alcance de la tarea de implementación siguiente)

Esta tarea no define el formato exacto de impresión en consola (esa
decisión, junto con la conexión real a `list_research_history` y el
manejo de una caché vacía, es el contenido de la tarea siguiente:
"Implementar el comando de listado (empresa, fecha de la última
investigación)"). Queda anotado aquí, a modo de expectativa mínima para
esa tarea, que la salida debe mostrar, por cada `ResearchHistoryEntry`,
al menos `ticker` y `last_updated` (los dos campos que pide literalmente
el título de la tarea siguiente en `TASKS.md`), y debe indicar
explícitamente si no hay ninguna investigación previa guardada (en vez
de imprimir una salida vacía sin explicación, mismo criterio ya usado
por `format_research_result` para "No se completó ningún análisis.").

## Fuera de alcance de esta tarea

- Implementar el parseo real con `argparse` del subcomando `history`
  (tarea siguiente, "Implementar el comando de listado...").
- Conectar el comando con `list_research_history(...)` y decidir el
  formato exacto de impresión en consola (misma tarea siguiente).
- La sintaxis y la implementación del comando de **detalle** de una
  investigación específica (`get_research_detail`): tareas separadas y
  posteriores de esta misma sección ("Definir la sintaxis del nuevo
  comando para ver el detalle de una investigación anterior
  específica" / "Implementar el comando de detalle...").
- Cualquier flag de filtrado u ordenamiento: sin caso de uso que lo
  justifique hoy (ver arriba).