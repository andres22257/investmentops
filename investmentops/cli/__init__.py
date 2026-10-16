# investmentops/cli/__init__.py
"""Capa CLI (punto de entrada).

Responsabilidad (ver ARCHITECTURE.md, componente 1):
- Parsear comandos y argumentos del usuario (ej. investigar una empresa por
  ticker, elegir formato de salida, comparar dos o más empresas, listar
  investigaciones anteriores, ver el detalle de una investigación previa,
  administrar la watchlist local, re-investigar toda la watchlist).
- Validar argumentos básicos (ticker, formato, rango de fechas).
- Invocar al orquestador (investmentops.core) y mostrar progreso/errores.
- No contiene lógica financiera ni de formateo de reportes; todo eso se
  delega a las capas correspondientes.

Cubre trece tareas:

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
  o ambos)." — flag `--format` sobre el subcomando `investigate`.

Fase 5, "Orquestador y CLI" (TASKS.md):
- "Implementar el parseo de argumentos del comando de comparación (lista
  de tickers)." — nuevo subcomando `compare`.
- "Conectar el comando CLI de comparación con esa función del
  orquestador."

Fase 7, "CLI" (TASKS.md):
- "Definir la sintaxis del nuevo comando para listar investigaciones
  anteriores" / "Implementar el comando de listado..." — subcomando
  `history`.
- "Definir la sintaxis del nuevo comando para ver el detalle..." /
  "Implementar el comando de detalle..." — subcomando `detail TICKER`.

Fase 8, "CLI" (TASKS.md):
- "Definir la sintaxis de los comandos de watchlist (agregar, quitar,
  listar)." — decisión ya documentada en
  `investmentops/cli/WATCHLIST_CLI.md`: subcomando anidado `watchlist
  <acción>`.
- "Implementar el comando para agregar una empresa a la watchlist." —
  `build_parser` agrega el quinto subparser de nivel superior,
  `watchlist`, con su propio `add_subparsers(dest="watchlist_action",
  required=True)`, registrando la acción `add TICKER`. `dispatch`
  reconoce `args.command == "watchlist"` y, para `args.watchlist_action
  == "add"`, invoca
  `investmentops.data_layer.watchlist.add_to_watchlist(args.ticker,
  config=config)`, devolviendo la lista completa de tickers resultante.
  Se agregó `format_watchlist`.
- "Implementar el comando para quitar una empresa de la watchlist." —
  `watchlist_remove_parser` en `build_parser`, rama `"remove"` en
  `dispatch`, reutilizando `_validate_ticker`/`format_watchlist` sin
  cambios.
- "Implementar el comando para listar la watchlist actual." —
  `build_parser` agrega, al mismo `watchlist_subparsers` ya creado por
  las tareas anteriores (`add`/`remove`, sin tocarlas), la acción `list`
  (sin argumentos, mismo criterio ya usado por el subcomando `history`).
  `dispatch` reconoce `args.watchlist_action == "list"` e invoca
  `investmentops.data_layer.watchlist.list_watchlist(config=config)`,
  devolviendo la lista de tickers actual tal cual. Reutiliza
  `format_watchlist` sin ningún cambio.
- "Definir la sintaxis del comando para re-investigar todas las empresas
  de la watchlist de una sola vez." — decisión ya documentada en
  `investmentops/cli/WATCHLIST_RUN_CLI.md`: acción `run` (sin
  argumentos), anidada bajo el mismo `watchlist_subparsers`.
- "Implementar ese comando, reutilizando el orquestador existente para
  cada ticker de la lista." (esta tarea) — `build_parser` agrega la
  acción `run` (sin argumentos) al mismo `watchlist_subparsers` ya
  creado por `add`/`remove`/`list`, sin modificarlas. `dispatch`
  reconoce `args.watchlist_action == "run"` e invoca
  `investmentops.core.orchestrator.run_watchlist(config=config,
  provider=provider, output_dir=output_dir)` (ya implementada en esta
  misma tarea), que reutiliza `list_watchlist` + `investigate_and_generate_reports`
  para cada ticker de la watchlist, devolviendo un `WatchlistRunResult`
  (`tickers`, `results`, `report_paths`). Se agregó
  `format_watchlist_run_result` para su impresión en consola,
  reutilizando `format_research_result` por cada empresa.

python -m investmentops investigate TICKER
python -m investmentops investigate TICKER --format markdown
python -m investmentops investigate TICKER --format html
python -m investmentops investigate TICKER --format both
python -m investmentops compare TICKER1 TICKER2 [TICKER3 ...]
python -m investmentops history
python -m investmentops detail TICKER
python -m investmentops watchlist add TICKER
python -m investmentops watchlist remove TICKER
python -m investmentops watchlist list
python -m investmentops watchlist run

## Parseo (`build_parser`/`parse_args`)

Construye el `ArgumentParser` (con `add_subparsers`, tal como fija
`CLI.md`) y expone una función que, dada una lista de argumentos,
devuelve el resultado ya parseado.

- **No normaliza** el ticker (ej. a mayúsculas): esa normalización ya
  ocurre más abajo en el pipeline.
- **`watchlist`** (ver `investmentops/cli/WATCHLIST_CLI.md`) es un
  quinto subcomando de nivel superior, con su propio nivel anidado de
  subcomandos (`add_subparsers(dest="watchlist_action",
  required=True)`). Esta tarea agrega la acción `run` (sin argumentos,
  ver `WATCHLIST_RUN_CLI.md`) al mismo `watchlist_subparsers` ya creado
  por las tareas anteriores (`add`/`remove`/`list`), sin modificarlas.

## Validación básica (`_validate_ticker`)

Sin cambios respecto a versiones anteriores de este módulo. La acción
`watchlist run` tampoco tiene ningún argumento posicional, mismo
criterio ya aplicado por `watchlist list`/`history`.

## Conexión de `watchlist run` con el orquestador (`dispatch`, esta tarea)

`dispatch` reconoce `args.command == "watchlist"` y, para
`args.watchlist_action == "run"`, invoca
`investmentops.core.orchestrator.run_watchlist(config=config,
provider=provider, output_dir=output_dir)` (ya implementada en esta
misma tarea, ver `investmentops/core/orchestrator.py`), que reutiliza
`list_watchlist` (Fase 8, "Capa de datos") e
`investigate_and_generate_reports` (Fase 2) para cada ticker de la
watchlist, sin duplicar ninguna de las dos. Devuelve el
`WatchlistRunResult` obtenido tal cual (`tickers`, `results`,
`report_paths`), sin transformarlo. No usa `news_provider`: mismo
criterio ya aplicado por `compare` (`news_provider=None` por defecto).

## Formateo en consola (`format_watchlist_run_result`, esta tarea)

Función pura que traduce un `WatchlistRunResult` a texto plano para
consola: si la watchlist está vacía, lo indica explícitamente (mismo
criterio ya usado por `format_research_history`/`format_watchlist`);
en caso contrario, reutiliza `format_research_result` (sin modificarla)
para cada empresa, seguida —si se generaron reportes— de sus rutas, y
un separador visual entre empresas para que el resultado de varias
investigaciones no se confunda con una sola.

## Fuera de alcance de esta tarea (ver TASKS.md, "CLI")

- Ninguna: con esta tarea se completa la sección "CLI" de la Fase 8.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Sequence

from investmentops.core.orchestrator import (
    ComparisonResult,
    PortfolioRecommendation,
    WatchlistRunResult,
    compare,
    compare_and_generate_reports,
    load_config,
    recommend_portfolio,
    resolve_fundamentals_provider,
    investigate,
    investigate_and_generate_reports,
    investigate_and_generate_reports_with_run_result,
    run_watchlist,
)
from investmentops.core.research_result import ResearchResult
from investmentops.data_layer import load_portfolio_profile
from investmentops.screening import resolve_min_price
from investmentops.data_layer.history import (
    ResearchDetail,
    ResearchHistoryEntry,
    get_research_detail,
    list_research_history,
)
from investmentops.data_layer.watchlist import (
    add_to_watchlist,
    list_watchlist,
    remove_from_watchlist,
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
#: módulo).
_FORMAT_TO_REPORT_FORMATS: dict[str, tuple[str, ...]] = {
    "markdown": ("markdown",),
    "html": ("html",),
    "both": ("markdown", "html"),
}

#: Número mínimo de tickers exigido por el subcomando `compare` (ver
#: `investmentops/cli/COMPARE_CLI.md`: "una comparación requiere al
#: menos dos empresas").
_MIN_COMPARE_TICKERS = 2

#: Universo por defecto para el comando `portfolio` cuando se usa la
#: fuente `file` y el usuario no pasa `--file` explícitamente.
_DEFAULT_PORTFOLIO_UNIVERSE_PATH = "tickers_potential.txt"

#: Archivo de cartera local que se intenta leer por defecto para el
#: comando `portfolio`. Si no existe, se asume un portafolio vacío.
_DEFAULT_PORTFOLIO_FILE_PATH = "portfolio.toml"

#: Etiquetas legibles de las secciones de `ResearchDetail`, en el orden en
#: que se muestran. Usadas por `format_research_detail`.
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
    `build_parser` (subcomandos `investigate`, `detail`, `watchlist
    add` y `watchlist remove`) y de cada elemento de `tickers` en el
    subcomando `compare`.

    Parameters
    ----------
    value:
        El valor crudo del argumento tal como lo recibió `argparse`, sin
        procesar.

    Returns
    -------
    str
        El mismo `value` recibido, sin modificar.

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


def _read_ticker_file(path: str | Path | None) -> list[str]:
    """Lee un archivo de texto con un ticker por línea.

    Devuelve una lista vacía si el archivo no existe o no se indicó una
    ruta. Cada ticker se normaliza a mayúsculas para mantener el mismo
    criterio usado en la watchlist.
    """
    if path is None:
        return []

    file_path = Path(path)
    if not file_path.is_file():
        return []

    return [
        line.strip().upper()
        for line in file_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def resolve_portfolio_universe(
    market: str,
    *,
    config: dict[str, Any] | None = None,
) -> tuple[list[str], dict[str, dict[str, Any]]]:
    """Resuelve un universo de tickers dinámico usando FMP + yfinance + YahooQuery.

    El universo se construye a partir de múltiples screeners para maximizar
    oportunidades:
    1. FMP: Most Active, Day Gainers/Losers, Unusual Volume, Most Volatile,
       Small/Mid/Large Cap Gainers, Momentum, Growth Tech, Growth Stocks, Value Stocks, Recent IPOs
    2. yfinance: Índices por market cap y sectores conocidos (fallback)
    3. YahooQuery: Screeners adicionales como fallback
    
    Si FMP no está disponible o está rate-limited, se usa yfinance.
    Si yfinance falla, se usa YahooQuery Screener.
    """
    # Try FMP + yfinance combined first (principal providers)
    try:
        from investmentops.data_providers.yfinance_screener import get_combined_universe
        screener_context: dict[str, dict[str, Any]] = {}
        combined_tickers = get_combined_universe(
            config=config,
            limit_per_screener=50,
            profile="portfolio",
            screener_context=screener_context,
        )
        
        if combined_tickers:
            for context in screener_context.values():
                context["source"] = "multi_provider_combined"
            return combined_tickers, screener_context
    except Exception:
        pass  # Fallback to YahooQuery
    
    # Fallback to YahooQuery Screener
    try:
        from yahooquery import Screener
    except Exception:
        return [], {}

    screener_names = [
        # Value & Growth (todas las caps)
        "undervalued_growth_stocks",
        "strong_undervalued_stocks",
        "growth_technology_stocks",
        # Small & Mid Cap (agregados para diversidad)
        "aggressive_small_caps",
        "small_cap_gainers",
        "mid_cap_gainers",
        "small_cap_most_actives",
        "mid_cap_most_actives",
        "high_growth_stocks",
        # Sector específico (diversidad)
        "semiconductor_equipment_materials",
        "semiconductors",
        "software_infrastructure",
        "software_application",
        "internet_content_information",
        "medical_devices",
        "biotechnology",
        "aerospace_defense",
        # Calidad (institucional)
        "morningstar_five_star_stocks",
        "most_institutionally_bought_large_cap_stocks",
        "stocks_with_most_institutional_buyers",
        "analyst_strong_buy_stocks",
        # Famosos/Institucionales (NO eliminar - buenas oportunidades)
        "top_stocks_owned_by_warren_buffet",
        "top_stocks_owned_by_ray_dalio",
        "top_stocks_owned_by_goldman_sachs",
        "largest_market_cap",
        # Momentum & Actividad
        "high_yield_high_return",
        "most_watched_tickers",
        "portfolio_actions_most_added",
        "stocks_most_bought_by_hedge_funds",
        "undervalued_large_caps",
        "latest_analyst_upgraded_stocks",
        # Catalysts recientes
        "earnings_growth",
        "earnings_gainers",
        "price_target_upgrades",
    ]
    screener_weights = {
        "undervalued_growth_stocks": 5.0,
        "strong_undervalued_stocks": 5.0,
        "morningstar_five_star_stars": 4.0,
        "growth_technology_stocks": 3.0,
        # Small & Mid Cap (agregados para diversidad)
        "aggressive_small_caps": 4.0,
        "small_cap_gainers": 3.0,
        "mid_cap_gainers": 3.0,
        "small_cap_most_actives": 2.0,
        "mid_cap_most_actives": 2.0,
        "high_growth_stocks": 4.0,
        # Sector específico (diversidad)
        "semiconductor_equipment_materials": 3.0,
        "semiconductors": 2.0,
        "software_infrastructure": 3.0,
        "software_application": 3.0,
        "internet_content_information": 3.0,
        "medical_devices": 3.0,
        "biotechnology": 3.0,
        "aerospace_defense": 2.0,
        # Calidad (institucional)
        "analyst_strong_buy_stocks": 4.0,
        "most_institutionally_bought_large_cap_stocks": 3.0,
        "stocks_with_most_institutional_buyers": 3.0,
        # Famosos/Institucionales (mantener pesos originales)
        "top_stocks_owned_by_warren_buffet": 4.0,
        "top_stocks_owned_by_ray_dalio": 3.0,
        "top_stocks_owned_by_goldman_sachs": 3.0,
        "largest_market_cap": 0.5,
        # Momentum & Actividad
        "high_yield_high_return": 2.5,
        "most_watched_tickers": 2.0,
        "portfolio_actions_most_added": 3.0,
        "stocks_most_bought_by_hedge_funds": 4.0,
        "undervalued_large_caps": 4.0,
        "latest_analyst_upgraded_stocks": 3.0,
        # Catalysts recientes
        "earnings_growth": 3.0,
        "earnings_gainers": 3.0,
        "price_target_upgrades": 3.0,
    }

    ticker_map: dict[str, dict[str, Any]] = {}
    
    try:
        screener = Screener()
        # Filtrar solo los screeners válidos que existen en yahooquery cuando
        # la API provee la lista; algunos paquetes de prueba (monkeypatch en tests)
        # pueden no exponer `available_screeners`, por lo que debemos ser
        # tolerantes y usar la lista completa en ese caso.
        available_screeners = getattr(screener, "available_screeners", None)
        if available_screeners:
            valid_screener_names = [name for name in screener_names if name in available_screeners]
        else:
            valid_screener_names = screener_names
        
        # Llamar a los screeners en lotes más pequeños para manejar errores mejor
        for screener_name in valid_screener_names:
            try:
                payload = screener.get_screeners([screener_name], count=20)
                if isinstance(payload, dict):
                    group = payload.get(screener_name) or {}
                    quotes = group.get("quotes") or []
                    if not isinstance(quotes, list):
                        continue
                    for item in quotes:
                        if not isinstance(item, dict):
                            continue
                        ticker = str(item.get("symbol") or item.get("ticker") or "").strip().upper()
                        if not ticker:
                            continue
                        if ticker not in ticker_map:
                            ticker_map[ticker] = {"screeners": [], "screener_score": 0.0}
                        ticker_map[ticker]["screeners"].append(screener_name)
                        ticker_map[ticker]["screener_score"] += float(
                            screener_weights.get(screener_name, 0.0)
                        )
            except Exception:
                # Si un screener falla, continuar con el siguiente
                continue
    except Exception:
        # Si todo falla, devolver vacío pero no romper
        return [], {}

    if not ticker_map:
        return [], {}

    ordered_tickers = sorted(
        ticker_map,
        key=lambda ticker: (
            -ticker_map[ticker]["screener_score"],
            ticker,
        ),
    )
    screener_context = {
        ticker: {
            "screeners": list(ticker_map[ticker]["screeners"]),
            "screener_score": float(ticker_map[ticker]["screener_score"]),
        }
        for ticker in ordered_tickers
    }
    return ordered_tickers, screener_context


class _MinimumTwoTickersAction(argparse.Action):
    """Exige un mínimo de dos tickers para el argumento `tickers` de `compare`."""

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
    cinco subcomandos:

    - `investigate`: un argumento posicional obligatorio `ticker` y un
      flag opcional `--format`.
    - `compare` (ver `COMPARE_CLI.md`): un argumento posicional
      variádico `tickers`, mínimo dos elementos.
    - `history` (ver `HISTORY_CLI.md`): sin argumentos ni flags.
    - `detail` (ver `DETAIL_CLI.md`): un argumento posicional
      obligatorio `ticker`.
    - `watchlist` (ver `WATCHLIST_CLI.md`/`WATCHLIST_RUN_CLI.md`):
      subcomando de dos niveles, con su propio
      `add_subparsers(dest="watchlist_action", required=True)`.
      Registra las acciones `add TICKER`, `remove TICKER`, `list` y,
      esta tarea, `run` (sin argumentos).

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
        default="markdown",
        help=(
            "Genera y guarda en disco el reporte de la investigación en "
            "el formato indicado ('markdown', 'html', o 'both' para "
            "ambos). Por defecto se genera Markdown en reports/."
        ),
    )
    investigate_parser.add_argument(
        "--json",
        action="store_true",
        help=(
            "Guarda además un registro JSON de la ejecución (RunResult) "
            "en <output_dir>/runs/ para automatización y comparación."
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
    compare_parser.add_argument(
        "--format",
        choices=sorted(_FORMAT_TO_REPORT_FORMATS),
        default=None,
        help=(
            "Genera y guarda en disco el reporte de comparación en el "
            "formato indicado ('markdown', 'html', o 'both' para ambos), "
            "además de la salida en consola. Si se omite, no se genera "
            "ningún archivo de reporte."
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

    watchlist_parser = subparsers.add_parser(
        "watchlist",
        help="Administra la watchlist local (empresas de interés).",
    )
    watchlist_subparsers = watchlist_parser.add_subparsers(
        dest="watchlist_action", required=True
    )

    watchlist_add_parser = watchlist_subparsers.add_parser(
        "add",
        help="Agrega una empresa a la watchlist local.",
    )
    watchlist_add_parser.add_argument(
        "ticker",
        type=_validate_ticker,
        help="Ticker de la empresa a agregar a la watchlist (ej. AAPL).",
    )

    watchlist_remove_parser = watchlist_subparsers.add_parser(
        "remove",
        help="Quita una empresa de la watchlist local.",
    )
    watchlist_remove_parser.add_argument(
        "ticker",
        type=_validate_ticker,
        help="Ticker de la empresa a quitar de la watchlist (ej. AAPL).",
    )

    watchlist_subparsers.add_parser(
        "list",
        help="Lista los tickers actuales de la watchlist local.",
    )

    watchlist_subparsers.add_parser(
        "run",
        help=(
            "Re-investiga todas las empresas de la watchlist local y "
            "genera sus reportes."
        ),
    )

    news_trading_parser = subparsers.add_parser(
        "news-trading",
        help="Detecta catalizadores globales y empresas para investigar después.",
    )
    news_trading_parser.add_argument(
        "--ticker",
        help="Ticker opcional para revisar noticias dirigidas; sin él usa noticias globales.",
    )
    news_trading_parser.add_argument(
        "--days",
        type=int,
        default=3,
        help="Ventana de frescura de noticias a considerar (por defecto 3 días).",
    )
    news_trading_parser.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Número máximo de eventos noticiosos resumidos para enviar a la IA (por defecto 5).",
    )
    news_trading_parser.add_argument(
        "--universe-limit",
        type=int,
        default=30,
        help="Máximo de tickers extraídos del feed global (por defecto 30).",
    )
    news_trading_parser.add_argument(
        "--output-dir",
        default="reports",
        help="Carpeta donde guardar el reporte Markdown (por defecto reports).",
    )
    news_trading_parser.add_argument(
        "--investigate",
        action="store_true",
        help=(
            "Tras el radar, ejecuta `investigate` (reporte Markdown) sobre las "
            "empresas recomendadas y añade sus rutas a la salida."
        ),
    )

    earnings_screener_parser = subparsers.add_parser(
        "earnings-screener",
        help="Encuentra oportunidades de momentum, volumen, sentimiento y noticias para trading corto.",
    )
    earnings_screener_parser.add_argument(
        "--ticker",
        help="Ticker concreto a analizar en detalle. Si se omite, se escanea un universo.",
    )
    earnings_screener_parser.add_argument(
        "--days",
        type=int,
        default=30,
        help=argparse.SUPPRESS,
    )
    earnings_screener_parser.add_argument(
        "--limit",
        type=int,
        default=30,
        help="Número máximo de resultados a mostrar y enviar a la IA (por defecto 30).",
    )
    earnings_screener_parser.add_argument(
        "--min-market-cap",
        type=float,
        default=0.0,
        help="Capitalización mínima de mercado para filtrar empresas extremadamente pequeñas.",
    )
    earnings_screener_parser.add_argument(
        "--universe",
        choices=["market", "watchlist", "file"],
        default="market",
        help="Fuente de tickers para el universo de mercado: 'market', 'watchlist' o 'file'.",
    )
    earnings_screener_parser.add_argument(
        "--market",
        choices=["world", "usa", "canada", "europe", "latam", "asia", "australia"],
        default="world",
        help="Mercado objetivo si se usa --universe=market.",
    )
    earnings_screener_parser.add_argument(
        "--file",
        help="Ruta a un archivo con tickers (si --universe=file).",
    )
    earnings_screener_parser.add_argument(
        "--output-dir",
        default="reports",
        help="Directorio donde guardar el reporte markdown del screener (por defecto 'reports').",
    )

    momentum_screener_parser = subparsers.add_parser(
        "momentum-screener",
        help="Encuentra oportunidades de momentum, técnicos, volumen y noticias.",
    )
    for argument, kwargs in (
        ("--ticker", {"help": "Ticker concreto a analizar en detalle."}),
        ("--days", {"type": int, "default": 30, "help": "Ventana histórica para momentum."}),
        ("--limit", {"type": int, "default": 20}),
        ("--min-market-cap", {"type": float, "default": 0.0}),
        ("--universe", {"choices": ["market", "watchlist", "file"], "default": "market"}),
        ("--market", {"choices": ["world", "usa", "canada", "europe", "latam", "asia", "australia"], "default": "world"}),
        ("--file", {"help": "Ruta a un archivo con tickers."}),
        ("--output-dir", {"default": "reports"}),
    ):
        momentum_screener_parser.add_argument(argument, **kwargs)

    opportunity_parser = subparsers.add_parser(
        "opportunity-screener",
        help="Busca operaciones de corto/mediano plazo con objetivos pequenos.",
    )
    opportunity_parser.add_argument(
        "--ticker", help="Ticker concreto a analizar en detalle."
    )
    opportunity_parser.add_argument(
        "--limit", type=int, default=30,
        help="Numero maximo de oportunidades (por defecto 30).",
    )
    opportunity_parser.add_argument(
        "--universe", choices=["market", "watchlist", "file"], default="market",
        help="Fuente del universo de candidatos.",
    )
    opportunity_parser.add_argument(
        "--file", help="Archivo con un ticker por linea si --universe=file."
    )
    opportunity_parser.add_argument(
        "--output-dir", default="reports",
        help="Directorio del reporte markdown.",
    )

    expectations_parser = subparsers.add_parser(
        "expectations",
        help="Estima qué crecimiento/expectativas descuenta el mercado en el precio.",
    )
    expectations_parser.add_argument(
        "--ticker", help="Ticker concreto a analizar en detalle."
    )
    expectations_parser.add_argument(
        "--universe", choices=["market", "watchlist", "file"], default="market",
        help="Fuente del universo de empresas a analizar.",
    )
    expectations_parser.add_argument(
        "--file", help="Archivo con un ticker por línea si --universe=file."
    )
    expectations_parser.add_argument(
        "--top", type=int, default=20,
        help="Número máximo de resultados (por defecto 20).",
    )
    expectations_parser.add_argument(
        "--output-dir", default="reports",
        help="Directorio del reporte markdown.",
    )

    discover_parser = subparsers.add_parser(
        "discover",
        help="Escanea una lista de tickers y devuelve los más interesantes.",
    )
    discover_parser.add_argument(
        "--universe",
        choices=["watchlist", "file"],
        default="watchlist",
        help="Fuente de tickers: 'watchlist' (por defecto) o 'file' (archivo de texto con un ticker por línea).",
    )
    discover_parser.add_argument(
        "--file",
        help="Ruta a un archivo con tickers (si --universe=file).",
    )
    discover_parser.add_argument(
        "--top",
        type=int,
        default=10,
        help="Número máximo de resultados a devolver (por defecto 10).",
    )
    discover_parser.add_argument(
        "--backtest-days",
        type=int,
        default=90,
        help="Si se indica (>0), ejecuta un backtest histórico sobre los X días anteriores.",
    )
    discover_parser.add_argument(
        "--ollama-summary",
        action="store_true",
        help="Si se indica, genera un resumen corto de los top picks usando Ollama.",
    )

    portfolio_parser = subparsers.add_parser(
        "portfolio",
        help="Analiza un universo y devuelve recomendaciones accionables sobre tu cartera.",
    )
    portfolio_parser.add_argument(
        "--universe",
        choices=["watchlist", "file", "market"],
        default="market",
        help=(
            "Fuente de tickers: 'market' (por defecto), 'file' o 'watchlist'. "
            "Cuando se usa 'market' se construye el universo desde yfinance "
            "según el mercado indicado con --market."
        ),
    )
    portfolio_parser.add_argument(
        "--market",
        choices=["world", "usa", "canada", "europe", "latam", "asia", "australia"],
        default="world",
        help="Mercado objetivo para el universo dinámico de portfolio.",
    )
    portfolio_parser.add_argument(
        "--file",
        help=(
            "Ruta a un archivo con tickers (si --universe=file). Si se "
            f"omite, se usa {_DEFAULT_PORTFOLIO_UNIVERSE_PATH}."
        ),
    )
    portfolio_parser.add_argument(
        "--portfolio-file",
        default=_DEFAULT_PORTFOLIO_FILE_PATH,
        help=(
            "Ruta a un archivo TOML con tu cartera actual (por defecto 'portfolio.toml'). "
            "Si no existe, se asume un portafolio vacío."
        ),
    )
    portfolio_parser.add_argument(
        "--top",
        type=int,
        default=30,
        help="Número máximo de candidatos a rankear en la recomendación final.",
    )
    portfolio_parser.add_argument(
        "--backtest-days",
        type=int,
        default=90,
        help="Si se indica (>0), ejecuta un backtest histórico sobre los X días anteriores.",
    )
    portfolio_parser.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Directorio donde guardar los reportes de portfolio. "
            "Por defecto usa [output].output_dir de config.local.toml."
        ),
    )

    sector_scan_parser = subparsers.add_parser(
        "sector-scan",
        help="Explora la identidad sectorial de un universo de empresas.",
    )
    sector_scan_parser.add_argument(
        "--universe",
        choices=["watchlist", "file", "market"],
        default="market",
        help="Fuente de tickers: 'file', 'watchlist' o 'market'.",
    )
    sector_scan_parser.add_argument(
        "--market",
        choices=["world", "usa", "canada", "europe", "latam", "asia", "australia"],
        default="world",
        help="Mercado objetivo cuando se usa --universe=market.",
    )
    sector_scan_parser.add_argument(
        "--file",
        help="Ruta a un archivo con un ticker por línea (por defecto tickers_potential.txt).",
    )
    sector_scan_parser.add_argument(
        "--sector",
        action="append",
        default=[],
        help="Filtra por sector; puede repetirse.",
    )
    sector_scan_parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Máximo de tickers a consultar.",
    )
    sector_scan_parser.add_argument(
        "--limit-per-sector",
        type=int,
        default=None,
        help="Máximo de candidatos representados por sector.",
    )
    sector_scan_parser.add_argument(
        "--output-dir",
        default="reports",
        help="Directorio donde guardar el reporte básico.",
    )
    sector_scan_parser.add_argument(
        "--compare-portfolio",
        action="store_true",
        help="Ejecuta también portfolio sobre el mismo universo y anexa la comparación.",
    )

    portfolio_review_parser = subparsers.add_parser(
        "portfolio-review",
        help="Analiza únicamente el portafolio actual y genera recomendaciones de mantenimiento.",
    )
    portfolio_review_parser.add_argument(
        "--portfolio-file",
        default=_DEFAULT_PORTFOLIO_FILE_PATH,
        help=(
            "Ruta a un archivo TOML con tu cartera actual (por defecto 'portfolio.toml'). "
            "Si no existe, se asume un portafolio vacío."
        ),
    )
    portfolio_review_parser.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Directorio donde guardar el reporte de review. "
            "Por defecto usa [output].output_dir de config.local.toml."
        ),
    )

    monitor_parser = subparsers.add_parser(
        "monitor",
        help="Vigila [monitor].commands con cadencia propia por comando.",
    )
    monitor_parser.add_argument(
        "--max-cycles",
        type=int,
        default=None,
        help=(
            "Límite de ejecuciones totales de comandos (para pruebas; "
            "por defecto ilimitado hasta [monitor].end)."
        ),
    )

    return parser


def _resolve_cli_output_dir(
    config: dict[str, Any] | None,
    output_dir: str | Path | None,
) -> Path:
    if output_dir is not None:
        return Path(output_dir)
    cfg = config if config is not None else {}
    configured = (cfg.get("output") or {}).get("output_dir")
    if configured:
        return Path(str(configured))
    return Path("reports")


def collect_portfolio_report_paths(result: PortfolioRecommendation) -> list[Path]:
    """Lista rutas de artefactos de portfolio que existen en disco."""
    if result.report_path is None:
        return []
    return [result.report_path] if result.report_path.exists() else []


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parsea los argumentos de la CLI y devuelve el resultado.

    Parameters
    ----------
    argv:
        Lista de argumentos a parsear (sin el nombre del programa). Si
        no se indica, `argparse` toma `sys.argv[1:]` por defecto.

    Returns
    -------
    argparse.Namespace
        El resultado del parseo. Para `watchlist add TICKER`/`watchlist
        remove TICKER`, expone `command == "watchlist"`,
        `watchlist_action == "add"`/`"remove"` y `ticker`. Para
        `watchlist list`/`watchlist run`, expone `command ==
        "watchlist"` y `watchlist_action == "list"`/`"run"`, sin ningún
        atributo `ticker`.

    Raises
    ------
    SystemExit
        Comportamiento estándar de `argparse` ante argumentos
        inválidos o faltantes (ver docstring del módulo).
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
    | list[str]
    | WatchlistRunResult
    | PortfolioRecommendation
    | Path
    | list[Any]
    | None
):
    """Conecta el comando ya parseado con el orquestador/capa de datos.

    - **`"investigate"`**, **`"compare"`**, **`"history"`**,
      **`"detail"`**: sin cambios respecto a versiones anteriores de
      este módulo.
    - **`"watchlist"`**: para `args.watchlist_action == "add"`, invoca
      `add_to_watchlist(args.ticker, config=config)`. Para `"remove"`,
      invoca `remove_from_watchlist(args.ticker, config=config)`. Para
      `"list"`, invoca `list_watchlist(config=config)`. Para `"run"`
      (esta tarea), invoca
      `investmentops.core.orchestrator.run_watchlist(config=config,
      provider=provider, output_dir=output_dir)`, que reutiliza
      `list_watchlist`/`investigate_and_generate_reports` para cada
      ticker de la watchlist, devolviendo un `WatchlistRunResult`.

    Raises
    ------
    ValueError
        Si `args.command` no es reconocido, o si `args.command ==
        "watchlist"` y `args.watchlist_action` no es una acción
        soportada.
    """
    # Fuerza HTTP/1.1 en yfinance/curl_cffi para evitar el error transitorio
    # "curl: (16)" (CURLE_HTTP2_ERROR) que aparece en redes con HTTP/2
    # inestable. Es defensivo e idempotente: nunca debe romper un comando.
    try:
        from investmentops.data_providers.yfinance_http import configure_yfinance_http1

        configure_yfinance_http1()
    except Exception:
        pass

    if args.command == "investigate":
        requested_format = getattr(args, "format", None)
        if getattr(args, "json", False):
            requested_format = requested_format or "markdown"
            result, report_paths = investigate_and_generate_reports_with_run_result(
                args.ticker,
                config=config,
                provider=provider,
                output_dir=output_dir,
                formats=_FORMAT_TO_REPORT_FORMATS[requested_format],
                save_json=True,
            )
            return result, report_paths

        if requested_format is None or output_dir is None:
            return investigate(
                args.ticker,
                config=config,
                provider=provider,
            )

        return investigate_and_generate_reports(
            args.ticker,
            config=config,
            provider=provider,
            output_dir=output_dir,
            formats=_FORMAT_TO_REPORT_FORMATS[requested_format],
        )

    if args.command == "compare":
        requested_format = getattr(args, "format", None)
        if requested_format is None:
            return compare(
                args.tickers,
                config=config,
                provider=provider,
            )

        return compare_and_generate_reports(
            args.tickers,
            config=config,
            provider=provider,
            output_dir=output_dir,
            formats=_FORMAT_TO_REPORT_FORMATS[requested_format],
        )

    if args.command == "news-trading":
        from investmentops.news_trading import screen_news_trading

        ticker = getattr(args, "ticker", None)
        return screen_news_trading(
            ticker,
            days=getattr(args, "days", 3),
            limit=getattr(args, "limit", 5),
            universe_limit=getattr(args, "universe_limit", 30),
            config=config,
            auto_investigate=getattr(args, "investigate", False),
            output_dir=getattr(args, "output_dir", "reports"),
        )

    if args.command in {"momentum-screener", "earnings-screener"}:
        ticker = getattr(args, "ticker", None)
        if ticker:
            from investmentops.earnings_screener import analyze_ticker_earnings_opportunity

            candidate = analyze_ticker_earnings_opportunity(ticker)
            return candidate

        universe_source = getattr(args, "universe", "market")
        tickers: list[str] = []
        if universe_source == "watchlist":
            tickers = list_watchlist(config=config)
        elif universe_source == "market":
            from investmentops.earnings_screener import resolve_default_earnings_universe
            market_scope = getattr(args, "market", "world")
            tickers = resolve_default_earnings_universe(market=market_scope)
        else:
            path = getattr(args, "file", None)
            if not path:
                raise ValueError("--file debe indicarse cuando --universe=file")
            p = Path(path)
            if not p.exists():
                raise ValueError(f"Archivo no encontrado: {path}")
            tickers = [line.strip().upper() for line in p.read_text().splitlines() if line.strip()]

        from investmentops.earnings_screener import (
            screen_earnings_opportunities,
            screen_momentum_opportunities,
        )

        output_dir = getattr(args, "output_dir", "reports") or "reports"
        screener = (
            screen_momentum_opportunities
            if args.command == "momentum-screener"
            else screen_earnings_opportunities
        )
        results = screener(
            tickers, days=getattr(args, "days", 30), limit=getattr(args, "limit", 20),
            min_market_cap=getattr(args, "min_market_cap", 0.0),
            min_price=resolve_min_price(config),
            output_dir=output_dir,
        )
        return results

    if args.command == "opportunity-screener":
        from investmentops.opportunity_screener import (
            analyze_opportunity_ticker,
            resolve_opportunity_universe,
            screen_opportunity_candidates,
        )

        ticker = getattr(args, "ticker", None)
        if ticker:
            return analyze_opportunity_ticker(ticker, config=config)
        universe_source = getattr(args, "universe", "market")
        if universe_source == "watchlist":
            tickers = list_watchlist(config=config)
        elif universe_source == "market":
            try:
                tickers = resolve_opportunity_universe(config=config)
            except Exception as exc:
                # Error transitorio al construir el universo (p. ej. curl_cffi
                # HTTP/2): no tumbar el comando; informar y salir limpiamente.
                print(
                    f"Advertencia: no se pudo construir el universo de mercado "
                    f"({type(exc).__name__}). Reintenta en unos segundos.",
                    file=sys.stderr,
                )
                tickers = []
        else:
            path = getattr(args, "file", None)
            if not path:
                raise ValueError("--file debe indicarse cuando --universe=file")
            file_path = Path(path)
            if not file_path.exists():
                raise ValueError(f"Archivo no encontrado: {path}")
            tickers = _read_ticker_file(file_path)
        return screen_opportunity_candidates(
            tickers,
            limit=getattr(args, "limit", 20),
            config=config,
        )

    if args.command == "expectations":
        from investmentops.expectations import (
            analyze_expectations_ticker,
            resolve_expectations_universe,
            screen_expectations,
        )

        ticker = getattr(args, "ticker", None)
        if ticker:
            return analyze_expectations_ticker(ticker, config=config)
        universe_source = getattr(args, "universe", "market")
        if universe_source == "watchlist":
            tickers = list_watchlist(config=config)
        elif universe_source == "market":
            try:
                tickers = resolve_expectations_universe(config=config)
            except Exception as exc:
                print(
                    f"Advertencia: no se pudo construir el universo de mercado "
                    f"({type(exc).__name__}). Reintenta en unos segundos.",
                    file=sys.stderr,
                )
                tickers = []
        else:
            path = getattr(args, "file", None)
            if not path:
                raise ValueError("--file debe indicarse cuando --universe=file")
            file_path = Path(path)
            if not file_path.exists():
                raise ValueError(f"Archivo no encontrado: {path}")
            tickers = _read_ticker_file(file_path)
        return screen_expectations(
            tickers,
            limit=getattr(args, "top", 20),
            config=config,
        )

    if args.command == "discover":
        # collect universe
        universe_source = getattr(args, "universe", "watchlist")
        tickers: list[str] = []
        if universe_source == "watchlist":
            tickers = list_watchlist(config=config)
        else:
            path = getattr(args, "file", None)
            if not path:
                raise ValueError("--file debe indicarse cuando --universe=file")
            p = Path(path)
            if not p.exists():
                raise ValueError(f"Archivo no encontrado: {path}")
            tickers = [line.strip() for line in p.read_text().splitlines() if line.strip()]

        from investmentops.discovery import discover

        results = discover(
            tickers,
            config=config,
            top_n=getattr(args, "top", 10),
            backtest_days=getattr(args, "backtest_days", 0) or None,
        )
        # imprimir resumen simple en consola
        lines: list[str] = []
        if not results:
            return "No se encontró ningún ticker candidato."
        for e in results:
            bt = f" (backtest: {e.backtest_return:.2%})" if e.backtest_return is not None else ""
            lines.append(f"{e.ticker}: score={e.score:.4f}{bt}")
            for k, v in e.metrics.items():
                lines.append(f"  - {k}: {v}")
            lines.append("")
        if getattr(args, "ollama_summary", False):
            try:
                from investmentops.discovery import summarize_with_ollama

                summary = summarize_with_ollama(results, config=config)
                if summary:
                    lines.append("=== Ollama summary ===")
                    lines.append(summary)
            except Exception:
                # ignore summarization errors
                pass

        return "\n".join(lines)

    if args.command == "history":
        return list_research_history(config=config)

    if args.command == "portfolio":
        universe_source = getattr(args, "universe", "market")
        tickers: list[str] = []
        screener_context: dict[str, dict[str, Any]] = {}
        if universe_source == "watchlist":
            tickers = list_watchlist(config=config)
        elif universe_source == "market":
            market_scope = getattr(args, "market", "world")
            tickers, screener_context = resolve_portfolio_universe(market_scope, config=config)
        else:
            path = getattr(args, "file", None) or _DEFAULT_PORTFOLIO_UNIVERSE_PATH
            p = Path(path)
            if not p.exists():
                raise ValueError(f"Archivo no encontrado: {path}")
            tickers = _read_ticker_file(path)

        portfolio = load_portfolio_profile(getattr(args, "portfolio_file", None), config=config)
        combined_tickers = list(
            dict.fromkeys([*[position.ticker for position in portfolio.positions], *tickers])
        )
        preanalysis_context = {
            ticker: screener_context.get(
                ticker,
                {"screeners": [], "screener_score": 0.0},
            )
            for ticker in combined_tickers
        }

        cfg = config if config is not None else load_config()
        cli_output_dir = getattr(args, "output_dir", None)
        resolved_output_dir = _resolve_cli_output_dir(
            cfg,
            cli_output_dir if cli_output_dir is not None else output_dir,
        )

        recommendation = recommend_portfolio(
            combined_tickers,
            config=cfg,
            top_n=getattr(args, "top", 30),
            backtest_days=getattr(args, "backtest_days", 0) or None,
            portfolio=portfolio,
            use_ai_summary=True,
            save_report=True,
            output_dir=resolved_output_dir,
            preanalysis_context=preanalysis_context,
        )
        return recommendation

    if args.command == "sector-scan":
        from dataclasses import replace

        from investmentops.sector_scan import (
            SECTOR_UNIVERSE_SEEDS,
            resolve_sector_scan_file,
            save_sector_scan_report,
            scan_sector_universe,
        )
        sector_config = config if config is not None else load_config()

        universe_source = getattr(args, "universe", "market")
        if universe_source == "watchlist":
            tickers = list_watchlist(config=config)
        elif universe_source == "market":
            market_tickers, _ = resolve_portfolio_universe(
                getattr(args, "market", "world"),
                config=sector_config,
            )
            sector_seeds = [
                ticker
                for sector_tickers in SECTOR_UNIVERSE_SEEDS.values()
                for ticker in sector_tickers
            ]
            tickers = list(dict.fromkeys([*market_tickers, *sector_seeds]))
        else:
            path = getattr(args, "file", None) or _DEFAULT_PORTFOLIO_UNIVERSE_PATH
            tickers = resolve_sector_scan_file(path)

        result = scan_sector_universe(
            tickers,
            sectors=getattr(args, "sector", None),
            limit=getattr(args, "limit", None),
            limit_per_sector=getattr(args, "limit_per_sector", None),
            verify_with_ai=True,
            config=sector_config,
            minimum_price=resolve_min_price(sector_config),
        )
        report_path = save_sector_scan_report(
            result,
            output_dir=(getattr(args, "output_dir", None) or output_dir or "reports"),
        )
        return replace(result, report_path=report_path)

    if args.command == "portfolio-review":
        portfolio = load_portfolio_profile(getattr(args, "portfolio_file", None), config=config)
        
        cfg = config if config is not None else load_config()
        cli_output_dir = getattr(args, "output_dir", None)
        resolved_output_dir = _resolve_cli_output_dir(
            cfg,
            cli_output_dir if cli_output_dir is not None else output_dir,
        )
        
        from investmentops.core.orchestrator import review_portfolio
        return review_portfolio(
            portfolio=portfolio,
            config=cfg,
            output_dir=resolved_output_dir,
        )

    if args.command == "detail":
        return get_research_detail(args.ticker, config=config)

    if args.command == "watchlist":
        if args.watchlist_action == "add":
            return add_to_watchlist(args.ticker, config=config)
        if args.watchlist_action == "remove":
            return remove_from_watchlist(args.ticker, config=config)
        if args.watchlist_action == "list":
            return list_watchlist(config=config)
        if args.watchlist_action == "run":
            return run_watchlist(
                config=config, provider=provider, output_dir=output_dir
            )
        raise ValueError(
            f"Acción de watchlist desconocida: {args.watchlist_action!r}"
        )

    if args.command == "monitor":
        from investmentops.monitor import default_command_runner, run_monitor

        return run_monitor(
            config=config,
            max_cycles=getattr(args, "max_cycles", None),
            run_command=default_command_runner,
        )

    raise ValueError(f"Comando desconocido: {args.command!r}")


def format_research_result(result: ResearchResult) -> str:
    """Formatea un `ResearchResult` como texto simple para consola."""
    lines: list[str] = []

    lines.append(f"Investigación: {result.company.ticker}")
    lines.append(f"Generado: {result.generated_at.isoformat()}")
    lines.append("")

    # Mostrar estadísticas de precio si están disponibles
    if result.price_statistics is not None:
        ps = result.price_statistics
        lines.append("=== Análisis Estadístico de Precio ===")
        if ps.current_price is not None:
            lines.append(f"Precio actual: ${ps.current_price:.2f}")
        if ps.current_percentile is not None:
            lines.append(f"Percentil histórico: {ps.current_percentile:.1f}%")
        if ps.position_classification is not None:
            lines.append(f"Posición: {ps.position_classification}")
        if ps.recommended_buy_price is not None:
            lines.append(f"Referencia de compra (P25 últimos 12 meses): ${ps.recommended_buy_price:.2f}")
        if ps.recommended_sell_price is not None:
            lines.append(f"Referencia de venta (P75 últimos 12 meses): ${ps.recommended_sell_price:.2f}")
        if ps.buy_signal is not None:
            lines.append(f"Señal de compra: {ps.buy_signal}")
        if ps.sell_signal is not None:
            lines.append(f"Señal de venta: {ps.sell_signal}")
        if ps.price_confidence is not None:
            lines.append(f"Confianza: {ps.price_confidence}")
        lines.append("Percentiles históricos:")
        if ps.p10 is not None:
            lines.append(f"  - P10: ${ps.p10:.2f}")
        if ps.p25 is not None:
            lines.append(f"  - P25: ${ps.p25:.2f}")
        if ps.p50 is not None:
            lines.append(f"  - P50: ${ps.p50:.2f}")
        if ps.p75 is not None:
            lines.append(f"  - P75: ${ps.p75:.2f}")
        if ps.p90 is not None:
            lines.append(f"  - P90: ${ps.p90:.2f}")
        lines.append("")
        lines.append("Métricas técnicas:")
        if ps.sma50 is not None:
            lines.append(f"  - SMA50: ${ps.sma50:.2f}")
        if ps.sma200 is not None:
            lines.append(f"  - SMA200: ${ps.sma200:.2f}")
        if ps.volatility is not None:
            lines.append(f"  - Volatilidad anualizada: {ps.volatility:.2%}")
        if ps.drawdown is not None:
            lines.append(f"  - Drawdown actual: {ps.drawdown:.2%}")
        if ps.max_drawdown is not None:
            lines.append(f"  - Drawdown máximo histórico: {ps.max_drawdown:.2%}")
        lines.append("")
        lines.append(f"Observaciones: {ps.observations}")
        if ps.historical_period is not None:
            lines.append(f"Período histórico: {ps.historical_period[0]} a {ps.historical_period[1]}")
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
    """Formatea una lista de `ResearchHistoryEntry` como texto simple para consola."""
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
    """Formatea un `ResearchDetail` como texto simple para consola."""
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
        if md.dividend_date is not None:
            lines.append(f"  - dividend_date: {md.dividend_date.isoformat()}")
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


def format_watchlist(tickers: Sequence[str]) -> str:
    """Formatea la lista actual de tickers de la watchlist para consola.

    Cubre las tareas "Implementar el comando para agregar una empresa a
    la watchlist", "Implementar el comando para quitar una empresa de
    la watchlist" e "Implementar el comando para listar la watchlist
    actual" (TASKS.md, Fase 8, "CLI"), sobre la expectativa mínima ya
    fijada en `investmentops/cli/WATCHLIST_CLI.md`: confirmar el
    resultado mostrando la lista completa ya actualizada (o vigente,
    en el caso de `list`), e indicar explícitamente si la watchlist
    está vacía. Compartida, sin cambios, por las tres acciones
    `add`/`remove`/`list` (todas devuelven la misma forma de dato:
    `list[str]`). No se usa para `run` (esta tarea usa
    `format_watchlist_run_result`, que devuelve un resultado más rico).

    Parameters
    ----------
    tickers:
        La lista de tickers actual de la watchlist (típicamente la
        salida de `add_to_watchlist`/`remove_from_watchlist`/
        `list_watchlist`), en el orden de inserción ya persistido.

    Returns
    -------
    str
        Texto plano, multilínea, listo para imprimirse en consola. Nunca
        está vacío: si `tickers` está vacía, lo indica explícitamente en
        vez de devolver una cadena vacía sin contexto.
    """
    if not tickers:
        return "La watchlist está vacía."

    lines: list[str] = ["Watchlist actual:"]
    for ticker in tickers:
        lines.append(f"  - {ticker}")

    return "\n".join(lines).rstrip("\n")
def format_portfolio_recommendation(result: PortfolioRecommendation) -> str:
    """Formatea la recomendación final para consola.

    El texto intenta ser legible y accionable: explica la
    recomendación final, el porqué corto y el ranking derivado del
    universo recibido.
    """
    if not result.portfolio_tickers:
        return "No hay tickers disponibles para analizar."

    lines = [
        f"Recomendación final: {result.recommendation.upper()}",
        result.rationale,
        "",
        f"Universo analizado ({len(result.portfolio_tickers)} ticker(s)):",
    ]
    for ticker in result.portfolio_tickers:
        lines.append(f"  - {ticker}")

    if result.holdings_tickers:
        lines.append("")
        lines.append(
            f"Portafolio actual ({len(result.holdings_tickers)} ticker(s)):"
        )
        for ticker in result.holdings_tickers:
            lines.append(f"  - {ticker}")

    lines.append("")
    lines.append(f"Efectivo disponible: {result.cash:.2f}")
    lines.append(f"Perfil de riesgo: {result.risk_profile}")

    # Estimar sentimiento de mercado a partir de noticias relevantes (no intrusivo)
    try:
        from investmentops.data_layer.cache import load_news
        from investmentops.analysis_engines.news_relevance import assemble_news_relevance_analysis

        positive_tokens = [
            "positivo",
            "optimista",
            "fuerte",
            "sólido",
            "saludable",
            "confianza",
            "mejora",
            "crecimiento",
            "aumento",
            "alcanzó",
            "lidera",
            "superó",
            "rentable",
        ]
        negative_tokens = [
            "negativo",
            "pesimista",
            "débil",
            "preocupación",
            "incertidumbre",
            "reto",
            "caída",
            "debilidad",
            "disminuye",
            "falla",
            "recorte",
            "miedo",
            "venta",
            "deterioro",
            "declive",
            "problema",
            "riesgo",
        ]

        pos_hits = 0
        neg_hits = 0
        # revisar noticias de los top 5 candidatos si existen
        top_check = [t for t, _ in (result.ranked_candidates or [])][:5]
        for ticker in top_check:
            try:
                news_list = load_news(ticker) or []
                if not news_list:
                    continue
                nr = assemble_news_relevance_analysis(news_list)
                relevant = nr.supporting_metrics.get("relevant_news") if nr and nr.supporting_metrics else []
                for item in relevant:
                    text = f"{item.get('title','')} {item.get('summary','')}".lower()
                    for tok in positive_tokens:
                        if tok in text:
                            pos_hits += 1
                    for tok in negative_tokens:
                        if tok in text:
                            neg_hits += 1
            except Exception:
                continue

        if pos_hits + neg_hits > 0:
            pct = (pos_hits / (pos_hits + neg_hits)) * 100.0
            label = "positivo" if pos_hits > neg_hits else ("negativo" if neg_hits > pos_hits else "neutral")
            lines.append(f"Sentimiento estimado del mercado: {pct:.1f}% positivo ({label})")
        else:
            lines.append("Sentimiento estimado del mercado: n/d (sin noticias relevantes)")
    except Exception:
        # no bloquear la salida si falla el cálculo de sentimiento
        pass

    lines.append("")
    lines.append("Ranking de candidatos:")
    if result.ranked_candidates:
        for idx, (ticker, score) in enumerate(result.ranked_candidates, start=1):
            lines.append(f"  {idx}. {ticker}: score={score:.4f}")
    else:
        lines.append("  (sin candidatos disponibles)")

    if result.ai_summary:
        lines.append("")
        lines.append("Resumen de IA:")
        lines.append(result.ai_summary)

    if result.actions:
        lines.append("")
        lines.append("Acciones sugeridas:")
        for action in result.actions:
            buy_price = (
                f"{action.buy_price:.2f}" if action.buy_price is not None else "n/d"
            )
            sell_price = (
                f"{action.sell_price:.2f}" if action.sell_price is not None else "n/d"
            )
            current_price = (
                f"{action.current_price:.2f}"
                if action.current_price is not None
                else "n/d"
            )
            target_price = (
                f"{action.target_price:.2f}"
                if action.target_price is not None
                else "n/d"
            )
            pnl_text = (
                f", pnl={action.unrealized_pnl_pct:.1%}"
                if action.unrealized_pnl_pct is not None
                else ""
            )
            shares_text = (
                f", acciones sugeridas={action.suggested_shares}"
                if action.suggested_shares is not None
                else ""
            )
            lines.append(
                f"  - {action.ticker}: {action.action.upper()} | acciones actuales: {action.held_shares:g} | precio actual: {current_price} | objetivo: {target_price} | umbral compra (objetivo -5%): {buy_price} | umbral venta (objetivo +5%): {sell_price}{pnl_text}{shares_text}"
            )
            lines.append(f"    {action.reason}")

    return "\n".join(lines).rstrip("\n")


def format_watchlist_run_result(result: WatchlistRunResult) -> str:
    """Formatea un `WatchlistRunResult` como texto simple para consola.

    Cubre la tarea "Implementar ese comando reutilizando el flujo de la
    Fase 8, incorporando la detección de cambios" (TASKS.md, Fase 9,
    "Orquestador y CLI"), en su parte de presentación en consola. Además
    de lo ya implementado en Fase 8 (contenido de cada empresa vía
    `format_research_result`, rutas de reportes generados, mensaje
    explícito si la watchlist está vacía), esta tarea agrega, para cada
    empresa, una sección **"Cambios desde la última ejecución:"** con las
    descripciones ya generadas por
    `investmentops.core.change_detection.mark_changes` (Fase 9), o un
    mensaje explícito si no se detectó ningún cambio (incluyendo el caso
    de no tener ningún histórico previo con el que comparar — mismo
    criterio de "no confundir ausencia de base con ausencia de cambios"
    ya aplicado por `mark_changes`).

    Parameters
    ----------
    result:
        El `WatchlistRunResult` ya obtenido (típicamente la salida de
        `investmentops.core.orchestrator.run_watchlist`).

    Returns
    -------
    str
        Texto plano, multilínea, listo para imprimirse en consola. Si la
        watchlist estaba vacía, lo indica explícitamente en vez de
        devolver una cadena vacía sin contexto.
    """
    if not result.tickers:
        return "La watchlist está vacía; no hay ninguna empresa que re-investigar."

    blocks: list[str] = []
    for research_result, paths, change_summary in zip(
        result.results, result.report_paths, result.change_summaries
    ):
        block_lines = [format_research_result(research_result)]
        block_lines.append("")
        block_lines.append("Cambios desde la última ejecución:")
        if change_summary.has_changes:
            for description in change_summary.descriptions:
                block_lines.append(f"  - {description}")
        else:
            block_lines.append(
                "  (sin cambios detectados, o sin histórico previo con el que comparar)"
            )
        if paths:
            block_lines.append("")
            block_lines.append("Reportes generados:")
            for path in paths:
                block_lines.append(f"  - {path}")
        blocks.append("\n".join(block_lines))

    separator = "\n" + ("=" * 40) + "\n"
    return separator.join(blocks).rstrip("\n")