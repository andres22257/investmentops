"""Señales y decisiones compartidas por los comandos secundarios.

Fase 4/7 del plan `PLAN_ACCION.md`: umbral de decisión usado por la política
anti-ruido de notificaciones y, más adelante, por el formateador de resumen de
los comandos secundarios.
"""

from __future__ import annotations

from enum import Enum
from typing import Sequence


class SignalDecision(str, Enum):
    """Nivel de decisión de una señal (umbral para notificar)."""

    NO_ACTION = "NO_ACTION"
    WATCH = "WATCH"
    SIGNAL = "SIGNAL"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


def decide_signal(
    confirmed_factors: Sequence[str],
    *,
    min_factors: int = 3,
    data_sufficient: bool = True,
) -> SignalDecision:
    """Barrera anti-basura: exige confirmación multifactor para emitir `SIGNAL`.

    - datos insuficientes → ``INSUFFICIENT_DATA``
    - >= ``min_factors`` factores confirmados → ``SIGNAL``
    - 1..``min_factors-1`` factores → ``WATCH``
    - 0 factores → ``NO_ACTION``

    Evita señales por una métrica o noticia aislada.
    """
    factors = [factor for factor in confirmed_factors if factor]
    if not data_sufficient:
        return SignalDecision.INSUFFICIENT_DATA
    if len(factors) >= min_factors:
        return SignalDecision.SIGNAL
    if factors:
        return SignalDecision.WATCH
    return SignalDecision.NO_ACTION


def format_signal_summary(
    decision: SignalDecision | str,
    *,
    tickers: Sequence[str] = (),
    evidence: Sequence[str] = (),
    data_quality: str = "n/d",
    reason: str = "",
    report_link: str | None = None,
) -> str:
    """Resumen corto (primera salida) para comandos secundarios, sin ruido."""
    if not isinstance(decision, SignalDecision):
        decision = SignalDecision(str(decision))
    lines = [f"Resultado: {decision.value}"]
    if tickers:
        lines.append(f"Tickers: {', '.join(tickers)}")
    if reason:
        lines.append(f"Motivo: {reason}")
    if evidence:
        lines.append(f"Evidencia: {'; '.join(evidence)}")
    lines.append(f"Calidad de datos: {data_quality}")
    if report_link:
        lines.append(f"Análisis completo: {report_link}")
    return "\n".join(lines)
