# investmentops/cli/__init__.py
"""Capa CLI (punto de entrada).

Responsabilidad (ver ARCHITECTURE.md, componente 1):
- Parsear comandos y argumentos del usuario (ej. investigar una empresa por
  ticker, elegir formato de salida, comparar dos o más empresas, listar
  investigaciones anteriores, ver el detalle de una investigación previa).
- Validar argumentos básicos (ticker, formato, rango de fechas).
- Invocar al orquestador (investmentops.core) y mostrar progreso/errores.
- No contiene lógica financiera ni de formateo de reportes; todo eso se
  delega a las capas correspondientes.

Cubre nueve tareas:

Fase 1, "CLI" (TASKS.md):
- "Implementar el parseo del argumento ticker." (`build_parser`,
  `parse_args`), siguiendo la sintaxis ya decidida y documentada en
  `investmentops/cli/CLI.md`: un único subcomando, `investigate`, con un
  argumento posicional obligatorio `TICKER`.
- "Implementar la validación básica del ticker (no vacío, formato
  esperado)." (`_validate_ticker`).
- "Conectar el comando con el orquestador." (`dispatch`).
- "Implementar la impresión en consola del resultado (texto simple, sin
  formato de reporte todavía)." (`format_research_result`).

Fase 2, "Orquestador y CLI" (TASKS.md):
- "Añadir al comando CLI la opción de formato de salida (markdown, html,
  o ambos)." — flag `--format` sobre el subcomando `investigate`
  (`build_parser`), consumido por `dispatch` para generar los reportes
  solicitados vía `investmentops.core.orchestrator.investigate_and_generate_reports`.

Fase 5, "Orquestador y CLI" (TASKS.md):
- "Implementar el parseo de argumentos del comando de comparación (lista
  de tickers)." — nuevo subcomando `compare`, sobre la sintaxis ya fijada
  en `investmentops/cli/COMPARE_CLI.md`.
- "Conectar el comando CLI de comparación con esa función del
  orquestador." — `dispatch` reconoce `args.command == "compare"`,
  invocando `investmentops.core.orchestrator.compare(args.tickers,
  config=config, provider=provider)` y devolviendo el `ComparisonResult`
  obtenido, sin modificar el comportamiento ya existente para
  `"investigate"`.

Fase 7, "CLI" (TASKS.md):
- "Definir la sintaxis del nuevo comando para listar investigaciones
  anteriores." — decisión ya documentada en
  `investmentops/cli/HISTORY_CLI.md`: nuevo subcomando `history`, sin
  argumentos ni flags.
- "Implementar el comando de listado (empresa, fecha de la última
  investigación)." — `build_parser` agrega el tercer subparser,
  `history`, sin ningún argumento; `dispatch` reconoce
  `args.command == "history"`, invocando
  `investmentops.data_layer.history.list_research_history(config=config)`
  (ya implementada en Fase 7, "Capa de datos") y devolviendo la lista de
  `ResearchHistoryEntry` obtenida tal cual, sin transformarla. Se agrega
  `format_research_history`, que traduce esa lista a texto simple para
  consola (ticker + fecha de la última investigación + tipos de datos
  disponibles), indicando explícitamente si no hay ninguna investigación
  previa guardada, mismo criterio ya usado por `format_research_result`
  para "No se completó ningún análisis.".
- "Definir la sintaxis del nuevo comando para ver el detalle de una
  investigación anterior específica." — decisión ya documentada en
  `investmentops/cli/DETAIL_CLI.md`: nuevo subcomando `detail TICKER`.
- "Implementar el comando de detalle, reutilizando los generadores de
  reporte existentes si aplica." (esta tarea) — `build_parser` agrega el
  cuarto subparser, `detail`, con un único argumento posicional `ticker`
  (validado con `_validate_ticker`, reutilizada sin cambios); `dispatch`
  reconoce `args.command == "detail"`, invocando
  `investmentops.data_layer.history.get_research_detail(args.ticker,
  config=config)` (ya implementada en Fase 7, "Capa de datos") y
  devolviendo el `ResearchDetail | None` obtenido tal cual. Se agrega
  `format_research_detail`, que traduce ese resultado a texto simple para
  consola. **No reutiliza `render_markdown`/`render_html`** (ver
  justificación en el docstring de esa función): `ResearchDetail` es una
  forma de dato distinta de `ResearchResult` (datos normalizados de
  entrada, sin hallazgos de IA ni `AnalysisProvenance`), por lo que
  forzarlo a través de esos generadores exigiría inventar una procedencia
  de IA inexistente — mismo principio de "no inventar un dato que no
  existe" ya aplicado repetidamente en el proyecto.

python -m investmentops investigate TICKER
python -m investmentops investigate TICKER --format markdown
python -m investmentops investigate TICKER --format html
python -m investmentops investigate TICKER --format both
python -m investmentops compare TICKER1 TICKER2 [TICKER3 ...]
python -m investmentops history
python -m investmentops detail TICKER
## Parseo (`build_parser`/`parse_args`)

Construye el `ArgumentParser` (con `add_subparsers`, tal como fija
`CLI.md`) y expone una función que, dada una lista de argumentos,
devuelve el resultado ya parseado.

- **No normaliza** el ticker (ej. a mayúsculas): esa normalización ya
  ocurre más abajo en el pipeline (ver
  `investmentops.data_providers.fundamentals.FMPFundamentalsProvider.fetch`
  y `investmentops.core.orchestrator.assemble_research_result`), conforme
  a `CLI.md`: "no es responsabilidad de la capa CLI". Mismo criterio
  aplicado a los tickers de `compare` (ver `COMPARE_CLI.md`, "Sin
  normalización ni deduplicación de tickers en esta capa") y al ticker de
  `detail` (ver `DETAIL_CLI.md`: "sin normalizar a mayúsculas en esta
  capa... esa normalización ya ocurre dentro de `get_research_detail`").
- **`--format`** es un flag opcional del subcomando `investigate`, con
  `choices` restringidos a `"markdown"`, `"html"` y `"both"` (validados
  nativamente por `argparse`: un valor fuera de esa lista termina el
  proceso con `SystemExit`, mismo mecanismo ya usado para el resto de
  errores de parseo de esta CLI). Su valor por defecto es `None`
  (ausente): si el usuario no pide un formato, `args.format` es `None`
  y `dispatch` se comporta exactamente igual que en la Fase 1 (sin
  generar ningún archivo de reporte).
- **`compare`** es un segundo subcomando, agregado junto a
  `investigate` sin modificar su sintaxis ni su comportamiento (ver
  `COMPARE_CLI.md`, "Decisión: subcomando `compare`..."). Su único
  argumento posicional, `tickers`, es **variádico** (`nargs="+"`, cada
  elemento validado individualmente con `_validate_ticker`, mismo
  criterio ya usado por `investigate`) y exige un **mínimo de dos**
  tickers mediante `_MinimumTwoTickersAction` (ver más abajo). Sin flags
  adicionales todavía (ej. `--format`): su necesidad se decidirá, si
  aplica, en la sección "Reportes" de esta misma fase (ver
  `COMPARE_CLI.md`, "Sin flags adicionales en esta tarea").
- **`history`** (ver `investmentops/cli/HISTORY_CLI.md`) es
  un tercer subcomando, sin ningún argumento posicional ni flag: listar
  el histórico no necesita identificar ninguna empresa concreta, ya que
  `list_research_history` recorre todo el directorio de caché por su
  cuenta.
- **`detail`** (esta tarea, ver `investmentops/cli/DETAIL_CLI.md`) es un
  cuarto subcomando, con un único argumento posicional obligatorio
  `ticker` (validado con `_validate_ticker`, mismo criterio ya usado por
  `investigate`). A diferencia de `history` (que lista todas las
  empresas), muestra el contenido completo ya cacheado para una única
  empresa concreta. Sin flags en esta tarea (ver `DETAIL_CLI.md`, "Sin
  flags en esta tarea").

## Validación básica (`_validate_ticker`)

Se implementa como una función `type=` de `argparse`, el mismo mecanismo
nativo que ya usa `argparse` para exigir que un argumento posicional esté
*presente*: si `_validate_ticker` levanta `argparse.ArgumentTypeError`,
`argparse` lo traduce automáticamente a un mensaje de error en `stderr` y
un `SystemExit`, igual comportamiento que ya tienen los demás errores de
parseo de esta CLI. Se reutiliza sin cambios como `type=` de cada
elemento de `tickers` en `compare` y como `type=` del argumento `ticker`
en `detail` (`nargs="+"` aplica `type=` a cada valor individual antes de
agruparlos en la lista, para `compare`).

"Formato esperado", en el alcance de esta tarea, es deliberadamente
mínimo: no vacío y no compuesto solo de espacios en blanco. No se aplica
ninguna expresión regular ni se restringe la forma del ticker (longitud,
mayúsculas, símbolos permitidos): el modelo de dominio `Company` (ver
`investmentops/data_layer/domain.py`) ya documenta que no impone un
formato fijo de ticker (soporta, por ejemplo, tickers con puntos del
mercado colombiano como `"ECOPETROL.CL"`).

## Mínimo de dos tickers en `compare` (`_MinimumTwoTickersAction`)

`argparse` no ofrece nativamente un mecanismo para exigir un mínimo de
elementos en un argumento `nargs="+"` (que ya garantiza "uno o más", no
"dos o más"). Se implementa como una `argparse.Action` propia:
`_MinimumTwoTickersAction.__call__` recibe la lista ya parseada y
validada individualmente (`_validate_ticker` ya corrió sobre cada
elemento antes de llegar aquí), y si tiene menos de dos elementos, llama
a `parser.error(...)` — el mismo método interno que usa `argparse` para
señalar cualquier otro error de parseo (imprime el mensaje de uso +
error en `stderr` y termina el proceso con `SystemExit`, código 2). Si
el mínimo se cumple, simplemente asigna la lista al namespace
(`setattr(namespace, self.dest, values)`), comportamiento equivalente al
de `argparse._StoreAction` por defecto.

## Conexión de `compare` con el orquestador (`dispatch`)

`dispatch` reconoce `args.command == "compare"`: invoca
`investmentops.core.orchestrator.compare(args.tickers, config=config,
provider=provider)` (ya implementada) y devuelve el `ComparisonResult`
obtenido tal cual, sin transformarlo. Sigue exactamente el mismo criterio
ya usado para `"investigate"`: `provider`/`config` son los mismos
parámetros ya aceptados por `dispatch`, propagados sin cambios.

## Conexión de `history` con la capa de datos (`dispatch`)

`dispatch` reconoce `args.command == "history"`: invoca
`investmentops.data_layer.history.list_research_history(config=config)`
(ya implementada en Fase 7, "Capa de datos") y devuelve la lista de
`ResearchHistoryEntry` obtenida tal cual, sin transformarla ni ordenarla
de nuevo (`list_research_history` ya devuelve las entradas ordenadas
alfabéticamente por ticker). No recibe ni usa `provider`: listar el
histórico no consulta ningún proveedor de datos externo, solo lee lo ya
persistido en la caché local.

## Formateo en consola del histórico (`format_research_history`)

Mismo criterio ya usado por `format_research_result`: una función pura
que traduce el resultado ya obtenido (aquí, `list[ResearchHistoryEntry]`)
a texto plano para consola, sin imprimir nada por sí misma. Por cada
entrada, muestra el ticker, la fecha de la última investigación
(`last_updated`, ISO 8601) y los tipos de datos disponibles
(`available_data`, ya como etiquetas legibles). Si la lista está vacía,
indica explícitamente que no hay ninguna investigación previa guardada,
en vez de imprimir una salida vacía sin explicación (mismo criterio ya
usado por `format_research_result` para "No se completó ningún
análisis.").

## Conexión de `detail` con la capa de datos (`dispatch`, esta tarea)

`dispatch` ahora también reconoce `args.command == "detail"`: invoca
`investmentops.data_layer.history.get_research_detail(args.ticker,
config=config)` (ya implementada en Fase 7, "Capa de datos") y devuelve
el `ResearchDetail | None` obtenido tal cual, sin transformarlo. No usa
`provider`: consultar el detalle ya cacheado no dispara ninguna consulta
nueva a un proveedor de datos externo (mismo criterio ya aplicado a
`"history"`).

## Formateo en consola del detalle (`format_research_detail`, esta tarea)

A diferencia de `format_research_result`/`format_research_history`, esta
función **no reutiliza los generadores de reporte existentes**
(`render_markdown`/`render_html`, `investmentops.reports`): esos
generadores consumen un `ResearchResult` (con `AnalysisResult` —
hallazgos ya interpretados por IA, métricas de soporte, limitaciones,
`AnalysisProvenance`), mientras que `get_research_detail` devuelve un
`ResearchDetail` — los datos **normalizados de entrada** ya cacheados
(`FinancialStatement`, `MarketData`, `FinancialStatementSeries`, lista de
`News`, `Comparables`), sin ningún hallazgo de IA (ver
`investmentops/data_layer/history.py`, "Limitación importante: la caché
no guarda resultados de análisis"). Forzar `ResearchDetail` a través de
esos generadores exigiría inventar una `AnalysisProvenance`/
`AnalysisResult` ficticios donde no los hay — el mismo principio de "no
inventar un dato que no existe" ya aplicado repetidamente en el proyecto
(`FINANCIAL_HEALTH_METRICS.md`, `VALUATION_METRICS.md`,
`NEWS_RELEVANCE.md`).

En su lugar, `format_research_detail(ticker, detail)` es una función pura
de texto plano, mismo criterio que `format_research_history`: recorre
cada una de las cinco secciones posibles de `ResearchDetail`, mostrando
sus campos si la sección está presente (`is not None`), y omitiendo por
completo las secciones ausentes (nunca inventando un valor). Si
`detail` es `None` (el ticker no tiene ningún archivo de caché
reconocido), lo indica explícitamente en vez de imprimir una salida
vacía sin explicación (mismo criterio ya usado por
`format_research_history` para "No hay investigaciones previas
guardadas.", conforme a la expectativa mínima ya anotada en
`DETAIL_CLI.md`).

## Fuera de alcance de esta tarea (ver TASKS.md, "CLI")

- Cualquier flag adicional para `detail` (ej. `--format` para reutilizar
  los generadores de reporte): descartado explícitamente en
  `DETAIL_CLI.md` y confirmado en esta tarea — `ResearchDetail` no es la
  forma de dato que esos generadores consumen.
- La impresión en consola del resultado comparativo (`ComparisonResult`)
  y el manejo de errores específicos de `compare`: no desglosadas
  todavía como tareas explícitas en `TASKS.md` para esa sección.
- Cualquier sección de reporte de comparación (Markdown/HTML): tareas
  separadas y posteriores en la sección "Reportes" de la Fase 5.
- Los subcomandos de fases posteriores (watchlist, ver `ROADMAP.md`,
  Fase 8): no se anticipan aquí.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Sequence

from investmentops.core.orchestrator import (
    ComparisonResult,
    compare,
    investigate,
    investigate_and_generate_reports,
)
from investmentops.core.research_result import ResearchResult
from investmentops.data_layer.history import (
    ResearchDetail,
    ResearchHistoryEntry,
    get_research_detail,
    list_research_history,
)
from investmentops.data_providers.contracts import DataProvider

#: Nombre del programa mostrado en la ayuda de la CLI (`--help`), consistente
#: con la forma de invocación ya fijada en `investmentops/cli/CLI.md`:
#: `python -m investmentops <subcomando> [argumentos]`.
PROG_NAME = "investmentops"

#: Mapeo del valor recibido en `--format` (tal como lo restringe
#: `choices` en `build_parser`) a los formatos concretos que debe generar
#: `investmentops.core.orchestrator.generate_reports`/
#: `investigate_and_generate_reports` (parámetro `formats`, ver ese
#: módulo). `"both"` no es un formato de reporte en sí mismo — es un
#: alias de conveniencia de la CLI para "ambos formatos existentes" — por
#: lo que este mapeo, y no `ALL_REPORT_FORMATS` directamente, es lo que
#: traduce el vocabulario de la CLI al vocabulario del orquestador.
_FORMAT_TO_REPORT_FORMATS: dict[str, tuple[str, ...]] = {
    "markdown": ("markdown",),
    "html": ("html",),
    "both": ("markdown", "html"),
}

#: Número mínimo de tickers exigido por el subcomando `compare` (ver
#: `investmentops/cli/COMPARE_CLI.md`: "una comparación requiere al
#: menos dos empresas").
_MIN_COMPARE_TICKERS = 2

#: Etiquetas legibles de las secciones de `ResearchDetail`, en el orden en
#: que se muestran (mismo orden en que `HISTORY_MODEL.md`/`CACHE.md` las
#: enumeran: fundamentales, mercado, serie histórica, noticias,
#: comparables). Usadas por `format_research_detail`.
_DETAIL_SECTION_TITLES: dict[str, str] = {
    "financial_statement": "Estados financieros normalizados",
    "market_data": "Datos de mercado",
    "financial_statement_series": "Serie histórica",
    "news": "Noticias",
    "comparables": "Comparables",
}


def _validate_ticker(value: str) -> str:
    """Valida que el ticker recibido no esté vacío ni sea solo espacios.

    Usada como `type=` del argumento posicional `ticker` en
    `build_parser` (subcomandos `investigate` y `detail`) y de cada
    elemento de `tickers` en el subcomando `compare`. `argparse` invoca
    esta función con el valor crudo recibido en la línea de comandos; si
    levanta `argparse.ArgumentTypeError`, `argparse` lo traduce
    automáticamente a un mensaje de error en `stderr` y termina el
    proceso con `SystemExit`, el mismo mecanismo ya usado para el resto
    de errores de parseo de esta CLI (ver docstring del módulo).

    Parameters
    ----------
    value:
        El valor crudo del argumento tal como lo recibió `argparse`, sin
        procesar.

    Returns
    -------
    str
        El mismo `value` recibido, sin modificar (ni recortar espacios
        externos ni normalizar a mayúsculas: ver "Validación básica" en
        el docstring del módulo).

    Raises
    ------
    argparse.ArgumentTypeError
        Si `value` está vacío o contiene solo espacios en blanco.
    """
    if not value or not value.strip():
        raise argparse.ArgumentTypeError(
            "el ticker no puede estar vacío ni contener solo espacios."
        )
    return value


class _MinimumTwoTickersAction(argparse.Action):
    """Exige un mínimo de dos tickers para el argumento `tickers` de `compare`.

    `nargs="+"` ya garantiza "uno o más" elementos, pero
    `investmentops/cli/COMPARE_CLI.md` exige explícitamente un mínimo de
    **dos** (una comparación requiere al menos dos empresas; un único
    ticker ya está cubierto por `investigate`). `argparse` no ofrece un
    mecanismo nativo para ese mínimo, por lo que se implementa como una
    `Action` propia: si `values` (ya validados individualmente por
    `_validate_ticker`, que corre antes vía `type=`) tiene menos de
    `_MIN_COMPARE_TICKERS` elementos, se levanta el mismo error que
    `argparse` usaría para cualquier otro problema de parseo
    (`parser.error(...)`: mensaje de uso + error en `stderr`, y
    `SystemExit` con código 2), sin introducir un mecanismo de error
    distinto al ya usado por el resto de esta CLI.
    """

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        if len(values) < _MIN_COMPARE_TICKERS:
            parser.error(
                "compare requiere al menos "
                f"{_MIN_COMPARE_TICKERS} tickers (se recibió "
                f"{len(values)})."
            )
        setattr(namespace, self.dest, values)


def build_parser() -> argparse.ArgumentParser:
    """Construye el `ArgumentParser` de la CLI, con sus subcomandos.

    Implementa la estructura de subcomandos (`argparse` con
    `add_subparsers`) ya decidida en `investmentops/cli/CLI.md`. Expone
    cuatro subcomandos:

    - `investigate`: un argumento posicional obligatorio `ticker`
      (validado mediante `_validate_ticker`: no vacío, no solo espacios)
      y un flag opcional `--format` (valores admitidos: `markdown`,
      `html`, `both`; por defecto ausente, sin generar ningún reporte).
    - `compare` (ver `investmentops/cli/COMPARE_CLI.md`): un
      argumento posicional variádico `tickers` (`nargs="+"`, cada
      elemento validado con `_validate_ticker`), con un mínimo de dos
      elementos exigido por `_MinimumTwoTickersAction`. Sin flags
      adicionales todavía.
    - `history` (ver `investmentops/cli/HISTORY_CLI.md`): sin ningún
      argumento posicional ni flag. Lista todas las investigaciones
      previas guardadas en caché/histórico.
    - `detail` (ver `investmentops/cli/DETAIL_CLI.md`, esta tarea): un
      argumento posicional obligatorio `ticker` (mismo validador que
      `investigate`), sin ningún flag adicional. Muestra el detalle
      completo ya cacheado para una única empresa.

    Subcomandos futuros (watchlist) se añadirán aquí como subparsers
    adicionales, sin modificar los existentes, cuando les corresponda su
    propia tarea (ver `CLI.md`, "Decisión: subcomandos").

    Returns
    -------
    argparse.ArgumentParser
        El parser completo, listo para invocar `.parse_args(...)`.
    """
    parser = argparse.ArgumentParser(
        prog=PROG_NAME,
        description=(
            "InvestmentOps - herramienta CLI local de apoyo a la "
            "investigación previa a una decisión de inversión."
        ),
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    investigate_parser = subparsers.add_parser(
        "investigate",
        help="Investiga una empresa a partir de su ticker.",
    )
    investigate_parser.add_argument(
        "ticker",
        type=_validate_ticker,
        help="Ticker de la empresa a investigar (ej. AAPL, ECOPETROL.CL).",
    )
    investigate_parser.add_argument(
        "--format",
        choices=sorted(_FORMAT_TO_REPORT_FORMATS),
        default=None,
        help=(
            "Genera y guarda en disco el reporte de la investigación en "
            "el formato indicado ('markdown', 'html', o 'both' para "
            "ambos), además de la salida en consola. Si se omite, no se "
            "genera ningún archivo de reporte."
        ),
    )

    compare_parser = subparsers.add_parser(
        "compare",
        help="Compara dos o más empresas a partir de sus tickers.",
    )
    compare_parser.add_argument(
        "tickers",
        nargs="+",
        type=_validate_ticker,
        action=_MinimumTwoTickersAction,
        help=(
            "Tickers de las empresas a comparar, mínimo dos (ej. AAPL "
            "MSFT GOOGL)."
        ),
    )

    subparsers.add_parser(
        "history",
        help="Lista las investigaciones previas guardadas en caché/histórico.",
    )

    detail_parser = subparsers.add_parser(
        "detail",
        help=(
            "Muestra el detalle completo ya cacheado de una investigación "
            "anterior para una empresa concreta."
        ),
    )
    detail_parser.add_argument(
        "ticker",
        type=_validate_ticker,
        help=(
            "Ticker de la empresa cuyo detalle ya cacheado se desea "
            "consultar (ej. AAPL)."
        ),
    )

    return parser


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parsea los argumentos de la CLI y devuelve el resultado.

    Parameters
    ----------
    argv:
        Lista de argumentos a parsear (sin el nombre del programa), tal
        como los recibiría `sys.argv[1:]`. Si no se indica, `argparse`
        toma `sys.argv[1:]` por defecto (comportamiento estándar).

    Returns
    -------
    argparse.Namespace
        El resultado del parseo. Para el subcomando `investigate`, expone
        `command == "investigate"`, `ticker` (el valor tal cual se
        recibió, ya validado como no vacío/no solo espacios por
        `_validate_ticker`, pero sin normalizar, ver docstring del
        módulo) y `format` (`"markdown"`, `"html"`, `"both"`, o `None`
        si no se indicó `--format`). Para el subcomando `compare`, expone
        `command == "compare"` y `tickers` (la lista de valores tal cual
        se recibieron, cada uno ya validado individualmente, sin
        normalizar; ya garantizada con al menos dos elementos). Para el
        subcomando `history`, expone únicamente `command == "history"`
        (sin ningún otro atributo adicional). Para el subcomando
        `detail`, expone `command == "detail"` y `ticker` (mismo criterio
        que `investigate`: valor tal cual se recibió, sin normalizar).

    Raises
    ------
    SystemExit
        Comportamiento estándar de `argparse` si falta el subcomando, si
        falta el argumento posicional `ticker` (`investigate`/`detail`) o
        `tickers` (`compare`), si algún ticker está vacío o es solo
        espacios (ver `_validate_ticker`), si `compare` recibe menos de
        dos tickers (ver `_MinimumTwoTickersAction`), si `--format`
        recibe un valor fuera de `{"markdown", "html", "both"}`, o si se
        pasa `--help`/`-h` (imprime ayuda/error y termina el proceso).
        Este módulo no atrapa ni traduce esa excepción: es el mecanismo
        de error nativo de `argparse`, consistente con una CLI estándar.
    """
    parser = build_parser()
    return parser.parse_args(argv)


def dispatch(
    args: argparse.Namespace,
    *,
    config: dict[str, Any] | None = None,
    provider: DataProvider | None = None,
    output_dir: str | Path | None = None,
) -> (
    ResearchResult
    | tuple[ResearchResult, list[Path]]
    | ComparisonResult
    | list[ResearchHistoryEntry]
    | ResearchDetail
    | None
):
    """Conecta el comando ya parseado con el orquestador/capa de datos.

    Traduce el `argparse.Namespace` producido por `parse_args` en una
    llamada real al orquestador (`investmentops.core.orchestrator`) o,
    para `history`/`detail`, a la capa de datos
    (`investmentops.data_layer.history`).

    - **`"investigate"`**: sin `--format`, invoca
      `investigate(args.ticker, config=config, provider=provider)` y
      devuelve el `ResearchResult` obtenido. Con `--format`, invoca en
      su lugar `investigate_and_generate_reports(...)`, devolviendo
      `tuple[ResearchResult, list[Path]]`.
    - **`"compare"`**: invoca
      `investmentops.core.orchestrator.compare(args.tickers,
      config=config, provider=provider)` y devuelve el `ComparisonResult`
      obtenido tal cual.
    - **`"history"`**: invoca
      `investmentops.data_layer.history.list_research_history(config=config)`
      y devuelve la lista de `ResearchHistoryEntry` obtenida tal cual,
      sin transformarla. No usa `provider`: listar el histórico no
      consulta ningún proveedor de datos externo.
    - **`"detail"`** (esta tarea): invoca
      `investmentops.data_layer.history.get_research_detail(args.ticker,
      config=config)` y devuelve el `ResearchDetail | None` obtenido tal
      cual. No usa `provider`: consultar el detalle ya cacheado no
      dispara ninguna consulta a un proveedor de datos externo (mismo
      criterio ya aplicado a `"history"`).

    Parameters
    ----------
    args:
        El `argparse.Namespace` ya parseado y validado (ver
        `parse_args`).
    config:
        Configuración ya cargada, propagada tal cual a
        `investigate(...)`/`investigate_and_generate_reports(...)`/
        `compare(...)`/`list_research_history(...)`/
        `get_research_detail(...)`.
    provider:
        Proveedor de datos ya construido, propagado tal cual al
        orquestador (`"investigate"`/`"compare"`). No se usa para
        `"history"` ni `"detail"`.
    output_dir:
        Ruta al directorio donde guardar los reportes generados, si
        `args.format` no es `None` (solo aplica a `"investigate"`).

    Returns
    -------
    ResearchResult | tuple[ResearchResult, list[Path]] | ComparisonResult | list[ResearchHistoryEntry] | ResearchDetail | None
        Ver el detalle por comando arriba.

    Raises
    ------
    ValueError
        Si `args.command` no es `"investigate"`, `"compare"`,
        `"history"` ni `"detail"`.
    ReportError, ConfigError
        Ver `investmentops.core.orchestrator.generate_reports` (para
        `"investigate"` con `--format`) y
        `investmentops.data_layer.history.list_research_history`/
        `get_research_detail` (`ConfigError` si no se puede cargar
        `config.local.toml`).
    CacheError
        Ver `investmentops.data_layer.history.get_research_detail` (para
        `"detail"`): si el archivo de caché del ticker existe pero está
        corrupto o incompleto.
    """
    if args.command == "investigate":
        requested_format = getattr(args, "format", None)

        if requested_format is None:
            return investigate(args.ticker, config=config, provider=provider)

        return investigate_and_generate_reports(
            args.ticker,
            config=config,
            provider=provider,
            output_dir=output_dir,
            formats=_FORMAT_TO_REPORT_FORMATS[requested_format],
        )

    if args.command == "compare":
        return compare(args.tickers, config=config, provider=provider)

    if args.command == "history":
        return list_research_history(config=config)

    if args.command == "detail":
        return get_research_detail(args.ticker, config=config)

    raise ValueError(f"Comando desconocido: {args.command!r}")


def format_research_result(result: ResearchResult) -> str:
    """Formatea un `ResearchResult` como texto simple para consola.

    Cubre la tarea "Implementar la impresión en consola del resultado
    (texto simple, sin formato de reporte todavía)" (TASKS.md, Fase 1,
    "CLI"). Espera un `ResearchResult`, no la tupla que `dispatch` puede
    devolver cuando `args.format` no es `None`, ni el `ComparisonResult`
    que `dispatch` devuelve para `"compare"`, ni la lista de
    `ResearchHistoryEntry` que devuelve para `"history"`, ni el
    `ResearchDetail | None` que devuelve para `"detail"` (ver docstring
    de `dispatch`).

    Esta función solo produce el texto: no imprime nada por sí misma
    (`print(format_research_result(result))` es responsabilidad de quien
    la invoque, ver `investmentops/__main__.py`).

    Parameters
    ----------
    result:
        El `ResearchResult` a formatear.

    Returns
    -------
    str
        Texto plano, multilínea, listo para imprimirse en consola. Nunca
        está vacío: si no hay `analysis_results`, lo indica
        explícitamente; si no hay `failures`, simplemente omite esa
        sección (no imprime un encabezado vacío).
    """
    lines: list[str] = []

    lines.append(f"Investigación: {result.company.ticker}")
    lines.append(f"Generado: {result.generated_at.isoformat()}")
    lines.append("")

    if not result.analysis_results:
        lines.append("No se completó ningún análisis.")
    else:
        for analysis in result.analysis_results:
            lines.append(f"=== {analysis.analysis_id} ===")
            for finding in analysis.findings:
                lines.append(finding)
            lines.append("")

            lines.append("Métricas de soporte:")
            if analysis.supporting_metrics:
                for key, value in analysis.supporting_metrics.items():
                    lines.append(f"  - {key}: {value}")
            else:
                lines.append("  (ninguna)")

            if analysis.limitations:
                lines.append("Limitaciones:")
                for limitation in analysis.limitations:
                    lines.append(f"  - {limitation}")

            lines.append(
                f"(Proveedor de IA: {analysis.provenance.ai_provider}, "
                f"modelo: {analysis.provenance.ai_model})"
            )
            lines.append("")

    if result.failures:
        lines.append("=== Fallos parciales ===")
        for failure in result.failures:
            lines.append(
                f"  - [{failure.stage}] {failure.identifier}: {failure.reason}"
            )
        lines.append("")

    return "\n".join(lines).rstrip("\n")


def format_research_history(entries: Sequence[ResearchHistoryEntry]) -> str:
    """Formatea una lista de `ResearchHistoryEntry` como texto simple para consola.

    Cubre la tarea "Implementar el comando de listado (empresa, fecha de
    la última investigación)" (TASKS.md, Fase 7, "CLI"), sobre la
    expectativa mínima de salida ya fijada en
    `investmentops/cli/HISTORY_CLI.md`: mostrar, por cada entrada, al
    menos `ticker` y `last_updated`. Se agrega también `available_data`
    (ya como etiquetas legibles, ver
    `investmentops.data_layer.history.ResearchHistoryEntry`), sin costo
    adicional de diseño y coherente con lo que ya expone el modelo.

    Esta función solo produce el texto: no imprime nada por sí misma,
    mismo criterio ya usado por `format_research_result`.

    Parameters
    ----------
    entries:
        La lista de `ResearchHistoryEntry` a formatear (típicamente la
        salida de `investmentops.data_layer.history.list_research_history`),
        en el orden recibido (ya alfabético por ticker, ver esa función).

    Returns
    -------
    str
        Texto plano, multilínea, listo para imprimirse en consola. Nunca
        está vacío: si `entries` está vacía, lo indica explícitamente en
        vez de devolver una cadena vacía sin contexto (mismo criterio ya
        usado por `format_research_result` para "No se completó ningún
        análisis.").
    """
    if not entries:
        return "No hay investigaciones previas guardadas."

    lines: list[str] = []
    for entry in entries:
        lines.append(
            f"{entry.ticker} — última investigación: "
            f"{entry.last_updated.isoformat()}"
        )
        if entry.available_data:
            lines.append(f"  Datos disponibles: {', '.join(entry.available_data)}")

    return "\n".join(lines).rstrip("\n")


def format_research_detail(ticker: str, detail: ResearchDetail | None) -> str:
    """Formatea un `ResearchDetail` como texto simple para consola.

    Cubre la tarea "Implementar el comando de detalle, reutilizando los
    generadores de reporte existentes si aplica" (TASKS.md, Fase 7,
    "CLI"). Ver "Formateo en consola del detalle" en el docstring del
    módulo para la justificación completa de por qué **no** reutiliza
    `render_markdown`/`render_html`: `ResearchDetail` (datos normalizados
    de entrada ya cacheados) no es la forma de dato que esos generadores
    consumen (`ResearchResult`, con hallazgos de IA ya interpretados).

    Esta función solo produce el texto: no imprime nada por sí misma,
    mismo criterio ya usado por `format_research_result`/
    `format_research_history`.

    Parameters
    ----------
    ticker:
        El ticker tal como se recibió en la línea de comandos (sin
        normalizar), usado únicamente para el mensaje cuando `detail` es
        `None`. `detail.ticker` (ya normalizado a mayúsculas por
        `get_research_detail`) se usa para el encabezado cuando `detail`
        sí está presente.
    detail:
        El `ResearchDetail` ya obtenido (típicamente la salida de
        `investmentops.data_layer.history.get_research_detail`), o
        `None` si el ticker no tiene ningún archivo de caché reconocido.

    Returns
    -------
    str
        Texto plano, multilínea, listo para imprimirse en consola. Nunca
        está vacío: si `detail` es `None`, lo indica explícitamente
        (mismo criterio ya usado por `format_research_history` para "No
        hay investigaciones previas guardadas."). Cada sección ausente
        (`None` en el campo correspondiente de `ResearchDetail`) se omite
        por completo, sin inventar contenido.
    """
    if detail is None:
        return f"No hay ninguna investigación previa guardada para '{ticker}'."

    lines: list[str] = []
    lines.append(f"Detalle de investigación: {detail.ticker}")
    lines.append("")

    any_section_present = False

    if detail.financial_statement is not None:
        any_section_present = True
        fs = detail.financial_statement
        lines.append(f"{_DETAIL_SECTION_TITLES['financial_statement']}:")
        lines.append(f"  - revenue: {fs.revenue}")
        lines.append(f"  - net_income: {fs.net_income}")
        lines.append(f"  - debt: {fs.debt}")
        lines.append(f"  - source: {fs.source}")
        lines.append(f"  - period_end: {fs.period_end.isoformat()}")
        lines.append("")

    if detail.market_data is not None:
        any_section_present = True
        md = detail.market_data
        lines.append(f"{_DETAIL_SECTION_TITLES['market_data']}:")
        lines.append(f"  - price: {md.price}")
        lines.append(f"  - market_cap: {md.market_cap}")
        lines.append(f"  - multiples: {dict(md.multiples)}")
        lines.append(f"  - source: {md.source}")
        lines.append(f"  - as_of: {md.as_of.isoformat()}")
        lines.append("")

    if detail.financial_statement_series is not None:
        any_section_present = True
        series = detail.financial_statement_series
        lines.append(
            f"{_DETAIL_SECTION_TITLES['financial_statement_series']} "
            f"({len(series.statements)} periodo(s)):"
        )
        for statement in series.statements:
            lines.append(
                f"  - {statement.period_end.isoformat()}: "
                f"revenue={statement.revenue}, "
                f"net_income={statement.net_income}, debt={statement.debt}"
            )
        lines.append("")

    if detail.news is not None:
        any_section_present = True
        lines.append(f"{_DETAIL_SECTION_TITLES['news']}:")
        if detail.news:
            for item in detail.news:
                lines.append(
                    f"  - {item.published_at.isoformat()} [{item.source}] "
                    f"{item.title}"
                )
        else:
            lines.append("  (ninguna noticia reciente cacheada)")
        lines.append("")

    if detail.comparables is not None:
        any_section_present = True
        comparables = detail.comparables
        lines.append(f"{_DETAIL_SECTION_TITLES['comparables']}:")
        if comparables.peers:
            for peer in comparables.peers:
                lines.append(f"  - {peer.ticker}")
        else:
            lines.append("  (ningún par encontrado)")
        lines.append("")

    if not any_section_present:
        lines.append("No hay ninguna sección cacheada para este ticker.")

    return "\n".join(lines).rstrip("\n")