# investmentops/tests/test_cli_watchlist_add.py
"""Pruebas para el subcomando `watchlist add` de la CLI
(investmentops.cli.build_parser/parse_args/dispatch/format_watchlist).

Cubre la tarea "Implementar el comando para agregar una empresa a la
watchlist" (TASKS.md, Fase 8, "CLI"), sobre la sintaxis ya fijada en
`investmentops/cli/WATCHLIST_CLI.md`. No prueba de nuevo
`add_to_watchlist` en detalle (ya cubierta en
`test_data_layer_watchlist.py`): usa un `watchlist_path` explícito para
no depender de un `config.local.toml` real en disco.
"""

from pathlib import Path

import pytest

from investmentops.cli import build_parser, dispatch, format_watchlist, parse_args


# --- Parseo --------------------------------------------------------------


def test_parse_args_watchlist_add_returns_command_action_and_ticker() -> None:
    args = parse_args(["watchlist", "add", "AAPL"])

    assert args.command == "watchlist"
    assert args.watchlist_action == "add"
    assert args.ticker == "AAPL"


def test_watchlist_subparser_is_registered() -> None:
    parser = build_parser()
    subparsers_action = parser._subparsers._group_actions[0]

    assert "watchlist" in subparsers_action.choices


def test_watchlist_add_subparser_is_registered() -> None:
    parser = build_parser()
    watchlist_parser = parser._subparsers._group_actions[0].choices["watchlist"]
    watchlist_subparsers_action = watchlist_parser._subparsers._group_actions[0]

    assert "add" in watchlist_subparsers_action.choices


def test_parse_args_watchlist_requires_an_action() -> None:
    with pytest.raises(SystemExit):
        parse_args(["watchlist"])


def test_parse_args_watchlist_add_requires_ticker() -> None:
    with pytest.raises(SystemExit):
        parse_args(["watchlist", "add"])


def test_parse_args_watchlist_add_rejects_empty_ticker() -> None:
    with pytest.raises(SystemExit):
        parse_args(["watchlist", "add", "   "])


def test_parse_args_watchlist_add_does_not_normalize_ticker() -> None:
    args = parse_args(["watchlist", "add", "ecopetrol.cl"])

    assert args.ticker == "ecopetrol.cl"


# --- dispatch --------------------------------------------------------------


def test_dispatch_adds_ticker_and_returns_updated_list(tmp_path: Path) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}
    args = parse_args(["watchlist", "add", "AAPL"])

    result = dispatch(args, config=config)

    assert result == ["AAPL"]


def test_dispatch_watchlist_add_is_idempotent(tmp_path: Path) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}
    dispatch(parse_args(["watchlist", "add", "AAPL"]), config=config)

    result = dispatch(parse_args(["watchlist", "add", "aapl"]), config=config)

    assert result == ["AAPL"]


def test_dispatch_watchlist_add_appends_preserving_order(tmp_path: Path) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}
    dispatch(parse_args(["watchlist", "add", "AAPL"]), config=config)

    result = dispatch(parse_args(["watchlist", "add", "MSFT"]), config=config)

    assert result == ["AAPL", "MSFT"]


def test_dispatch_raises_value_error_for_unknown_watchlist_action() -> None:
    import argparse

    fake_args = argparse.Namespace(command="watchlist", watchlist_action="unknown")

    with pytest.raises(ValueError, match="Acción de watchlist desconocida"):
        dispatch(fake_args)


# --- format_watchlist --------------------------------------------------------


def test_format_watchlist_indicates_explicitly_when_empty() -> None:
    output = format_watchlist([])

    assert output.strip() != ""
    assert "La watchlist está vacía." in output


def test_format_watchlist_lists_all_tickers() -> None:
    output = format_watchlist(["AAPL", "MSFT"])

    assert "AAPL" in output
    assert "MSFT" in output
    assert output.index("AAPL") < output.index("MSFT")