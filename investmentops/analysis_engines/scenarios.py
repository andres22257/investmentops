"""Escenarios base/bajista/alcista a 1 y 2 años (Fase 8, determinístico).

No usa IA ni red: proyecta ingresos y beneficios a 1 y 2 años bajo tres
escenarios de crecimiento, con supuestos explícitos y una incertidumbre de
±5 puntos porcentuales. El múltiplo se asume constante (sin re-rating).
"""

from __future__ import annotations

from typing import Any

AGENT_ID = "scenarios"

#: Tope de crecimiento asumido (evita proyecciones irrealistas).
GROWTH_CAP = 0.25
#: Suelo de crecimiento (una contracción mayor se recorta a este nivel).
GROWTH_FLOOR = -0.20
#: Incertidumbre del escenario (± puntos porcentuales).
UNCERTAINTY_PP = 0.05


def _safe(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result == result else None  # descarta NaN


def _growth(latest: float | None, previous: float | None) -> float | None:
    if latest is None or previous in (None, 0.0):
        return None
    return latest / previous - 1.0


def _clamp(value: float | None) -> float | None:
    if value is None:
        return None
    return max(GROWTH_FLOOR, min(GROWTH_CAP, value))


def build_scenarios(series: Any) -> dict[str, Any] | None:
    """Construye escenarios base/bajista/alcista a 1 y 2 años.

    Requiere una `FinancialStatementSeries` con al menos 2 periodos
    (el más reciente primero). Devuelve ``None`` si no hay suficientes datos.
    """
    statements = getattr(series, "statements", None)
    if not statements or len(statements) < 2:
        return None

    latest = statements[0]
    previous = statements[1]
    revenue = _safe(latest.revenue)
    if revenue is None:
        return None
    net_income = _safe(latest.net_income)

    base_rev = _clamp(_growth(revenue, _safe(previous.revenue))) or 0.0
    base_ni = _clamp(_growth(net_income, _safe(previous.net_income)))

    bear_rev = max(GROWTH_FLOOR, base_rev - UNCERTAINTY_PP)
    bull_rev = min(GROWTH_CAP, base_rev + UNCERTAINTY_PP)
    bear_ni = None if base_ni is None else max(GROWTH_FLOOR, base_ni - UNCERTAINTY_PP)
    bull_ni = None if base_ni is None else min(GROWTH_CAP, base_ni + UNCERTAINTY_PP)

    def _project(growth: float | None, value: float | None, years: int) -> float | None:
        if growth is None or value is None:
            return None
        return value * ((1.0 + growth) ** years)

    def _scenario(rev_growth: float, ni_growth: float | None) -> dict[str, Any]:
        return {
            "revenue_growth": rev_growth,
            "net_income_growth": ni_growth,
            "revenue_1y": _project(rev_growth, revenue, 1),
            "revenue_2y": _project(rev_growth, revenue, 2),
            "net_income_1y": _project(ni_growth, net_income, 1),
            "net_income_2y": _project(ni_growth, net_income, 2),
        }

    return {
        "base": _scenario(base_rev, base_ni),
        "bear": _scenario(bear_rev, bear_ni),
        "bull": _scenario(bull_rev, bull_ni),
        "assumptions": [
            f"base: crecimiento de ingresos {base_rev:.1%} (último año)",
            f"bear: {bear_rev:.1%} (base −{UNCERTAINTY_PP:.0%})",
            f"bull: {bull_rev:.1%} (base +{UNCERTAINTY_PP:.0%}, tope {GROWTH_CAP:.0%})",
            "múltiplo constante (sin re-rating)",
        ],
        "uncertainty_pp": UNCERTAINTY_PP,
    }
