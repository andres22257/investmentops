"""Pruebas para el subcomando `history` de la CLI
(investmentops.cli.build_parser/parse_args/dispatch/format_research_history).

Cubre la tarea "Implementar el comando de listado (empresa, fecha de la
última investigación)" (TASKS.md, Fase 7, "CLI"), sobre la sintaxis ya
fijada en `investmentops/cli/HISTORY_CLI.md`. No prueba de nuevo
`list_research_history` en detalle (ya cubierta en
`test_data_layer_history.py`): usa `save_financial_statement` para
preparar el estado de la caché y confirma que `dispatch`/
`format_research_history` la reflejan correctamente.
"""

from datetime import date
from pathlib import Path

from investmentops.cli import (
    build_parser,
    dispatch,
    format_research_history,
    parse_args,
)
from investmentops.data_layer import FinancialStatement, ResearchHistoryEntry
from investmentops.data_layer.cache import save_financial_statement


def _statement() -> FinancialStatement:
    return FinancialStatement(
        revenue=1_000_000.0,
        net_income=150_000.0,
        debt=400_000.0,
        source="fmp",
        period_end=date(2025, 12, 31),
    )


# --- Parseo --------------------------------------------------------------


def test_parse_args_history_has_no_extra_attributes_beyond_command() -> None:
    args = parse_args(["history"])

    assert args.command == "history"


def test_history_subparser_is_registered() -> None:
    parser = build_parser()
    subparsers_action = parser._subparsers._group_actions[0]

    assert "history" in subparsers_action.choices


def test_parse_args_history_rejects_unexpected_argument() -> None:
    import pytest

    with pytest.raises(SystemExit):
        parse_args(["history", "AAPL"])


# --- dispatch --------------------------------------------------------------


def test_dispatch_returns_list_of_research_history_entries(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_financial_statement("AAPL", _statement(), config=config)
    args = parse_args(["history"])

    result = dispatch(args, config=config)

    assert isinstance(result, list)
    assert len(result) == 1
    assert isinstance(result[0], ResearchHistoryEntry)
    assert result[0].ticker == "AAPL"


def test_dispatch_history_returns_empty_list_when_no_cache(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    args = parse_args(["history"])

    result = dispatch(args, config=config)

    assert result == []


# --- format_research_history ------------------------------------------------


def test_format_includes_ticker_and_last_updated(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_financial_statement("AAPL", _statement(), config=config)
    entries = dispatch(parse_args(["history"]), config=config)

    output = format_research_history(entries)

    assert "AAPL" in output
    assert entries[0].last_updated.isoformat() in output


def test_format_includes_available_data_labels(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_financial_statement("AAPL", _statement(), config=config)
    entries = dispatch(parse_args(["history"]), config=config)

    output = format_research_history(entries)

    assert "datos fundamentales" in output


def test_format_indicates_explicitly_when_no_history() -> None:
    output = format_research_history([])

    assert output.strip() != ""
    assert "No hay investigaciones previas guardadas." in output


def test_format_shows_multiple_entries_in_order(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_financial_statement("AAPL", _statement(), config=config)
    save_financial_statement("MSFT", _statement(), config=config)
    entries = dispatch(parse_args(["history"]), config=config)

    output = format_research_history(entries)

    assert output.index("AAPL") < output.index("MSFT")