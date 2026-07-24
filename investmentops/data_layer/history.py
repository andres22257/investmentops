"""Consulta del histórico de investigaciones ya guardado en caché.

Cubre dos tareas de TASKS.md, Fase 7, "Capa de datos":

- "Implementar una función de consulta que liste las investigaciones
  previas guardadas en caché/histórico." (`list_research_history`, ya
  completada, ver PROGRESS.md).
- "Implementar una función que recupere el detalle de una investigación
  previa específica sin volver a ejecutarlas." (`get_research_detail`,
  esta tarea).

Ambas viven sobre los tres campos ya decididos en
`investmentops/data_layer/HISTORY_MODEL.md`: empresa (`ticker`), fecha
(el `cached_at` más reciente entre las secciones presentes) y "análisis
ejecutados" (interpretado, según ese mismo documento, como los tipos de
datos disponibles: qué secciones del archivo `<TICKER>.json` están
presentes).

Este módulo no persiste nada nuevo: recorre/lee el directorio de caché
ya usado por `investmentops.data_layer.cache` (un archivo JSON por
ticker, ver `CACHE.md`) y reconstruye, para cada archivo, los campos ya
fijados en `HISTORY_MODEL.md`. Reutiliza, sin duplicarlas,
`_resolve_cache_dir`/`_read_existing` (para `list_research_history`) y
las funciones `load_*` ya existentes de `investmentops.data_layer.cache`
(para `get_research_detail`), en vez de reimplementar esa
resolución/lectura.

## Qué se considera una entrada válida del histórico

Un archivo `<TICKER>.json` produce una entrada en el histórico solo si
contiene al menos una de las cinco secciones reconocidas
(`financial_statement`, `market_data`, `financial_statement_series`,
`news`, `comparables`, ver `CACHE.md`). Un archivo sin ninguna sección
reconocida (no debería ocurrir en la práctica, ya que `save_*` siempre
escribe al menos una) se omite del listado en vez de aparecer con una
fecha o tipos de datos inventados. Mismo criterio se aplica a
`get_research_detail`: sin ninguna sección reconocida, devuelve `None`.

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

## Detalle de una investigación previa (`get_research_detail`, esta tarea)

Cubre la tarea "Implementar una función que recupere el detalle de una
investigación previa específica sin volver a ejecutarlas" (TASKS.md,
Fase 7, "Capa de datos"). Dado un ticker, reconstruye y devuelve los
datos normalizados ya cacheados para ese ticker — exactamente lo mismo
que `investigate(...)` habría normalizado y cacheado en su momento, sin
volver a consultar ningún proveedor de datos externo.

Conforme a la limitación ya documentada en `HISTORY_MODEL.md`
("Limitación importante: la caché no guarda resultados de análisis
(hallazgos de IA)"), este "detalle" son los **datos normalizados de
entrada** (`FinancialStatement`, `MarketData`,
`FinancialStatementSeries`, lista de `News`, `Comparables`), no un
`ResearchResult`/`AnalysisResult` con hallazgos interpretados por IA:
esos nunca se persistieron, y esta función no los inventa ni intenta
reconstruirlos.

`get_research_detail` reutiliza, sin duplicarlas, las funciones
`load_financial_statement`/`load_market_data`/
`load_financial_statement_series`/`load_news`/`load_comparables` ya
implementadas en `investmentops.data_layer.cache` (Fases 1, 3, 4 y 5).
Las invoca con un `max_age` deliberadamente grande
(`_IGNORE_STALENESS_MAX_AGE`, ~100 años) para que devuelvan la sección
cacheada sin importar su antigüedad: a diferencia del uso habitual de
esas funciones (decidir si hace falta refrescar desde el proveedor), el
propósito de esta tarea es ver el detalle histórico exactamente como
quedó guardado, sin criterio de frescura — mismo espíritu ya aplicado
por `list_research_history`, que tampoco filtra por antigüedad al
listar.

Cada sección ausente para ese ticker (ej. nunca se consultaron
noticias) se representa como `None` en el campo correspondiente de
`ResearchDetail`, nunca inventada. Si el ticker no tiene ningún archivo
de caché, o el archivo no contiene ninguna sección reconocida, la
función devuelve `None` (mismo criterio de "entrada válida" ya usado
por `list_research_history`).

Fuera de alcance de este módulo:
- La sintaxis y los comandos de CLI para exponer el listado o el
  detalle: tareas separadas y posteriores de la sección "CLI" de esta
  misma fase.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from investmentops.data_layer.cache import (
    CacheError,
    _read_existing,
    _resolve_cache_dir,
    load_comparables,
    load_financial_statement,
    load_financial_statement_series,
    load_market_data,
    load_news,
)
from investmentops.data_layer.comparables import Comparables
from investmentops.data_layer.financial_statement_series import (
    FinancialStatementSeries,
)
from investmentops.data_layer.financial_statements import FinancialStatement
from investmentops.data_layer.market_data import MarketData
from investmentops.data_layer.news import News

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

#: Umbral de frescura usado por `get_research_detail` al invocar las
#: funciones `load_*` de `investmentops.data_layer.cache`: lo bastante
#: grande (~100 años) para que ninguna sección se descarte por
#: antigüedad. Esta función quiere ver el detalle histórico tal como
#: quedó guardado, no decidir si hace falta refrescarlo (ver docstring
#: del módulo).
_IGNORE_STALENESS_MAX_AGE = timedelta(days=36_500)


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


@dataclass(frozen=True)
class ResearchDetail:
    """Detalle (datos normalizados ya cacheados) de una investigación previa.

    Es el tipo de salida de `get_research_detail`: los mismos datos
    normalizados que `investigate(...)` habría obtenido y cacheado en su
    momento para este ticker, sin volver a consultar ningún proveedor
    externo. No incluye hallazgos ni interpretaciones de IA (ver
    "Detalle de una investigación previa" en el docstring del módulo):
    esos nunca se persisten en la caché.

    Attributes
    ----------
    ticker:
        Identificador de la empresa (normalizado a mayúsculas).
    financial_statement:
        Estados financieros normalizados del corte más reciente ya
        cacheado (ver `investmentops.data_layer.FinancialStatement`), o
        ``None`` si nunca se cacheó esta sección para el ticker.
    market_data:
        Datos de mercado normalizados del corte más reciente ya cacheado
        (ver `investmentops.data_layer.MarketData`), o ``None`` si nunca
        se cacheó esta sección.
    financial_statement_series:
        Serie histórica de estados financieros ya cacheada (ver
        `investmentops.data_layer.FinancialStatementSeries`), o ``None``
        si nunca se cacheó esta sección.
    news:
        Lista de noticias normalizadas ya cacheadas (ver
        `investmentops.data_layer.News`), o ``None`` si nunca se cacheó
        esta sección. Distinto de una lista vacía (``[]``), que sí
        significa "se consultó y no había noticias" (ver `load_news`).
    comparables:
        Comparables (empresas pares) ya cacheados (ver
        `investmentops.data_layer.Comparables`), o ``None`` si nunca se
        cacheó esta sección.
    """

    ticker: str
    financial_statement: FinancialStatement | None
    market_data: MarketData | None
    financial_statement_series: FinancialStatementSeries | None
    news: list[News] | None
    comparables: Comparables | None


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


def get_research_detail(
    ticker: str,
    *,
    cache_path: str | Path | None = None,
    config: dict[str, Any] | None = None,
) -> ResearchDetail | None:
    """Recupera el detalle de una investigación previa sin volver a ejecutarla.

    Lee, para `ticker`, todas las secciones ya cacheadas
    (`financial_statement`, `market_data`, `financial_statement_series`,
    `news`, `comparables`) y las reconstruye a sus modelos de dominio
    normalizados, reutilizando sin duplicarlas las funciones `load_*` ya
    implementadas en `investmentops.data_layer.cache`, ignorando el
    umbral de frescura habitual (ver "Detalle de una investigación
    previa" en el docstring del módulo): esta función no dispara ninguna
    consulta nueva a un proveedor de datos externo, solo lee lo que ya
    quedó persistido.

    Parameters
    ----------
    ticker:
        Identificador de la empresa (ej. ``"AAPL"``). Se normaliza a
        mayúsculas, mismo criterio que el resto de
        `investmentops.data_layer.cache`.
    cache_path:
        Ruta al directorio de caché. Si no se indica, se resuelve desde
        `config.local.toml` (sección `[cache]`, ver CONFIGURATION.md).
    config:
        Configuración ya cargada, útil para pruebas sin depender de un
        `config.local.toml` real en disco.

    Returns
    -------
    ResearchDetail | None
        El detalle ya cacheado para `ticker`, con cada sección ausente
        representada como ``None`` (nunca inventada). ``None`` si no
        existe ningún archivo de caché para ese ticker, o si existe pero
        no contiene ninguna sección reconocida.

    Raises
    ------
    CacheError
        Si `ticker` está vacío, si algún archivo de caché no se puede
        leer, o si alguna sección presente está corrupta o incompleta
        (ver las funciones `load_*` de `investmentops.data_layer.cache`).
    ConfigError
        Si `cache_path` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    if not ticker or not ticker.strip():
        raise CacheError("El ticker no puede estar vacío.")

    cache_dir = _resolve_cache_dir(cache_path, config)
    normalized_ticker = ticker.strip().upper()
    file_path = cache_dir / f"{normalized_ticker}.json"
    data = _read_existing(file_path)

    if not any(section in data for section in _SECTION_LABELS):
        return None

    return ResearchDetail(
        ticker=normalized_ticker,
        financial_statement=load_financial_statement(
            normalized_ticker,
            cache_path=cache_dir,
            max_age=_IGNORE_STALENESS_MAX_AGE,
        ),
        market_data=load_market_data(
            normalized_ticker,
            cache_path=cache_dir,
            max_age=_IGNORE_STALENESS_MAX_AGE,
        ),
        financial_statement_series=load_financial_statement_series(
            normalized_ticker,
            cache_path=cache_dir,
            max_age=_IGNORE_STALENESS_MAX_AGE,
        ),
        news=load_news(
            normalized_ticker,
            cache_path=cache_dir,
            max_age=_IGNORE_STALENESS_MAX_AGE,
        ),
        comparables=load_comparables(
            normalized_ticker,
            cache_path=cache_dir,
            max_age=_IGNORE_STALENESS_MAX_AGE,
        ),
    )