# investmentops/tests/test_cli_watchlist_remove.py
"""Pruebas para el subcomando `watchlist remove` de la CLI
(investmentops.cli.build_parser/parse_args/dispatch/format_watchlist).

Cubre la tarea "Implementar el comando para quitar una empresa de la
watchlist" (TASKS.md, Fase 8, "CLI"), sobre la sintaxis ya fijada en
`investmentops/cli/WATCHLIST_CLI.md`. No prueba de nuevo
`remove_from_watchlist` en detalle (ya cubierta en
`test_data_layer_watchlist.py`): usa un `watchlist_path`/`config`
explícito para no depender de un `config.local.toml` real en disco.
Sigue el mismo patrón ya usado en `test_cli_watchlist_add.py`.
"""

from pathlib import Path

import pytest

from investmentops.cli import build_parser, dispatch, format_watchlist, parse_args


# --- Parseo --------------------------------------------------------------


def test_parse_args_watchlist_remove_returns_command_action_and_ticker() -> None:
    args = parse_args(["watchlist", "remove", "AAPL"])

    assert args.command == "watchlist"
    assert args.watchlist_action == "remove"
    assert args.ticker == "AAPL"


def test_watchlist_remove_subparser_is_registered() -> None:
    parser = build_parser()
    watchlist_parser = parser._subparsers._group_actions[0].choices["watchlist"]
    watchlist_subparsers_action = watchlist_parser._subparsers._group_actions[0]

    assert "remove" in watchlist_subparsers_action.choices


def test_watchlist_add_subparser_still_registered_alongside_remove() -> None:
    """Regresión: agregar `remove` no debe afectar la acción `add` ya
    existente."""
    parser = build_parser()
    watchlist_parser = parser._subparsers._group_actions[0].choices["watchlist"]
    watchlist_subparsers_action = watchlist_parser._subparsers._group_actions[0]

    assert "add" in watchlist_subparsers_action.choices


def test_parse_args_watchlist_remove_requires_ticker() -> None:
    with pytest.raises(SystemExit):
        parse_args(["watchlist", "remove"])


def test_parse_args_watchlist_remove_rejects_empty_ticker() -> None:
    with pytest.raises(SystemExit):
        parse_args(["watchlist", "remove", "   "])


def test_parse_args_watchlist_remove_does_not_normalize_ticker() -> None:
    args = parse_args(["watchlist", "remove", "ecopetrol.cl"])

    assert args.ticker == "ecopetrol.cl"


# --- dispatch --------------------------------------------------------------


def test_dispatch_removes_existing_ticker_and_returns_updated_list(
    tmp_path: Path,
) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}
    dispatch(parse_args(["watchlist", "add", "AAPL"]), config=config)
    dispatch(parse_args(["watchlist", "add", "MSFT"]), config=config)

    result = dispatch(parse_args(["watchlist", "remove", "AAPL"]), config=config)

    assert result == ["MSFT"]


def test_dispatch_watchlist_remove_is_idempotent_for_absent_ticker(
    tmp_path: Path,
) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}
    dispatch(parse_args(["watchlist", "add", "AAPL"]), config=config)

    result = dispatch(parse_args(["watchlist", "remove", "MSFT"]), config=config)

    assert result == ["AAPL"]


def test_dispatch_watchlist_remove_normalizes_ticker_to_uppercase(
    tmp_path: Path,
) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}
    dispatch(parse_args(["watchlist", "add", "AAPL"]), config=config)

    result = dispatch(parse_args(["watchlist", "remove", "aapl"]), config=config)

    assert result == []


def test_dispatch_watchlist_remove_from_empty_watchlist_returns_empty_list(
    tmp_path: Path,
) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}

    result = dispatch(parse_args(["watchlist", "remove", "AAPL"]), config=config)

    assert result == []


# --- format_watchlist (regresión, mismo formateador que `add`) --------------


def test_format_watchlist_after_remove_indicates_empty_explicitly() -> None:
    output = format_watchlist([])

    assert "La watchlist está vacía." in output


def test_format_watchlist_after_remove_lists_remaining_tickers() -> None:
    output = format_watchlist(["MSFT"])

    assert "MSFT" in output