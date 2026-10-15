# investmentops/__main__.py
"""Punto de entrada de la CLI: `python -m investmentops`.

Conecta las piezas ya implementadas en `investmentops.cli`: `parse_args`,
`dispatch` y `format_research_result`/`format_research_history`/
`format_research_detail`/`format_watchlist`/`format_watchlist_run_result`
(traducción del resultado obtenido a texto simple para consola).

Cubre seis tareas:

- Fase 1, "CLI": "Implementar mensajes de error legibles en consola ante
  fallos del flujo."
- Fase 2, "Orquestador y CLI": "Implementar el mensaje final en consola
  indicando dónde quedaron guardados los reportes generados."
- Fase 7, "CLI": "Implementar el comando de listado..." — `main()`
  reconoce cuando `dispatch(args)` devuelve una `list[ResearchHistoryEntry]`
  (subcomando `history`), imprimiendo `format_research_history(...)`.
- Fase 7, "CLI": "Implementar el comando de detalle..." — `main()`
  reconoce el subcomando `detail` vía `args.command == "detail"`.
- Fase 8, "CLI": "Implementar el comando para agregar una empresa a la
  watchlist." — `main()` reconoce `args.command == "watchlist"`,
  imprimiendo `format_watchlist(dispatch_result)` en vez de
  `format_research_result(...)`.
- Fase 8, "CLI": "Implementar ese comando [watchlist run], reutilizando
  el orquestador existente para cada ticker de la lista." (esta tarea)
  — dentro de `args.command == "watchlist"`, `main()` ahora distingue
  además `args.watchlist_action == "run"` de `"add"`/`"remove"`/`"list"`:
  las tres primeras devuelven `list[str]` (se imprime con
  `format_watchlist`), mientras que `"run"` devuelve un
  `WatchlistRunResult` (se imprime con `format_watchlist_run_result`,
  ya que ambos formateadores esperan formas de dato distintas).

## Distinción de tipo de resultado devuelto por `dispatch` (`main()`)

Desde que `dispatch` puede devolver varios tipos según el subcomando
(`ResearchResult`, `tuple[ResearchResult, list[Path]]`,
`ComparisonResult`, `list[ResearchHistoryEntry]`, `ResearchDetail | None`,
`list[str]`, `WatchlistRunResult`), `main()` distingue cada caso **por
`args.command`** (y, dentro de `"watchlist"`, por `args.watchlist_action`),
no solo por `isinstance`: tanto `"history"` como `"watchlist"`
(`add`/`remove`/`list`) devuelven un `list` de Python genérico, por lo
que un `isinstance(dispatch_result, list)` no basta para diferenciarlos
entre sí, ni para distinguir `"run"` (que devuelve `WatchlistRunResult`,
no `list`) del resto de acciones de `watchlist`.

1. **`args.command == "history"`**: imprime `format_research_history(...)`.
2. **`args.command == "detail"`**: imprime
   `format_research_detail(args.ticker, dispatch_result)`.
3. **`args.command == "watchlist"`**: si `args.watchlist_action ==
   "run"` (esta tarea), imprime `format_watchlist_run_result(dispatch_result)`;
   en cualquier otro caso (`add`/`remove`/`list`), imprime
   `format_watchlist(dispatch_result)`.
4. **`tuple[ResearchResult, list[Path]]`** (`investigate` con
   `--format`): se separan `result`/`report_paths`.
5. **`ResearchResult`** a secas (`investigate` sin `--format`):
   `report_paths` queda vacío.

El caso `ComparisonResult` (subcomando `compare`) sigue sin estar
cubierto por `main()` (tarea separada y pendiente de "Reportes").

## `main(argv=None) -> int`

Sin cambios en su estructura general respecto a versiones anteriores.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Sequence

from investmentops.cli import (
    collect_portfolio_report_paths,
    dispatch,
    format_research_detail,
    format_research_history,
    format_research_result,
    format_watchlist,
    format_watchlist_run_result,
    parse_args,
)
from investmentops.config import ConfigError


def _safe_expectations_summary(candidates) -> str | None:
    """Genera el resumen de IA de expectativas sin tumbar el comando si falla."""
    try:
        from investmentops.expectations import summarize_expectations_with_ai

        return summarize_expectations_with_ai(candidates)
    except Exception:
        return None


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecuta el flujo completo de la CLI y devuelve el código de salida.

    Parameters
    ----------
    argv:
        Lista de argumentos de la CLI (sin el nombre del programa). Si
        no se indica, `argparse` toma `sys.argv[1:]` por defecto.

    Returns
    -------
    int
        `0` si el flujo se completó, `1` si `config.local.toml` no se
        pudo cargar (`ConfigError`).

    Raises
    ------
    SystemExit
        Si `argv` contiene argumentos inválidos: comportamiento estándar
        de `argparse`, no capturado por esta función.
    """
    args = parse_args(argv)

    try:
        dispatch_output_dir = (
            getattr(args, "output_dir", None)
            or ("reports" if args.command == "investigate" else None)
        )
        dispatch_result = dispatch(args, output_dir=dispatch_output_dir)
    except ConfigError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return 1

    if args.command == "history":
        print(format_research_history(dispatch_result))
        return 0

    if args.command == "detail":
        print(format_research_detail(args.ticker, dispatch_result))
        return 0

    if args.command == "watchlist":
        if args.watchlist_action == "run":
            print(format_watchlist_run_result(dispatch_result))
        else:
            print(format_watchlist(dispatch_result))
        return 0

    if args.command == "monitor":
        from investmentops.monitor import format_monitor_results

        print(format_monitor_results(dispatch_result))
        return 0

    if args.command == "news-trading":
        if isinstance(dispatch_result, dict):
            from investmentops.news_trading import render_news_trading_report, save_news_trading_report

            report = render_news_trading_report(
                dispatch_result.get("ticker", "UNKNOWN"),
                ai_summary=dispatch_result.get("summary"),
                events=dispatch_result.get("news") or [],
                technical_snapshot=dispatch_result.get("technical_snapshot") or {},
                technical_snapshots=dispatch_result.get("technical_snapshots") or {},
                news_observed_count=dispatch_result.get("news_observed_count"),
                provider_status=dispatch_result.get("provider_status"),
            )
            print(report)
            report_path = save_news_trading_report(
                report,
                output_dir=getattr(args, "output_dir", "reports") or "reports",
            )
            print()
            print(f"Reporte guardado en: {report_path}")
            return 0
        print(dispatch_result)
        return 0

    if args.command in {"momentum-screener", "earnings-screener"}:
        if isinstance(dispatch_result, list):
            from investmentops.earnings_screener import (
                render_earnings_screener_report,
                summarize_earnings_screener_with_ai,
            )

            ai_summary = summarize_earnings_screener_with_ai(
                dispatch_result,
                risk_profile="aggressive",
                context_focus="corto plazo",
            )
            print(render_earnings_screener_report(dispatch_result, ai_summary=ai_summary))
            report_dir = getattr(args, "output_dir", "reports") or "reports"
            report_path = Path(report_dir) / "earnings_screener_report.md"
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(
                render_earnings_screener_report(dispatch_result, ai_summary=ai_summary),
                encoding="utf-8",
            )
            print()
            print(f"Reporte guardado en: {report_path}")
            return 0
        if dispatch_result is not None:
            from investmentops.earnings_screener import render_earnings_screener_detail

            print(render_earnings_screener_detail(dispatch_result))
            return 0
        print("No se encontraron datos suficientes para este screener.")
        return 0

    if args.command == "opportunity-screener":
        from investmentops.config import load_config
        from investmentops.opportunity_screener import (
            render_opportunity_report,
            summarize_opportunities_with_ai,
        )

        if isinstance(dispatch_result, list):
            try:
                ai_summary = summarize_opportunities_with_ai(
                    dispatch_result,
                    config=load_config(),
                )
            except Exception as exc:
                ai_summary = (
                    "## Decision\n\n"
                    "**NO TRADE**\n\n"
                    f"No se pudo generar la decision automatica ({type(exc).__name__})."
                )
            report = render_opportunity_report(
                dispatch_result,
                ai_summary=ai_summary,
            )
            print(report)
            report_dir = getattr(args, "output_dir", "reports") or "reports"
            report_path = Path(report_dir) / "opportunity_screener_report.md"
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(report, encoding="utf-8")
            print()
            print(f"Reporte guardado en: {report_path}")
            return 0
        if dispatch_result is not None:
            ai_summary = summarize_opportunities_with_ai(
                [dispatch_result],
                config=load_config(),
            )
            print(render_opportunity_report([dispatch_result], ai_summary=ai_summary))
        else:
            print("No se encontraron datos suficientes para este screener.")
        return 0

    if args.command == "expectations":
        from investmentops.expectations import (
            ExpectationsCandidate,
            format_expectations_candidate,
            render_expectations_report,
            summarize_expectations_with_ai,
        )
        from investmentops.config import load_config

        if isinstance(dispatch_result, ExpectationsCandidate):
            ai_summary = _safe_expectations_summary([dispatch_result])
            print(format_expectations_candidate(dispatch_result))
            if ai_summary:
                print()
                print(ai_summary)
            return 0
        if isinstance(dispatch_result, list):
            ai_summary = _safe_expectations_summary(dispatch_result)
            report = render_expectations_report(dispatch_result, ai_summary=ai_summary)
            print(report)
            report_dir = getattr(args, "output_dir", "reports") or "reports"
            report_path = Path(report_dir) / "expectations_report.md"
            report_path.parent.mkdir(parents=True, exist_ok=True)
            report_path.write_text(report, encoding="utf-8")
            print()
            print(f"Reporte guardado en: {report_path}")
            return 0
        print("No se encontraron datos suficientes para estimar expectativas.")
        return 0

    if args.command == "discover":
        # `dispatch` returns a simple string summary for discover
        print(dispatch_result)
        return 0

    if args.command == "portfolio":
        report_paths = collect_portfolio_report_paths(dispatch_result)
        if report_paths:
            print("Reportes generados:")
            for path in report_paths:
                print(f"  - {path}")
        else:
            print(
                "No se generaron archivos de reporte de portfolio.",
                file=sys.stderr,
            )
        return 0

    if args.command == "sector-scan":
        from investmentops.sector_scan import compare_with_portfolio, save_sector_scan_report

        comparison = None
        if getattr(args, "compare_portfolio", False):
            portfolio_argv = ["portfolio", "--universe", args.universe]
            if args.universe == "file":
                portfolio_argv.extend(["--file", args.file or "tickers_potential.txt"])
            elif args.universe == "market":
                portfolio_argv.extend(["--market", args.market])
            portfolio_args = parse_args(portfolio_argv)
            portfolio_result = dispatch(
                portfolio_args,
                output_dir=getattr(args, "output_dir", "reports") or "reports",
            )
            comparison = compare_with_portfolio(dispatch_result, portfolio_result)

        report = save_sector_scan_report(
            dispatch_result,
            output_dir=getattr(args, "output_dir", "reports") or "reports",
            comparison=comparison,
        )
        print(report.read_text(encoding="utf-8"))
        print()
        print(f"Reporte guardado en: {report}")
        return 0

    # `compare` returns a ComparisonResult (multiple ResearchResult).
    # Handle it explicitly so the CLI doesn't assume a single ResearchResult.
    from investmentops.core.orchestrator import ComparisonResult

    # Handle portfolio-review which returns a Path
    if isinstance(dispatch_result, Path):
        print(f"Reporte de review generado: {dispatch_result}")
        return 0

    if isinstance(dispatch_result, tuple):
        first_item = dispatch_result[0]
        if isinstance(first_item, ComparisonResult):
            comparison_result, report_paths = dispatch_result
            if args.format is not None:
                for idx, res in enumerate(comparison_result.results):
                    if idx:
                        print("\n" + ("=" * 40) + "\n")
                    print(format_research_result(res))
        else:
            result, report_paths = dispatch_result
            if args.format is not None:
                print(format_research_result(result))
    elif isinstance(dispatch_result, ComparisonResult):
        # Compatibilidad con invocaciones directas del orquestador.
        report_paths = []
        for idx, res in enumerate(dispatch_result.results):
            if idx:
                print("\n" + ("=" * 40) + "\n")
            print(format_research_result(res))
    else:
        result, report_paths = dispatch_result, []
        if args.command == "investigate" or args.format is not None:
            print(format_research_result(result))

    if report_paths:
        print()
        print("Reportes generados:")
        for path in report_paths:
            print(f"  - {path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())