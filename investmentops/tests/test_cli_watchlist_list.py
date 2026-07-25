# investmentops/tests/test_cli_watchlist_list.py
"""Pruebas para el subcomando `watchlist list` de la CLI
(investmentops.cli.build_parser/parse_args/dispatch/format_watchlist).

Cubre la tarea "Implementar el comando para listar la watchlist actual"
(TASKS.md, Fase 8, "CLI"), sobre la sintaxis ya fijada en
`investmentops/cli/WATCHLIST_CLI.md`. No prueba de nuevo `list_watchlist`
en detalle (ya cubierta en `test_data_layer_watchlist.py`): usa un
`config` explícito para no depender de un `config.local.toml` real en
disco. Sigue el mismo patrón ya usado en `test_cli_watchlist_add.py`/
`test_cli_watchlist_remove.py`.
"""

from pathlib import Path

from investmentops.cli import build_parser, dispatch, format_watchlist, parse_args


# --- Parseo --------------------------------------------------------------


def test_parse_args_watchlist_list_returns_command_and_action() -> None:
    args = parse_args(["watchlist", "list"])

    assert args.command == "watchlist"
    assert args.watchlist_action == "list"


def test_watchlist_list_subparser_is_registered() -> None:
    parser = build_parser()
    watchlist_parser = parser._subparsers._group_actions[0].choices["watchlist"]
    watchlist_subparsers_action = watchlist_parser._subparsers._group_actions[0]

    assert "list" in watchlist_subparsers_action.choices


def test_watchlist_add_and_remove_subparsers_still_registered_alongside_list() -> None:
    """Regresión: agregar `list` no debe afectar las acciones `add`/`remove`
    ya existentes."""
    parser = build_parser()
    watchlist_parser = parser._subparsers._group_actions[0].choices["watchlist"]
    watchlist_subparsers_action = watchlist_parser._subparsers._group_actions[0]

    assert "add" in watchlist_subparsers_action.choices
    assert "remove" in watchlist_subparsers_action.choices


def test_parse_args_watchlist_list_has_no_ticker_attribute() -> None:
    args = parse_args(["watchlist", "list"])

    assert not hasattr(args, "ticker")


def test_parse_args_watchlist_list_rejects_unexpected_argument() -> None:
    import pytest

    with pytest.raises(SystemExit):
        parse_args(["watchlist", "list", "AAPL"])


# --- dispatch --------------------------------------------------------------


def test_dispatch_watchlist_list_returns_current_tickers(tmp_path: Path) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}
    dispatch(parse_args(["watchlist", "add", "AAPL"]), config=config)
    dispatch(parse_args(["watchlist", "add", "MSFT"]), config=config)

    result = dispatch(parse_args(["watchlist", "list"]), config=config)

    assert result == ["AAPL", "MSFT"]


def test_dispatch_watchlist_list_returns_empty_list_when_no_watchlist(
    tmp_path: Path,
) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}

    result = dispatch(parse_args(["watchlist", "list"]), config=config)

    assert result == []


def test_dispatch_watchlist_list_reflects_removals(tmp_path: Path) -> None:
    config = {"watchlist": {"path": str(tmp_path / "watchlist.json")}}
    dispatch(parse_args(["watchlist", "add", "AAPL"]), config=config)
    dispatch(parse_args(["watchlist", "add", "MSFT"]), config=config)
    dispatch(parse_args(["watchlist", "remove", "AAPL"]), config=config)

    result = dispatch(parse_args(["watchlist", "list"]), config=config)

    assert result == ["MSFT"]


def test_dispatch_watchlist_list_does_not_modify_the_file(tmp_path: Path) -> None:
    watchlist_path = tmp_path / "watchlist.json"
    config = {"watchlist": {"path": str(watchlist_path)}}
    dispatch(parse_args(["watchlist", "add", "AAPL"]), config=config)
    original_mtime = watchlist_path.stat().st_mtime_ns

    dispatch(parse_args(["watchlist", "list"]), config=config)

    assert watchlist_path.stat().st_mtime_ns == original_mtime


# --- format_watchlist (regresión, mismo formateador que add/remove) --------


def test_format_watchlist_after_list_indicates_empty_explicitly() -> None:
    output = format_watchlist([])

    assert "La watchlist está vacía." in output


def test_format_watchlist_after_list_shows_all_tickers_in_order() -> None:
    output = format_watchlist(["AAPL", "MSFT", "GOOGL"])

    assert output.index("AAPL") < output.index("MSFT") < output.index("GOOGL")