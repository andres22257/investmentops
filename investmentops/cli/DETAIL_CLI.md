# investmentops/cli/DETAIL_CLI.md
# Sintaxis del comando de detalle de una investigación anterior (Fase 7)

Cubre la tarea "Definir la sintaxis del nuevo comando para ver el
detalle de una investigación anterior específica" (TASKS.md, Fase 7,
"CLI").

Esta tarea es de **diseño/documentación**, no de código: decide la
sintaxis del nuevo subcomando antes de implementar su parseo y conexión
reales (próxima tarea, "Implementar el comando de detalle, reutilizando
los generadores de reporte existentes si aplica"). No se toca
`investmentops/cli/__init__.py` ni `investmentops/__main__.py` en esta
tarea.

## Punto de entrada

Mismo punto de entrada ya fijado en `investmentops/cli/CLI.md` y
reutilizado por `COMPARE_CLI.md`/`HISTORY_CLI.md`:

```bash
python -m investmentops <subcomando> [argumentos]
```

## Contexto: qué ya existe para soportar este comando

`investmentops.data_layer.history.get_research_detail` (Fase 7, "Capa
de datos", ya implementada — ver PROGRESS.md) ya recibe un `ticker` y
devuelve un `ResearchDetail` (los datos normalizados ya cacheados:
`financial_statement`, `market_data`, `financial_statement_series`,
`news`, `comparables`, cada uno `None` si nunca se cacheó), o `None` si
el ticker no tiene ningún archivo de caché reconocido — sin disparar
ninguna consulta nueva a un proveedor externo. Esta tarea solo define
**cómo se invoca desde la CLI**, sin tocar esa función ni su contrato.

## Decisión: subcomando `detail`, coherente con la estructura de subcomandos ya fijada

`investmentops/cli/CLI.md` (Fase 1) ya fijó una estructura de
**subcomandos** (`argparse` con `add_subparsers`), reutilizada sin
cambios por `compare` (Fase 5) y `history` (Fase 7). Esta tarea agrega
un **cuarto** subparser, `detail`, junto a los ya existentes
`investigate`/`compare`/`history`, sin modificar ninguno de los tres.

- **Nombre del subcomando:** `detail` (en inglés, mismo criterio ya
  aplicado a `investigate`/`compare`/`history`).
- Reutiliza el mismo `ArgumentParser` raíz (`build_parser`,
  `investmentops/cli/__init__.py`) y el mismo mecanismo de
  `add_subparsers(dest="command", required=True)` ya usado por los
  otros tres subcomandos.

## Sintaxis del subcomando `detail`

```bash
python -m investmentops detail TICKER
```

- **Argumento posicional obligatorio: `TICKER`** (un único ticker, no
  variádico como en `compare`). A diferencia de `history` (que lista
  *todas* las empresas), el detalle es intrínsecamente específico de
  **una** empresa concreta — el mismo criterio de "un ticker" ya usado
  por `investigate TICKER` (Fase 1), reutilizando la misma validación
  (`_validate_ticker`: no vacío, no solo espacios), sin normalizar a
  mayúsculas en esta capa (esa normalización ya ocurre dentro de
  `get_research_detail`).
- **Sin flags en esta tarea.** En particular, no se introduce todavía
  ningún flag de formato de salida (`--format`) para reutilizar los
  generadores de reporte existentes (`render_markdown`/`render_html`):
  esa decisión — si el detalle se muestra como texto plano en consola,
  o si además puede volcarse a un reporte Markdown/HTML reutilizando
  `investmentops.reports` — es explícitamente el contenido de la tarea
  siguiente ("Implementar el comando de detalle, reutilizando los
  generadores de reporte existentes **si aplica**"), no de esta tarea
  de sintaxis. No se anticipa aquí para no prejuzgar esa decisión.
- **Sin `--config`**, mismo criterio ya aplicado a los demás
  subcomandos: la configuración se resuelve automáticamente por
  convención (`config.local.toml` en la raíz del proyecto).

### Ejemplo de invocación

```bash
python -m investmentops detail AAPL
python -m investmentops detail ecopetrol.cl
```

## Distinción frente a `history`

- `history` (sin argumentos): lista **todas** las empresas con algo
  cacheado, mostrando solo un resumen por empresa (ticker, fecha más
  reciente, tipos de datos disponibles ya obtenidos).
- `detail TICKER` (esta tarea): muestra el **contenido completo** ya
  cacheado para **una** empresa concreta (las cifras normalizadas de
  cada sección presente, no solo qué tipos de datos existen), sin
  volver a consultar ningún proveedor externo.

Esta distinción ya estaba anticipada en `HISTORY_MODEL.md` ("recuperar
el detalle completo de una investigación anterior sin tener que volver
a ejecutarla es la tarea separada y posterior de esta misma sección") y
en el propio docstring de `get_research_detail`.

## Manejo de "ticker sin histórico" (alcance de la tarea de implementación siguiente)

Esta tarea no define el mensaje exacto que debe mostrarse cuando
`get_research_detail(ticker, ...)` devuelve `None` (ticker sin ningún
archivo de caché reconocido). Queda anotado aquí, a modo de expectativa
mínima para la tarea siguiente, que ese caso debe indicarse
explícitamente en consola (mismo criterio ya usado por
`format_research_history` para "No hay investigaciones previas
guardadas."), en vez de imprimir una salida vacía sin explicación.

## Fuera de alcance de esta tarea

- Implementar el parseo real con `argparse` del subcomando `detail`
  (tarea siguiente, "Implementar el comando de detalle...").
- Conectar el comando con `get_research_detail(...)` y decidir el
  formato exacto de impresión en consola, incluyendo si reutiliza los
  generadores de reporte existentes (misma tarea siguiente, ver
  arriba: "si aplica" queda deliberadamente abierto a esa decisión).
- El mensaje exacto para "ticker sin histórico": ver arriba, expectativa
  mínima anotada, decisión final en la tarea siguiente.
- Cualquier flag adicional (`--format` u otro): sin caso de uso que lo
  justifique en esta tarea de sintaxis (ver arriba).