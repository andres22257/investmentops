# investmentops/core/change_detection.py
"""Comparación entre la investigación actual y el histórico de la ejecución
anterior para el mismo ticker.

Cubre la tarea "Implementar la comparación entre el resultado de
investigación actual y el guardado en el histórico de la ejecución
anterior para el mismo ticker" (TASKS.md, Fase 9, "Detección de
cambios"), sobre los dos criterios ya fijados en
`investmentops/core/CHANGE_DETECTION.md`: nuevas noticias (por `News.url`
ausente en el histórico cacheado) y variación de valoración por encima
de un umbral (variación relativa de `MarketData.price`).

Esta tarea implementa únicamente la **comparación** en sí (los datos
crudos de qué cambió): `NewsChangeResult`/`ValuationChangeResult` y la
función que los produce, `detect_changes`. El "marcado" de qué elementos
cambiaron en una estructura de resultado más rica (para presentación en
reportes) es la tarea siguiente y separada de esta misma sección
("Implementar el marcado de qué elementos cambiaron respecto a la
ejecución previa"), no de esta.

## Nuevas noticias (`detect_news_changes`)

Conforme a `CHANGE_DETECTION.md`: una `News` de la investigación actual
se considera nueva si su `url` no aparece entre las noticias del
histórico cacheado (`ResearchDetail.news`). Si `ResearchDetail.news` es
``None`` (nunca se cacheó ninguna noticia para este ticker), no hay base
de comparación: se declara explícitamente (`has_comparison_base=False`),
sin asumir que todas las noticias actuales son nuevas. Si
`ResearchDetail.news == []` (se cacheó una lista vacía), sí es una base
de comparación válida: cualquier noticia presente ahora es nueva.

## Variación de valoración (`detect_valuation_change`)

Conforme a `CHANGE_DETECTION.md`: variación relativa de
`MarketData.price` entre el histórico cacheado y el actual
(``(price_new - price_old) / abs(price_old)``), con un umbral por
defecto del 5% (`DEFAULT_VALUATION_CHANGE_THRESHOLD`). Sin base de
comparación si no hay `market_data` cacheado o actual; "no calculable"
(sin lanzar `ZeroDivisionError`) si `price_old == 0`.

## Función de comparación completa (`detect_changes`)

Dado un `ticker` y los datos ya normalizados de la investigación actual
(`current_news`, `current_market_data`), obtiene el histórico cacheado
de la ejecución anterior vía
`investmentops.data_layer.history.get_research_detail` (Fase 7, ya
implementada) y produce un `ChangeDetectionResult` con ambos criterios
ya comparados. No dispara ninguna consulta a un proveedor externo (toda
la comparación es contra datos ya cacheados).

Fuera de alcance de este módulo:
- El marcado/presentación de estos cambios en una estructura de resultado
  más rica o en los reportes: tareas separadas y posteriores de esta
  misma sección y de "Reportes" (Fase 9).
- Cambios en `FinancialStatement`/`FinancialStatementSeries`/
  `Comparables`, o cualquier filtrado temático de noticias: descartados
  explícitamente en `CHANGE_DETECTION.md`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

from investmentops.data_layer.history import get_research_detail
from investmentops.data_layer.market_data import MarketData
from investmentops.data_layer.news import News

#: Umbral por defecto de variación relativa de precio considerado un
#: cambio relevante de valoración (5%), conforme a la decisión ya tomada
#: en `investmentops/core/CHANGE_DETECTION.md`. Parámetro explícito de
#: `detect_valuation_change`/`detect_changes`, no una clave nueva de
#: `config.local.toml` (mismo criterio de no sobre-diseñar ya aplicado a
#: `DEFAULT_MAX_AGE`/`DEFAULT_RELEVANCE_WINDOW_DAYS`).
DEFAULT_VALUATION_CHANGE_THRESHOLD = 0.05


@dataclass(frozen=True)
class NewsChangeResult:
    """Resultado de comparar las noticias actuales contra el histórico cacheado.

    Attributes
    ----------
    has_comparison_base:
        ``False`` si el histórico cacheado no tenía ninguna sección de
        noticias (`ResearchDetail.news is None`): no hay base para
        determinar qué es nuevo, y `new_news` queda vacío en ese caso
        (no se asume "todo es nuevo"). ``True`` en cualquier otro caso,
        incluyendo cuando el histórico cacheado era una lista vacía.
    new_news:
        Las `News` de la investigación actual cuyo `url` no aparece
        entre las noticias del histórico cacheado, en el mismo orden en
        que llegaron. Vacío si no hay base de comparación, o si ninguna
        noticia actual es nueva.
    """

    has_comparison_base: bool
    new_news: Sequence[News]


@dataclass(frozen=True)
class ValuationChangeResult:
    """Resultado de comparar el precio de mercado actual contra el histórico cacheado.

    Attributes
    ----------
    has_comparison_base:
        ``False`` si no hay `MarketData` cacheado o actual con el que
        comparar. ``True`` en caso contrario (incluso si `price_old == 0`
        y la variación termina siendo "no calculable").
    price_old:
        Precio cacheado de la ejecución anterior, o ``None`` si no hay
        base de comparación.
    price_new:
        Precio de la investigación actual, o ``None`` si no hay base de
        comparación.
    price_change:
        Variación relativa (`(price_new - price_old) / abs(price_old)`),
        o ``None`` si no hay base de comparación o si `price_old == 0`
        (no calculable, nunca se lanza `ZeroDivisionError`).
    is_relevant:
        ``True`` si `abs(price_change) > threshold`. ``False`` si no hay
        base de comparación, si la variación no es calculable, o si no
        supera el umbral.
    threshold:
        El umbral relativo usado para esta comparación (ver
        `DEFAULT_VALUATION_CHANGE_THRESHOLD`).
    """

    has_comparison_base: bool
    price_old: float | None
    price_new: float | None
    price_change: float | None
    is_relevant: bool
    threshold: float


@dataclass(frozen=True)
class ChangeDetectionResult:
    """Resultado completo de comparar una investigación actual contra su histórico.

    Attributes
    ----------
    ticker:
        Identificador de la empresa (normalizado a mayúsculas).
    news_change:
        Resultado de la comparación de noticias (ver `NewsChangeResult`).
    valuation_change:
        Resultado de la comparación de valoración (ver
        `ValuationChangeResult`).
    """

    ticker: str
    news_change: NewsChangeResult
    valuation_change: ValuationChangeResult


def detect_news_changes(
    current_news: Sequence[News] | None,
    previous_news: Sequence[News] | None,
) -> NewsChangeResult:
    """Compara las noticias actuales contra las del histórico cacheado.

    Parameters
    ----------
    current_news:
        Las `News` ya normalizadas de la investigación actual (puede ser
        ``None``/vacía si no se obtuvieron noticias en esta ejecución).
    previous_news:
        `ResearchDetail.news` del histórico cacheado de la ejecución
        anterior: ``None`` si nunca se cacheó ninguna noticia para este
        ticker (sin base de comparación); una lista (posiblemente vacía)
        si sí se cacheó.

    Returns
    -------
    NewsChangeResult
        Ver docstring de la clase.
    """
    if previous_news is None:
        return NewsChangeResult(has_comparison_base=False, new_news=[])

    previous_urls = {item.url for item in previous_news}
    current = current_news or []
    new_items = [item for item in current if item.url not in previous_urls]

    return NewsChangeResult(has_comparison_base=True, new_news=new_items)


def detect_valuation_change(
    current_market_data: MarketData | None,
    previous_market_data: MarketData | None,
    *,
    threshold: float = DEFAULT_VALUATION_CHANGE_THRESHOLD,
) -> ValuationChangeResult:
    """Compara el precio de mercado actual contra el histórico cacheado.

    Parameters
    ----------
    current_market_data:
        El `MarketData` ya normalizado de la investigación actual, o
        ``None`` si no se pudo obtener en esta ejecución.
    previous_market_data:
        `ResearchDetail.market_data` del histórico cacheado de la
        ejecución anterior, o ``None`` si nunca se cacheó para este
        ticker.
    threshold:
        Umbral relativo (ej. ``0.05`` para 5%) por encima del cual la
        variación se considera un cambio relevante. Por defecto,
        `DEFAULT_VALUATION_CHANGE_THRESHOLD`.

    Returns
    -------
    ValuationChangeResult
        Ver docstring de la clase.
    """
    if previous_market_data is None or current_market_data is None:
        return ValuationChangeResult(
            has_comparison_base=False,
            price_old=previous_market_data.price if previous_market_data is not None else None,
            price_new=current_market_data.price if current_market_data is not None else None,
            price_change=None,
            is_relevant=False,
            threshold=threshold,
        )

    price_old = previous_market_data.price
    price_new = current_market_data.price

    if price_old == 0:
        return ValuationChangeResult(
            has_comparison_base=True,
            price_old=price_old,
            price_new=price_new,
            price_change=None,
            is_relevant=False,
            threshold=threshold,
        )

    price_change = (price_new - price_old) / abs(price_old)
    is_relevant = abs(price_change) > threshold

    return ValuationChangeResult(
        has_comparison_base=True,
        price_old=price_old,
        price_new=price_new,
        price_change=price_change,
        is_relevant=is_relevant,
        threshold=threshold,
    )


def detect_changes(
    ticker: str,
    *,
    current_news: Sequence[News] | None = None,
    current_market_data: MarketData | None = None,
    threshold: float = DEFAULT_VALUATION_CHANGE_THRESHOLD,
    cache_path: Any | None = None,
    config: dict[str, Any] | None = None,
) -> ChangeDetectionResult:
    """Compara los datos actuales de una investigación contra su histórico cacheado.

    Obtiene el histórico cacheado de la ejecución anterior para `ticker`
    vía `investmentops.data_layer.history.get_research_detail` (Fase 7,
    ya implementada; no dispara ninguna consulta a un proveedor externo)
    y encadena `detect_news_changes`/`detect_valuation_change` con los
    datos ya normalizados de la investigación actual.

    Parameters
    ----------
    ticker:
        Identificador de la empresa (ej. ``"AAPL"``).
    current_news:
        Las `News` ya normalizadas de la investigación actual.
    current_market_data:
        El `MarketData` ya normalizado de la investigación actual.
    threshold:
        Umbral relativo de variación de precio, propagado a
        `detect_valuation_change`.
    cache_path:
        Ruta al directorio de caché, propagada a `get_research_detail`.
        Útil para pruebas, sin depender de un `config.local.toml` real.
    config:
        Configuración ya cargada, propagada a `get_research_detail`.

    Returns
    -------
    ChangeDetectionResult
        La comparación completa (noticias + valoración) para `ticker`.

    Raises
    ------
    CacheError
        Ver `investmentops.data_layer.history.get_research_detail`, si el
        archivo de caché existe pero está corrupto.
    ConfigError
        Si `cache_path` no se indica, `config` tampoco, y no se puede
        cargar `config.local.toml`.
    """
    previous_detail = get_research_detail(ticker, cache_path=cache_path, config=config)

    previous_news = previous_detail.news if previous_detail is not None else None
    previous_market_data = (
        previous_detail.market_data if previous_detail is not None else None
    )

    news_change = detect_news_changes(current_news, previous_news)
    valuation_change = detect_valuation_change(
        current_market_data, previous_market_data, threshold=threshold
    )

    normalized_ticker = ticker.strip().upper() if ticker else ticker

    return ChangeDetectionResult(
        ticker=normalized_ticker,
        news_change=news_change,
        valuation_change=valuation_change,
    )