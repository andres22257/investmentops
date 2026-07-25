# investmentops/tests/test_data_layer_watchlist.py
"""Pruebas para agregar/quitar un ticker de la watchlist local
(investmentops.data_layer.watchlist.add_to_watchlist /
remove_from_watchlist).

Cubre las tareas "Implementar la función para agregar un ticker a la
watchlist local" e "Implementar la función para quitar un ticker de la
watchlist local" (TASKS.md, Fase 8, "Capa de datos"), sobre la
estructura ya decidida en
`investmentops/data_layer/WATCHLIST_MODEL.md`. No prueba todavía listar
tickers: es la tarea separada y siguiente de la misma sección.
"""

import json
from pathlib import Path

import pytest
from investmentops.data_layer.watchlist import (
    WatchlistError,
    add_to_watchlist,
    list_watchlist,
    remove_from_watchlist,
)
from investmentops.data_layer.watchlist import (
    WatchlistError,
    add_to_watchlist,
    remove_from_watchlist,
)


def test_add_creates_file_with_single_ticker(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"

    result = add_to_watchlist("AAPL", watchlist_path=file_path)

    assert result == ["AAPL"]
    with file_path.open() as f:
        data = json.load(f)
    assert data == {"tickers": ["AAPL"]}


def test_add_normalizes_ticker_to_uppercase(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"

    result = add_to_watchlist("aapl", watchlist_path=file_path)

    assert result == ["AAPL"]


def test_add_appends_to_existing_tickers_preserving_order(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    add_to_watchlist("AAPL", watchlist_path=file_path)

    result = add_to_watchlist("MSFT", watchlist_path=file_path)

    assert result == ["AAPL", "MSFT"]


def test_add_is_idempotent_for_already_present_ticker(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    add_to_watchlist("AAPL", watchlist_path=file_path)

    result = add_to_watchlist("aapl", watchlist_path=file_path)

    assert result == ["AAPL"]
    with file_path.open() as f:
        data = json.load(f)
    assert data == {"tickers": ["AAPL"]}


def test_add_creates_parent_directory_if_missing(tmp_path: Path) -> None:
    file_path = tmp_path / "nested" / "watchlist.json"

    add_to_watchlist("AAPL", watchlist_path=file_path)

    assert file_path.is_file()


def test_add_rejects_empty_ticker(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"

    with pytest.raises(WatchlistError, match="no puede estar vacío"):
        add_to_watchlist("   ", watchlist_path=file_path)


def test_add_reads_path_from_config_when_not_given_explicitly(tmp_path: Path) -> None:
    config = {"watchlist": {"path": str(tmp_path / "from_config" / "watchlist.json")}}

    result = add_to_watchlist("AAPL", config=config)

    assert result == ["AAPL"]
    assert (tmp_path / "from_config" / "watchlist.json").is_file()


def test_watchlist_error_is_a_runtime_error() -> None:
    assert issubclass(WatchlistError, RuntimeError)


def test_add_raises_when_existing_file_is_corrupted(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    file_path.write_text("not valid json")

    with pytest.raises(WatchlistError, match="No se pudo leer"):
        add_to_watchlist("AAPL", watchlist_path=file_path)


def test_add_raises_when_existing_file_is_missing_tickers_key(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    file_path.write_text(json.dumps({"unexpected": []}))

    with pytest.raises(WatchlistError, match="no tiene la clave 'tickers'"):
        add_to_watchlist("AAPL", watchlist_path=file_path)


# --- remove_from_watchlist -----------------------------------------------


def test_remove_removes_existing_ticker(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    add_to_watchlist("AAPL", watchlist_path=file_path)
    add_to_watchlist("MSFT", watchlist_path=file_path)

    result = remove_from_watchlist("AAPL", watchlist_path=file_path)

    assert result == ["MSFT"]
    with file_path.open() as f:
        data = json.load(f)
    assert data == {"tickers": ["MSFT"]}


def test_remove_normalizes_ticker_to_uppercase(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    add_to_watchlist("AAPL", watchlist_path=file_path)

    result = remove_from_watchlist("aapl", watchlist_path=file_path)

    assert result == []


def test_remove_preserves_order_of_remaining_tickers(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    add_to_watchlist("AAPL", watchlist_path=file_path)
    add_to_watchlist("MSFT", watchlist_path=file_path)
    add_to_watchlist("GOOGL", watchlist_path=file_path)

    result = remove_from_watchlist("MSFT", watchlist_path=file_path)

    assert result == ["AAPL", "GOOGL"]


def test_remove_is_idempotent_for_absent_ticker(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    add_to_watchlist("AAPL", watchlist_path=file_path)

    result = remove_from_watchlist("MSFT", watchlist_path=file_path)

    assert result == ["AAPL"]


def test_remove_does_not_raise_when_file_does_not_exist(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"

    result = remove_from_watchlist("AAPL", watchlist_path=file_path)

    assert result == []
    assert not file_path.exists()


def test_remove_does_not_rewrite_file_when_ticker_absent(tmp_path: Path) -> None:
    """Si el ticker no está presente, no debe reescribirse el archivo
    (sin efecto de E/S innecesario)."""
    file_path = tmp_path / "watchlist.json"
    add_to_watchlist("AAPL", watchlist_path=file_path)
    original_mtime = file_path.stat().st_mtime_ns

    remove_from_watchlist("MSFT", watchlist_path=file_path)

    assert file_path.stat().st_mtime_ns == original_mtime


def test_remove_rejects_empty_ticker(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"

    with pytest.raises(WatchlistError, match="no puede estar vacío"):
        remove_from_watchlist("   ", watchlist_path=file_path)


def test_remove_reads_path_from_config_when_not_given_explicitly(tmp_path: Path) -> None:
    config = {"watchlist": {"path": str(tmp_path / "from_config" / "watchlist.json")}}
    add_to_watchlist("AAPL", config=config)

    result = remove_from_watchlist("AAPL", config=config)

    assert result == []


def test_remove_raises_when_existing_file_is_corrupted(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    file_path.write_text("not valid json")

    with pytest.raises(WatchlistError, match="No se pudo leer"):
        remove_from_watchlist("AAPL", watchlist_path=file_path)


def test_remove_raises_when_existing_file_is_missing_tickers_key(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    file_path.write_text(json.dumps({"unexpected": []}))

    with pytest.raises(WatchlistError, match="no tiene la clave 'tickers'"):
        remove_from_watchlist("AAPL", watchlist_path=file_path)
# --- list_watchlist --------------------------------------------------------


def test_list_returns_empty_list_when_file_does_not_exist(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"

    result = list_watchlist(watchlist_path=file_path)

    assert result == []


def test_list_returns_tickers_in_insertion_order(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    add_to_watchlist("AAPL", watchlist_path=file_path)
    add_to_watchlist("MSFT", watchlist_path=file_path)
    add_to_watchlist("GOOGL", watchlist_path=file_path)

    result = list_watchlist(watchlist_path=file_path)

    assert result == ["AAPL", "MSFT", "GOOGL"]


def test_list_reflects_removals(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    add_to_watchlist("AAPL", watchlist_path=file_path)
    add_to_watchlist("MSFT", watchlist_path=file_path)
    remove_from_watchlist("AAPL", watchlist_path=file_path)

    result = list_watchlist(watchlist_path=file_path)

    assert result == ["MSFT"]


def test_list_does_not_modify_the_file(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    add_to_watchlist("AAPL", watchlist_path=file_path)
    original_mtime = file_path.stat().st_mtime_ns

    list_watchlist(watchlist_path=file_path)

    assert file_path.stat().st_mtime_ns == original_mtime


def test_list_reads_path_from_config_when_not_given_explicitly(tmp_path: Path) -> None:
    config = {"watchlist": {"path": str(tmp_path / "from_config" / "watchlist.json")}}
    add_to_watchlist("AAPL", config=config)
    add_to_watchlist("MSFT", config=config)

    result = list_watchlist(config=config)

    assert result == ["AAPL", "MSFT"]


def test_list_raises_when_existing_file_is_corrupted(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    file_path.write_text("not valid json")

    with pytest.raises(WatchlistError, match="No se pudo leer"):
        list_watchlist(watchlist_path=file_path)


def test_list_raises_when_existing_file_is_missing_tickers_key(tmp_path: Path) -> None:
    file_path = tmp_path / "watchlist.json"
    file_path.write_text(json.dumps({"unexpected": []}))

    with pytest.raises(WatchlistError, match="no tiene la clave 'tickers'"):
        list_watchlist(watchlist_path=file_path)        