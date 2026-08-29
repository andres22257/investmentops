"""Filtros de elegibilidad compartidos entre los comandos de screening.

Un precio de acción muy bajo es una heurística clásica para detectar "penny
stocks" (la SEC define penny stock como una acción por debajo de 5 USD):
empresas micro que suelen traer poca liquidez, datos fundamentales
incompletos o distorsionados y mayor riesgo de manipulación. En lugar de
dejarlas rankear y que terminen arriba sin merecerlo, se descartan en el
punto del flujo en que ya se conoce su precio.

El umbral se configura en `[screening].min_price` de `config.local.toml`.
Con `min_price = 0` (o negativo) el filtro queda desactivado.
"""

from __future__ import annotations

from typing import Any

#: Umbral por defecto (USD): coincide con la definición de "penny stock" de la SEC.
DEFAULT_MIN_PRICE_USD = 5.0


def resolve_min_price(
    config: dict[str, Any] | None = None,
    *,
    default: float = DEFAULT_MIN_PRICE_USD,
) -> float:
    """Devuelve el umbral de precio mínimo configurado en `[screening].min_price`.

    - ``0.0`` (o ``None``/valor no numérico) desactiva el filtro.
    - Si no hay configuración disponible, se usa ``default``.
    """
    section = (config or {}).get("screening") or {}
    raw = section.get("min_price", default)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return default
    if not value:
        return 0.0
    return max(0.0, value)


def passes_min_price(
    price: float | int | None,
    config: dict[str, Any] | None = None,
) -> bool:
    """``True`` si ``price`` (USD) supera el umbral mínimo configurado.

    Un precio desconocido (``None``) se considera válido: no se descarta una
    empresa solo porque no pudimos leer su precio; la falta de datos ya se
    castiga en otra parte del scoring.
    """
    if price is None:
        return True
    threshold = resolve_min_price(config)
    if threshold <= 0:
        return True
    try:
        return float(price) >= threshold
    except (TypeError, ValueError):
        return True
