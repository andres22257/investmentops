# investmentops/data_layer/watchlist.py
"""Persistencia local de la watchlist (lista de tickers de interés).

Cubre tres tareas de TASKS.md, Fase 8, "Capa de datos":

- "Implementar la función para agregar un ticker a la watchlist local."
  (`add_to_watchlist`, ya completada, ver PROGRESS.md).
- "Implementar la función para quitar un ticker de la watchlist local."
  (`remove_from_watchlist`, ya completada, ver PROGRESS.md).
- "Implementar la función para listar los tickers actuales en la
  watchlist." (`list_watchlist`, esta tarea).

Las tres viven sobre la estructura ya decidida en
`investmentops/data_layer/WATCHLIST_MODEL.md`: un único archivo JSON,
`watchlist.json`, con la forma `{"tickers": [...]}`, sin ningún dato de
portafolio ni metadato de frescura (a diferencia de la caché de datos
normalizados, ver `investmentops.data_layer.cache`, que usa un archivo
por ticker con `cached_at` por sección).

## Resolución de la ruta (`_resolve_watchlist_path`)

Mismo criterio de prioridad ya usado por `_resolve_cache_dir`
(`investmentops.data_layer.cache`) y `_resolve_output_dir`
(`investmentops.reports.markdown`): ruta explícita (útil sobre todo para
pruebas) -> `[watchlist].path` en la configuración ya cargada o en
`config.local.toml` -> `DEFAULT_WATCHLIST_PATH` (`"watchlist.json"`, en
la raíz del proyecto, mismo valor ya documentado en
`WATCHLIST_MODEL.md`).

## Agregar un ticker (`add_to_watchlist`, ya completada)

Lee la watchlist ya existente (o una lista vacía si el archivo todavía
no existe, ver `WATCHLIST_MODEL.md`: "watchlist vacía... es un estado
válido"), normaliza el ticker recibido a mayúsculas (mismo criterio ya
usado en toda la capa de datos, ver `FMPFundamentalsProvider.fetch`,
`investmentops.data_layer.cache`), y lo agrega **solo si no está ya
presente** (operación idempotente, ver `WATCHLIST_MODEL.md`: "agregar un
ticker ya presente no debe duplicarlo"), preservando el orden de
inserción existente. Devuelve la lista completa de tickers ya
actualizada, para que quien invoque la función pueda confirmar el estado
resultante sin tener que leer el archivo de nuevo.

## Quitar un ticker (`remove_from_watchlist`, ya completada)

Mismo patrón ya usado por `add_to_watchlist`, reutilizando sin
duplicarlas `_resolve_watchlist_path`/`_read_watchlist`/
`_write_watchlist`: lee la lista ya existente, normaliza el ticker
recibido a mayúsculas, y lo quita **solo si está presente** (operación
idempotente en el otro sentido: quitar un ticker que no estaba en la
lista no es un error), preservando el orden relativo de los tickers
restantes. Solo se reescribe el archivo si efectivamente hubo un cambio.

## Listar tickers (`list_watchlist`, esta tarea)

`list_watchlist` es la función de consulta pura: reutiliza sin
duplicarla `_read_watchlist` (la misma pieza de infraestructura ya usada
internamente por `add_to_watchlist`/`remove_from_watchlist`) para leer
el archivo ya resuelto por `_resolve_watchlist_path`, y devuelve la
lista de tickers tal cual está persistida (ya normalizada a mayúsculas
desde que se agregó cada ticker, en el mismo orden de inserción, ver
`WATCHLIST_MODEL.md`). No modifica el archivo bajo ninguna circunstancia
(a diferencia de `add_to_watchlist`/`remove_from_watchlist`, que sí
pueden escribir): es una lectura pura. Si el archivo todavía no existe
(watchlist nunca usada), `_read_watchlist` ya devuelve una lista vacía
sin error, mismo criterio ya aplicado por las otras dos funciones.

Con esta función, las tres piezas de la capa de datos de la Fase 8
quedan completas; los comandos de CLI para exponerlas (agregar, quitar,
listar) son tareas separadas y posteriores de esta misma fase (ver
TASKS.md, Fase 8, "CLI").
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from investmentops.config import load_config

#: Valor por defecto si no se indica una ruta de watchlist explícita ni
#: se puede leer `[watchlist].path` desde `config.local.toml` (mismo
#: valor ya documentado en `WATCHLIST_MODEL.md` y en
#: `config.example.toml`).
DEFAULT_WATCHLIST_PATH = "watchlist.json"


class WatchlistError(RuntimeError):
    """Error al leer o escribir la watchlist local.

    Cubre el caso de un ticker vacío, un archivo de watchlist existente
    pero corrupto (JSON inválido o sin la clave `"tickers"`), y
    cualquier fallo de E/S al crear el directorio de destino o al
    escribir el archivo. Mismo criterio ya aplicado por
    `investmentops.data_layer.cache.CacheError` y
    `investmentops.reports.markdown.ReportError`.
    """


def _resolve_watchlist_path(
    watchlist_path: str | Path | None, config: dict[str, Any] | None
) -> Path:
    """Resuelve la ruta del archivo de watchlist a usar.

    Prioriza `watchlist_path` si se indica explícitamente (útil sobre
    todo para pruebas); en caso contrario, lee `[watchlist].path` desde
    la configuración ya cargada (`config`) o, si tampoco se indica,
    desde `investmentops.config.load_config()`. Si la configuración no
    define una ruta, cae de vuelta a `DEFAULT_WATCHLIST_PATH`.
    """
    if watchlist_path is not None:
        return Path(watchlist_path)

    cfg = config if config is not None else load_config()
    configured_path = cfg.get("watchlist", {}).get("path")
    return Path(configured_path or DEFAULT_WATCHLIST_PATH)


def _read_watchlist(file_path: Path) -> list[str]:
    """Lee la lista de tickers ya guardada en `file_path`.

    Devuelve una lista vacía si el archivo todavía no existe (primera
    vez que se usa la watchlist, ver `WATCHLIST_MODEL.md`: se trata
    igual que una watchlist vacía, sin necesidad de crear el archivo
    hasta la primera escritura).
    """
    if not file_path.is_file():
        return []

    try:
        with file_path.open("r", encoding="utf-8") as watchlist_file:
            data = json.load(watchlist_file)
    except (ValueError, OSError) as exc:
        raise WatchlistError(
            f"No se pudo leer el archivo de watchlist '{file_path}': {exc}"
        ) from exc

    tickers = data.get("tickers")
    if tickers is None:
        raise WatchlistError(
            f"El archivo de watchlist '{file_path}' no tiene la clave "
            "'tickers'."
        )

    return list(tickers)


def _write_watchlist(file_path: Path, tickers: list[str]) -> None:
    """Escribe la lista de tickers en `file_path`, sobrescribiendo su contenido."""
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with file_path.open("w", encoding="utf-8") as watchlist_file:
            json.dump(
                {"tickers": tickers}, watchlist_file, ensure_ascii=False, indent=2
            )
    except OSError as exc:
        raise WatchlistError(
            f"No se pudo escribir el archivo de watchlist '{file_path}': {exc}"
        ) from exc


def add_to_watchlist(
    ticker: str,
    *,
    watchlist_path: str | Path | None = None,
    config: dict[str, Any] | None = None,
) -> list[str]:
    """Agrega `ticker` a la watchlist local, si todavía no está presente.

    Parameters
    ----------
    ticker:
        Identificador de la empresa a agregar (ej. ``"AAPL"``). Se
        normaliza a mayúsculas antes de guardarlo/compararlo, mismo
        criterio ya usado en toda la capa de datos.
    watchlist_path:
        Ruta al archivo de watchlist. Si no se indica, se resuelve desde
        `config.local.toml` (sección `[watchlist]`, ver
        `WATCHLIST_MODEL.md`).
    config:
        Configuración ya cargada, útil para pruebas sin depender de un
        `config.local.toml` real en disco.

    Returns
    -------
    list[str]
        La lista completa de tickers de la watchlist tras la operación
        (incluyendo `ticker`), preservando el orden de inserción
        existente. Si `ticker` ya estaba presente, la lista se devuelve
        sin cambios (operación idempotente).

    Raises
    ------
    WatchlistError
        Si `ticker` está vacío (o son solo espacios), si el archivo de
        watchlist ya existente está corrupto (JSON inválido o sin la
        clave `"tickers"`), o si ocurre un fallo de E/S al crear el
        directorio de destino o al escribir el archivo.
    ConfigError
        Si `watchlist_path` no se indica, `config` tampoco, y no se
        puede cargar `config.local.toml`.
    """
    if not ticker or not ticker.strip():
        raise WatchlistError("El ticker no puede estar vacío.")

    normalized_ticker = ticker.strip().upper()
    file_path = _resolve_watchlist_path(watchlist_path, config)
    tickers = _read_watchlist(file_path)

    if normalized_ticker not in tickers:
        tickers.append(normalized_ticker)
        _write_watchlist(file_path, tickers)

    return tickers


def remove_from_watchlist(
    ticker: str,
    *,
    watchlist_path: str | Path | None = None,
    config: dict[str, Any] | None = None,
) -> list[str]:
    """Quita `ticker` de la watchlist local, si está presente.

    Mismo patrón ya usado por `add_to_watchlist` (ver docstring del
    módulo, "Quitar un ticker"): lee la lista ya existente, normaliza el
    ticker recibido a mayúsculas, y lo quita solo si está presente,
    preservando el orden relativo de los tickers restantes. Quitar un
    ticker que no está en la watchlist no es un error: el estado
    resultante ya es el que se pedía, por lo que la operación es
    idempotente en ambos sentidos (agregar dos veces, o quitar algo ya
    ausente, no produce ningún efecto adicional).

    Parameters
    ----------
    ticker:
        Identificador de la empresa a quitar (ej. ``"AAPL"``). Se
        normaliza a mayúsculas antes de compararlo, mismo criterio ya
        usado por `add_to_watchlist`.
    watchlist_path:
        Ruta al archivo de watchlist. Si no se indica, se resuelve desde
        `config.local.toml` (sección `[watchlist]`, ver
        `WATCHLIST_MODEL.md`).
    config:
        Configuración ya cargada, útil para pruebas sin depender de un
        `config.local.toml` real en disco.

    Returns
    -------
    list[str]
        La lista completa de tickers restantes tras la operación (sin
        `ticker`), preservando el orden relativo de los demás. Si
        `ticker` no estaba presente, la lista se devuelve sin cambios.

    Raises
    ------
    WatchlistError
        Si `ticker` está vacío (o son solo espacios), si el archivo de
        watchlist ya existente está corrupto (JSON inválido o sin la
        clave `"tickers"`), o si ocurre un fallo de E/S al crear el
        directorio de destino o al escribir el archivo.
    ConfigError
        Si `watchlist_path` no se indica, `config` tampoco, y no se
        puede cargar `config.local.toml`.
    """
    if not ticker or not ticker.strip():
        raise WatchlistError("El ticker no puede estar vacío.")

    normalized_ticker = ticker.strip().upper()
    file_path = _resolve_watchlist_path(watchlist_path, config)
    tickers = _read_watchlist(file_path)

    if normalized_ticker in tickers:
        tickers = [t for t in tickers if t != normalized_ticker]
        _write_watchlist(file_path, tickers)

    return tickers


def list_watchlist(
    *,
    watchlist_path: str | Path | None = None,
    config: dict[str, Any] | None = None,
) -> list[str]:
    """Lista los tickers actualmente guardados en la watchlist local.

    Función de solo lectura: reutiliza, sin duplicarla,
    `_read_watchlist` (misma pieza ya usada internamente por
    `add_to_watchlist`/`remove_from_watchlist`) para leer el archivo ya
    resuelto por `_resolve_watchlist_path`, sin escribir nada en ningún
    caso.

    Parameters
    ----------
    watchlist_path:
        Ruta al archivo de watchlist. Si no se indica, se resuelve desde
        `config.local.toml` (sección `[watchlist]`, ver
        `WATCHLIST_MODEL.md`).
    config:
        Configuración ya cargada, útil para pruebas sin depender de un
        `config.local.toml` real en disco.

    Returns
    -------
    list[str]
        Los tickers actuales de la watchlist, en el mismo orden de
        inserción en que fueron agregados (ya normalizados a
        mayúsculas). Lista vacía si el archivo no existe todavía o si la
        watchlist está vacía.

    Raises
    ------
    WatchlistError
        Si el archivo de watchlist existe pero está corrupto (JSON
        inválido o sin la clave `"tickers"`), o si ocurre un fallo de
        E/S al leerlo.
    ConfigError
        Si `watchlist_path` no se indica, `config` tampoco, y no se
        puede cargar `config.local.toml`.
    """
    file_path = _resolve_watchlist_path(watchlist_path, config)
    return _read_watchlist(file_path)