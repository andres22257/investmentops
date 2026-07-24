"""Consulta del histórico de investigaciones ya guardado en caché.

Cubre la tarea "Implementar una función de consulta que liste las
investigaciones previas guardadas en caché/histórico" (TASKS.md, Fase 7,
"Capa de datos"), sobre los tres campos ya decididos en
`investmentops/data_layer/HISTORY_MODEL.md`: empresa (`ticker`), fecha
(el `cached_at` más reciente entre las secciones presentes) y "análisis
ejecutados" (interpretado, según ese mismo documento, como los tipos de
datos disponibles: qué secciones del archivo `<TICKER>.json` están
presentes).

Este módulo no persiste nada nuevo: recorre el directorio de caché ya
usado por `investmentops.data_layer.cache` (un archivo JSON por ticker,
ver `CACHE.md`) y reconstruye, para cada archivo, los tres campos ya
fijados en `HISTORY_MODEL.md`. Reutiliza, sin duplicarlas,
`_resolve_cache_dir`/`_read_existing` (ya implementadas en
`investmentops.data_layer.cache`) para resolver la ruta de la caché y
leer cada archivo, en vez de reimplementar esa resolución/lectura.

## Qué se considera una entrada válida del histórico

Un archivo `<TICKER>.json` produce una entrada en el histórico solo si
contiene al menos una de las cinco secciones reconocidas
(`financial_statement`, `market_data`, `financial_statement_series`,
`news`, `comparables`, ver `CACHE.md`). Un archivo sin ninguna sección
reconocida (no debería ocurrir en la práctica, ya que `save_*` siempre
escribe al menos una) se omite del listado en vez de aparecer con una
fecha o tipos de datos inventados.

## Fecha (`last_updated`)

Conforme a `HISTORY_MODEL.md`: el `cached_at` **más reciente** entre
todas las secciones presentes en el archivo de ese ticker, no una lista
de fechas por sección. Cada `cached_at` se interpreta con
`datetime.fromisoformat` (mismo formato ISO 8601/UTC ya usado por
`investmentops.data_layer.cache`); si a alguna sección presente le falta
`cached_at` o su valor no es interpretable, se levanta `CacheError`
identificando el ticker y la sección afectada, mismo criterio de "no
inventar un dato" ya aplicado en el resto de `investmentops.data_layer`.

## Tipos de datos disponibles (`available_data`)

Traduce las secciones presentes a una etiqueta legible, en un orden fijo
(no alfabético, sino el mismo orden en que `CACHE.md` las enumera:
fundamentales, mercado, serie histórica, noticias, comparables), vía
`_SECTION_LABELS`. No se exponen las cifras ni el contenido de cada
sección: solo qué tipos de datos ya se obtuvieron para esa empresa (ver
`HISTORY_MODEL.md`, "Qué NO se expone").

Fuera de alcance de este módulo:
- Recuperar el detalle completo de una investigación anterior sin
  volver a ejecutarla: tarea separada y posterior de la misma sección
  ("Implementar una función que recupere el detalle de una investigación
  previa específica").
- La sintaxis y el comando de CLI para exponer este listado: tareas
  separadas y posteriores de la sección "CLI" de esta misma fase.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from investmentops.data_layer.cache import (
    CacheError,
    _read_existing,
    _resolve_cache_dir,
)

#: Secciones reconocidas dentro de `<TICKER>.json` (ver CACHE.md) y su
#: etiqueta legible para el usuario, en el orden en que deben mostrarse
#: (mismo orden en que CACHE.md las enumera: fundamentales, mercado,
#: serie histórica, noticias, comparables).
_SECTION_LABELS: dict[str, str] = {
    "financial_statement": "datos fundamentales",
    "market_data": "datos de mercado",
    "financial_statement_series": "serie histórica",
    "news": "noticias",
    "comparables": "comparables",
}


@dataclass(frozen=True)
class ResearchHistoryEntry:
    """Una entrada del histórico de investigaciones para una empresa.

    Ver `investmentops/data_layer/HISTORY_MODEL.md` para la decisión de
    qué campos expone esta entrada.

    Attributes
    ----------
    ticker:
        Identificador de la empresa (ya normalizado a mayúsculas, tal
        como lo usa el resto de `investmentops.data_layer.cache`).
    last_updated:
        El `cached_at` más reciente entre las secciones presentes en el
        archivo de este ticker: una aproximación al momento de la
        última investigación (ver `HISTORY_MODEL.md`, punto 2).
    available_data:
        Etiquetas legibles de los tipos de datos ya obtenidos para esta
        empresa (ej. ``"datos fundamentales"``, ``"noticias"``), en el
        orden fijo de `_SECTION_LABELS`. No es una garantía de que un
        agente de IA haya completado su interpretación sobre esos datos
        (ver `HISTORY_MODEL.md`, "Limitación importante").
    """

    ticker: str
    last_updated: datetime
    available_data: list[str]


def list_research_history(
    *,
    cache_path: str | Path | None = None,
    config: dict[str, Any] | None = None,
) -> list[ResearchHistoryEntry]:
    """Lista las investigaciones previas guardadas en caché/histórico.

    Recorre el directorio de caché (resuelto igual que el resto de
    `investmentops.data_layer.cache`: `cache_path` explícito ->
    `[cache].path` en `config.local.toml` -> `DEFAULT_CACHE_PATH`) y
    produce una `ResearchHistoryEntry` por cada archivo `<TICKER>.json`
    que contenga al menos una sección reconocida.

    Parameters
    ----------
    cache_path:
        Ruta al directorio de caché. Si no se indica, se resuelve desde
        `config.local.toml` (sección `[cache]`, ver CONFIGURATION.md).
    config:
        Configuración ya cargada, útil para pruebas sin depender de un
        `config.local.toml` real en disco.

    Returns
    -------
    list[ResearchHistoryEntry]
        Una entrada por ticker con al menos una sección reconocida,
        ordenadas alfabéticamente por `ticker`. Lista vacía si el
        directorio de caché no existe todavía o no contiene ningún
        archivo `.json` con secciones reconocidas.

    Raises
    ------
    CacheError
        Si algún archivo de caché no se puede leer (JSON inválido,
        fallo de E/S), o si a alguna sección presente le falta
        `cached_at` o su valor no tiene un formato reconocible.
    ConfigError
        Si `cache_path` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    cache_dir = _resolve_cache_dir(cache_path, config)

    if not cache_dir.is_dir():
        return []

    entries: list[ResearchHistoryEntry] = []

    for file_path in sorted(cache_dir.glob("*.json")):
        ticker = file_path.stem
        data = _read_existing(file_path)

        present_sections = [
            section for section in _SECTION_LABELS if section in data
        ]
        if not present_sections:
            continue

        cached_at_values: list[datetime] = []
        for section in present_sections:
            section_data = data[section]
            cached_at_raw = section_data.get("cached_at")
            if cached_at_raw is None:
                raise CacheError(
                    f"La sección '{section}' cacheada para '{ticker}' no "
                    "tiene un campo 'cached_at'."
                )
            try:
                cached_at_values.append(datetime.fromisoformat(cached_at_raw))
            except (TypeError, ValueError) as exc:
                raise CacheError(
                    f"La sección '{section}' cacheada para '{ticker}' tiene "
                    f"un 'cached_at' con un formato no reconocible: "
                    f"{cached_at_raw!r}."
                ) from exc

        entries.append(
            ResearchHistoryEntry(
                ticker=ticker,
                last_updated=max(cached_at_values),
                available_data=[_SECTION_LABELS[s] for s in present_sections],
            )
        )

    return entries