# Sintaxis de los comandos de watchlist (Fase 8)

Cubre la tarea "Definir la sintaxis de los comandos de watchlist
(agregar, quitar, listar)" (TASKS.md, Fase 8, "CLI").

Esta tarea es de **diseño/documentación**, no de código: decide la
sintaxis de los nuevos comandos antes de implementar su parseo y
conexión reales (próximas tareas de esta misma sección: "Implementar el
comando para agregar...", "...quitar...", "...listar..."). No se toca
`investmentops/cli/__init__.py` ni `investmentops/__main__.py` en esta
tarea.

## Punto de entrada

Mismo punto de entrada ya fijado en `investmentops/cli/CLI.md` y
reutilizado por `COMPARE_CLI.md`/`HISTORY_CLI.md`/`DETAIL_CLI.md`:

```bash
python -m investmentops <subcomando> [argumentos]
```

## Contexto: qué ya existe para soportar estos comandos

`investmentops.data_layer.watchlist` (Fase 8, "Capa de datos", ya
implementada — ver PROGRESS.md) ya expone tres funciones puras, listas
para conectar:

- `add_to_watchlist(ticker, ...)`: agrega un ticker (idempotente),
  devuelve la lista completa resultante.
- `remove_from_watchlist(ticker, ...)`: quita un ticker (idempotente),
  devuelve la lista completa resultante.
- `list_watchlist(...)`: devuelve los tickers actuales, en orden de
  inserción.

Esta tarea solo define **cómo se invocan desde la CLI**, sin tocar
ninguna de las tres funciones ni su contrato.

## Decisión: subcomando anidado `watchlist <acción>`, no tres subcomandos planos

A diferencia de `investigate`/`compare`/`history`/`detail` (cada uno un
verbo independiente en el nivel superior de subcomandos), los tres
comandos de esta tarea comparten el mismo sustantivo (`watchlist`) y son,
en esencia, operaciones CRUD sobre un mismo recurso local. Se elige un
**subcomando de dos niveles**, siguiendo un patrón ya común en
herramientas CLI (ej. `git remote add|remove|list`):

```bash
python -m investmentops watchlist add TICKER
python -m investmentops watchlist remove TICKER
python -m investmentops watchlist list
```

Motivos para anidar en vez de usar tres verbos planos
(`watchlist-add`/`watchlist-remove`/`watchlist-list`):

- **Agrupa un recurso relacionado bajo un mismo nombre**, dejando claro
  que las tres operaciones actúan sobre la misma lista local, en vez de
  ensuciar el nivel superior de subcomandos con tres entradas que solo
  se entienden correctamente si se leen juntas.
- **DTiene margen natural de extensión**: `ROADMAP.md`/`TASKS.md` ya
  anticipan un cuarto comando en esta misma fase ("re-investigar toda la
  watchlist de una sola vez", tarea separada de esta sección), que
  encaja de forma natural como una acción más bajo el mismo
  `watchlist <acción>` (ej. `watchlist run`), en vez de un quinto verbo
  plano sin relación aparente con los otros tres a simple vista.
- **No rompe la estructura ya fijada en `CLI.md`.** El parser raíz sigue
  usando `add_subparsers(dest="command", required=True)`
  (`investigate`/`compare`/`history`/`detail`/`watchlist`); `watchlist`
  es, a su vez, un subparser con sus propios `add_subparsers(dest=
  "watchlist_action", required=True)` para `add`/`remove`/`list`. Es una
  extensión de la misma herramienta (`argparse` con subparsers
  anidados), no un mecanismo nuevo.

## Sintaxis de cada acción

### `watchlist add TICKER`

```bash
python -m investmentops watchlist add AAPL
```

- **Argumento posicional obligatorio: `TICKER`** (un único ticker, no
  variádico). Reutiliza la misma validación ya usada por
  `investigate`/`detail` (`_validate_ticker`: no vacío, no solo
  espacios), sin normalizar a mayúsculas en esta capa (esa
  normalización ya ocurre dentro de `add_to_watchlist`).
- Agregar un ticker ya presente no es un error (`add_to_watchlist` ya es
  idempotente): la CLI no necesita ninguna lógica adicional para ese
  caso, solo mostrar el resultado (tarea de implementación siguiente).

### `watchlist remove TICKER`

```bash
python -m investmentops watchlist remove AAPL
```

- Misma sintaxis que `add`: un único `TICKER` obligatorio, misma
  validación. Quitar un ticker ausente no es un error
  (`remove_from_watchlist` ya es idempotente).

### `watchlist list`

```bash
python -m investmentops watchlist list
```

- **Sin argumentos posicionales ni flags.** Igual criterio que
  `history` (`HISTORY_CLI.md`): listar no necesita identificar ningún
  ticker concreto, `list_watchlist` ya devuelve todos los tickers
  actuales por su cuenta.

## Sin flags adicionales en esta tarea

Ninguna de las tres acciones introduce flags (`--config`, formatos de
salida, etc.), mismo criterio ya aplicado en `CLI.md`/`COMPARE_CLI.md`/
`HISTORY_CLI.md`/`DETAIL_CLI.md`: la configuración se resuelve
automáticamente por convención, y no hay hoy un caso de uso concreto que
justifique una opción adicional.

## Manejo de mensajes en consola (alcance de las tareas de implementación siguientes)

Esta tarea no define el formato exacto de impresión en consola de cada
acción. Queda anotado aquí, a modo de expectativa mínima para las tareas
siguientes ("Implementar el comando para agregar/quitar/listar..."):

- `add`/`remove` deben confirmar el resultado mostrando la lista
  completa ya actualizada (el mismo valor que ya devuelven
  `add_to_watchlist`/`remove_from_watchlist`), no solo un mensaje de
  "listo" sin contexto.
- `list` debe indicar explícitamente si la watchlist está vacía, en vez
  de imprimir una salida vacía sin explicación (mismo criterio ya usado
  por `format_research_history` para "No hay investigaciones previas
  guardadas.").

## Fuera de alcance de esta tarea

- Implementar el parseo real con `argparse` de `watchlist add`/
  `remove`/`list` (tareas siguientes, una por acción, ver TASKS.md).
- Conectar cada acción con `add_to_watchlist`/`remove_from_watchlist`/
  `list_watchlist(...)` y decidir el formato exacto de impresión en
  consola (mismas tareas siguientes, ver expectativa mínima arriba).
- La sintaxis y la implementación del comando para re-investigar toda la
  watchlist de una sola vez: tareas separadas y posteriores de esta
  misma sección ("Definir la sintaxis del comando para re-investigar
  todas las empresas de la watchlist de una sola vez" /
  "Implementar ese comando...").