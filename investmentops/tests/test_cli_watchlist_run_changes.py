# investmentops/tests/test_cli_watchlist_run_changes.py
"""Pruebas para la presentación de la detección de cambios en la salida
de consola de `watchlist run`
(investmentops.cli.format_watchlist_run_result).

Cubre la tarea "Implementar ese comando reutilizando el flujo de la Fase
8, incorporando la detección de cambios" (TASKS.md, Fase 9, "Orquestador
y CLI"), en su parte de presentación en consola. No prueba de nuevo
`run_watchlist` en detalle (ya cubierto en
`test_core_orchestrator_watchlist_changes.py`): construye directamente un
`WatchlistRunResult` con `change_summaries` ya calculados.
"""

from datetime import datetime, timezone

from investmentops.cli import format_watchlist_run_result
from investmentops.core.change_detection import ChangeSummary
from investmentops.core.orchestrator import WatchlistRunResult
from investmentops.core.research_result import ResearchResult
from investmentops.data_layer import Company


def _empty_research_result(ticker: str) -> ResearchResult:
    return ResearchResult(
        company=Company(ticker=ticker, name="", sector="", market=""),
        analysis_results=[],
        failures=[],
        generated_at=datetime.now(timezone.utc),
    )


def test_format_includes_changes_section_with_descriptions() -> None:
    result = WatchlistRunResult(
        tickers=["AAPL"],
        results=[_empty_research_result("AAPL")],
        report_paths=[[]],
        change_summaries=[
            ChangeSummary(
                has_changes=True,
                descriptions=[
                    "Se encontraron 1 noticia nueva desde la última ejecución."
                ],
            )
        ],
    )

    output = format_watchlist_run_result(result)

    assert "Cambios desde la última ejecución:" in output
    assert "Se encontraron 1 noticia nueva desde la última ejecución." in output


def test_format_indicates_no_changes_explicitly() -> None:
    result = WatchlistRunResult(
        tickers=["AAPL"],
        results=[_empty_research_result("AAPL")],
        report_paths=[[]],
        change_summaries=[ChangeSummary(has_changes=False, descriptions=[])],
    )

    output = format_watchlist_run_result(result)

    assert "sin cambios detectados" in output.lower()


def test_format_shows_changes_before_reports_section() -> None:
    result = WatchlistRunResult(
        tickers=["AAPL"],
        results=[_empty_research_result("AAPL")],
        report_paths=[["reports/AAPL.md"]],
        change_summaries=[ChangeSummary(has_changes=False, descriptions=[])],
    )

    output = format_watchlist_run_result(result)

    assert output.index("Cambios desde la última ejecución:") < output.index(
        "Reportes generados:"
    )


def test_format_empty_watchlist_still_returns_explicit_message() -> None:
    result = WatchlistRunResult(
        tickers=[], results=[], report_paths=[], change_summaries=[]
    )

    output = format_watchlist_run_result(result)

    assert "La watchlist está vacía" in output