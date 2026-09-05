"""Análisis de expectativas incorporadas en el precio (reverse DCF).

Responde a una pregunta que los demás comandos de InvestmentOps no abordan
directamente: **qué está descontando el mercado en el precio actual de una
empresa**, en lugar de limitarse a juzgar si la empresa es buena o barata
según sus fundamentales de hoy.

La idea central es la de *expectations investing* / *reverse DCF*
(popularizada por A. Damodaran): dado el precio (capitalización), el flujo de
caja libre actual y un coste de capital razonable, resolver **qué tasa de
crecimiento perpetuo `g` hace que el valor descontado de los flujos futuros
iguale exactamente el valor de empresa (EV) actual**. Esa `g` es la
expectativa de crecimiento que el mercado ya está pagando.

Luego se compara esa `g` implícita con el **crecimiento histórico realmente
conseguido** (CAGR de ingresos, beneficio neto y FCF de los últimos años):

- Si el precio implica mucho más crecimiento del que la empresa ha venido
  entregando, la acción está cara *en términos de expectativas* (riesgo de
  corrección: el ejemplo clásico de Tesla subiendo por una declaración y
  corrigiendo a los días).
- Si el precio implica menos crecimiento del que la empresa entrega, el
  mercado está siendo más pesimista que la realidad histórica (posible
  oportunidad).

## Modelo de cálculo (determinístico, sin IA)

1. **WACC** (aproximación por CAPM + coste de deuda):

   ``rE = risk_free_rate + beta * equity_risk_premium``
   ``rD = risk_free_rate + cost_of_debt_spread``
   ``WACC = (E/V) * rE + (D/V) * rD * (1 - tax_rate)``

   donde ``E = market_cap``, ``D = deuda total``, ``V = E + D``. `beta` se
   recorta a ``[0.3, 2.5]`` y se sustituye por ``1.0`` si falta.

2. **Crecimiento implícito** (forma cerrada exacta del modelo de Gordon con
   ``FCFF_0 * (1+g) / (WACC - g) = EV``):

   ``g = (EV * WACC - FCFF_0) / (EV + FCFF_0)``

   con ``EV = market_cap + deuda - caja`` y ``FCFF_0`` = mediana de los
   últimos (hasta) 3 años con FCF positivo. Si no hay FCF positivo, no hay
   ancla y `implied_growth` es ``None`` (la empresa se valora sin caja que lo
   respalde: señal en sí misma).

3. **Crecimiento realizado** (CAGR): ``(último / primero) ** (1 / (n-1)) - 1``
   sobre la serie anual más antigua → más reciente, exigiendo extremos
   positivos.

4. **Gap de expectativas** = `implied_growth - realized_growth`, y
   clasificación con umbral configurable (por defecto 5 puntos porcentuales):

   - ``DESCUENTO_EXPECTATIVAS``: gap <= -umbral (el precio descuenta menos
     crecimiento del que la empresa entrega).
   - ``ALINEADO``: -umbral < gap < umbral.
   - ``PRIMA_EXPECTATIVAS``: gap >= umbral (el precio paga más crecimiento
     del que la empresa ha demostrado).
   - ``SIN_ANCLA``: sin FCF positivo para anclar el cálculo.

## Reutilización

- Conversión de importes a USD: `investmentops.data_layer.normalization
  ._convert_amount_to_usd` / `_fetch_fx_rate` (mismo criterio de moneda ya
  corregido en `portfolio` y `opportunity-screener`).
- Filtro de penny stocks: `investmentops.screening.passes_min_price`.
- Configuración: sección ``[expectations]`` de `config.local.toml` (ver
  `config.example.toml`), leída vía `investmentops.config.load_config`.

Este módulo no modifica ni depende de `core/orchestrator.py`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from math import isfinite
from statistics import median
from typing import Any, Iterable, Sequence

import pandas as pd
import yfinance as yf

from investmentops.ai_providers.factory import build_ai_provider
from investmentops.ai_providers.selection import resolve_agent_provider
from investmentops.analysis_engines.prompts import load_prompt
from investmentops.config import load_config
from investmentops.data_layer.normalization import _convert_amount_to_usd
from investmentops.data_layer.portfolio import load_portfolio_profile
from investmentops.screening import passes_min_price

#: Identificadores de clasificación (ver docstring del módulo).
CLASSIFICATION_DISCOUNTED = "DESCUENTO_EXPECTATIVAS"
CLASSIFICATION_ALIGNED = "ALINEADO"
CLASSIFICATION_PREMIUM = "PRIMA_EXPECTATIVAS"
CLASSIFICATION_NO_ANCHOR = "SIN_ANCLA"

#: Máximo de empresas que se envían a la IA en cada llamada (evita que el
#: modelo alucine por recibir listas muy largas). Configurable en
#: ``[expectations].ai_payload_limit``.
AI_PAYLOAD_LIMIT = 30

#: Orden de presentación: primero lo barato vs expectativas, luego lo
#: alineado, lo que no tiene ancla de FCF, y por último lo más caro.
_CLASS_RANK: dict[str, int] = {
    CLASSIFICATION_DISCOUNTED: 0,
    CLASSIFICATION_ALIGNED: 1,
    CLASSIFICATION_NO_ANCHOR: 2,
    CLASSIFICATION_PREMIUM: 3,
}

#: Etiqueta legible (español) por clasificación, para el reporte.
_CLASS_LABEL: dict[str, str] = {
    CLASSIFICATION_DISCOUNTED: "El precio descuenta MENOS crecimiento del que la empresa entrega",
    CLASSIFICATION_ALIGNED: "El precio está alineado con el crecimiento histórico",
    CLASSIFICATION_PREMIUM: "El precio paga MÁS crecimiento del que la empresa ha demostrado",
    CLASSIFICATION_NO_ANCHOR: "Sin flujo de caja libre positivo que ancle el cálculo",
}

#: Umbrales por defecto de la lógica de clasificación revisada. Configurables
#: en ``[expectations]`` de `config.local.toml` (ver `config.example.toml`).
#:
#: ``DEFAULT_IMPLIED_GROWTH_CEILING`` es el techo de crecimiento perpetuo
#: implícito que se considera realista: por encima de él el precio es
#: exigente (PRIMA) aunque el histórico reciente haya crecido más rápido.
#: Evita que una burbuja reciente (ej. +100% de CAGR en 4 años) se lea como
#: «descuento» cuando en realidad el mercado ya paga un crecimiento
#: perpetuo agresivo.
DEFAULT_IMPLIED_GROWTH_CEILING = 0.08

#: Tope al que se amortigua el CAGR histórico a la hora de compararlo con
#: el crecimiento implícito: un CAGR del 100% no es sostenible en
#: perpetuidad, así que se recorta a este nivel para el gap.
DEFAULT_SUSTAINABLE_GROWTH_CAP = 0.20

#: Apalancamiento máximo (deuda / (equity + deuda)) para considerar que
#: una empresa con descuento es «comprable» sin riesgo de balance.
DEFAULT_DEBT_RATIO_MAX = 0.65


@dataclass(frozen=True)
class ExpectationsCandidate:
    """Resultado del análisis de expectativas de una empresa."""

    ticker: str
    company_name: str
    sector: str | None
    current_price: float | None
    market_cap: float | None
    enterprise_value: float | None
    free_cash_flow: float | None
    fcf_years_used: int
    beta: float | None
    wacc: float | None
    fcf_yield: float | None
    implied_growth: float | None
    realized_revenue_cagr: float | None
    realized_net_income_cagr: float | None
    realized_fcf_cagr: float | None
    history_years: int
    gap_revenue: float | None
    gap_net_income: float | None
    gap_fcf: float | None
    classification: str
    warnings: tuple[str, ...] = ()
    rsi_14: float | None = None
    price_percentile_52w: float | None = None
    entry_signal: str | None = None
    # Crecimiento histórico amortiguado a un nivel sostenible (usa el gap).
    sustainable_growth: float | None = None
    # Métricas de calidad para filtrar ideas (value traps, apalancamiento).
    profit_margin: float | None = None
    net_income_positive: bool | None = None
    debt_ratio: float | None = None
    fcf_margin: float | None = None
    revenue_growth_recent: float | None = None
    quality_score: float | None = None
    debt_ratio_max: float = DEFAULT_DEBT_RATIO_MAX


# --------------------------------------------------------------------------
# Helpers numéricos (puros, sin red)
# --------------------------------------------------------------------------


def _safe_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if isfinite(result) else None


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, float(value)))


def calculate_entry_context(
    closes: Sequence[float | None],
) -> dict[str, Any]:
    """Contexto de entrada: RSI(14), percentil 52 semanas y señal técnica.

    Reutiliza el mismo concepto de RSI del ``earnings_screener`` y de
    percentiles de ``price_statistics``, empaquetado para ``expectations``:
    distingue una empresa barata vs expectativas que además está en buen
    punto de entrada, de una que ya está sobrecomprada (riesgo de corrección).

    Returns
    -------
    dict[str, Any]
        ``rsi_14``, ``price_percentile_52w`` (0-100) y ``entry_signal``
        (``"OVERBOUGHT"`` / ``"OVERSOLD"`` / ``"NEUTRAL"``), con ``None`` si
        no hay historial suficiente.
    """
    prices = pd.Series(
        [float(v) for v in closes if v is not None and isfinite(float(v))]
    )
    prices = prices[prices > 0]
    if len(prices) < 15:
        return {"rsi_14": None, "price_percentile_52w": None, "entry_signal": None}

    delta = prices.diff()
    gains = float(delta.clip(lower=0).tail(14).mean())
    losses = float((-delta.clip(upper=0)).tail(14).mean())
    rsi = 100.0 if losses == 0 else 100.0 - (100.0 / (1.0 + gains / losses))

    current = float(prices.iloc[-1])
    low = float(prices.min())
    high = float(prices.max())
    percentile = ((current - low) / (high - low) * 100.0) if high > low else 50.0

    if rsi >= 70.0 or percentile >= 90.0:
        signal = "OVERBOUGHT"
    elif rsi <= 30.0 or percentile <= 10.0:
        signal = "OVERSOLD"
    else:
        signal = "NEUTRAL"

    return {
        "rsi_14": round(rsi, 1),
        "price_percentile_52w": round(percentile, 1),
        "entry_signal": signal,
    }


#: Sufijos de listados secundarios/depositarios (ej. CDRs del NEO Exchange de
#: Canadá) que reportan una capitalización distorsionada frente a la empresa
#: subyacente. Se excluyen del screener para no generar señales falsas.
_SECONDARY_LISTING_SUFFIXES = (".NE",)


def _is_secondary_listing(ticker: str) -> bool:
    """``True`` si el ticker es un listado secundario/depositario."""
    symbol = str(ticker).strip().upper()
    return any(symbol.endswith(suffix) for suffix in _SECONDARY_LISTING_SUFFIXES)


def _normalize_company_name(value: str | None) -> str | None:
    """Normaliza un nombre de empresa para agrupar cross-listings duplicados.

    Mismo criterio que ``opportunity_screener``: minúsculas, solo alfanumérico,
    y stripping iterativo de sufijos de forma societaria y letras residuales de
    clase de yfinance (``... Inc.     R``).
    """
    if not value:
        return None
    text = str(value).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = " ".join(text.split())
    suffixes = (
        " sponsored adr", " adr", " right", " inc", " corp", " corporation",
        " ltd", " limited", " plc", " sa", " s a", " ag", " r", " b", " a",
    )
    changed = True
    while changed:
        changed = False
        for suffix in suffixes:
            if text.endswith(suffix):
                text = text[: -len(suffix)].rstrip()
                changed = True
                break
    return text or None


def _deduplicate_company_listings(
    candidates: Sequence[ExpectationsCandidate],
) -> list[ExpectationsCandidate]:
    """Conserva un único listado por empresa (el de mayor capitalización).

    Evita que cross-listings del mismo negocio (p. ej. Zurich en ZURVY/
    ZURN.SW/ZURNZ.XC o ZTO en ZTO/ZTOB.F/ZTOEF) llenen el top con duplicados.
    """
    best_by_company: dict[str, ExpectationsCandidate] = {}
    for candidate in candidates:
        normalized = _normalize_company_name(candidate.company_name)
        key = normalized or candidate.ticker
        current = best_by_company.get(key)
        if current is None or (candidate.market_cap or 0.0) > (current.market_cap or 0.0):
            best_by_company[key] = candidate
    return list(best_by_company.values())


# --------------------------------------------------------------------------
# Cálculos determinísticos (puros, testeables sin red)
# --------------------------------------------------------------------------


def compute_wacc(
    *,
    market_cap: float | None,
    total_debt: float | None,
    beta: float | None,
    risk_free_rate: float = 0.045,
    equity_risk_premium: float = 0.05,
    cost_of_debt_spread: float = 0.015,
    tax_rate: float = 0.21,
) -> float | None:
    """Calcula el WACC aproximado por CAPM + coste de deuda.

    Parameters
    ----------
    market_cap:
        Capitalización bursátil (equity value). Debe ser > 0.
    total_debt:
        Deuda total (>= 0). Si es ``None`` o negativa se trata como 0.
    beta:
        Beta de la acción. ``None`` se sustituye por ``1.0``; se recorta a
        ``[0.3, 2.5]`` para evitar costes de capital absurdos.
    risk_free_rate:
        Tasa libre de riesgo (por defecto 4.5%).
    equity_risk_premium:
        Prima de riesgo de la renta variable (por defecto 5.0%).
    cost_of_debt_spread:
        Spread sobre la libre de riesgo para el coste de la deuda
        (por defecto 1.5%).
    tax_rate:
        Tasa impositiva para el escudo fiscal de la deuda (por defecto 21%).

    Returns
    -------
    float | None
        El WACC como tanto por uno, o ``None`` si no hay capitalización
        válida o el resultado no es un número finito positivo.
    """
    equity = _safe_float(market_cap)
    if equity is None or equity <= 0:
        return None
    debt = _safe_float(total_debt)
    if debt is None or debt < 0:
        debt = 0.0

    total_value = equity + debt
    if total_value <= 0:
        return None

    beta_value = _safe_float(beta)
    if beta_value is None:
        beta_value = 1.0
    beta_value = _clamp(beta_value, 0.3, 2.5)

    cost_of_equity = risk_free_rate + beta_value * equity_risk_premium
    cost_of_debt = risk_free_rate + cost_of_debt_spread
    after_tax_cost_of_debt = cost_of_debt * (1.0 - tax_rate)

    wacc = (equity / total_value) * cost_of_equity + (
        debt / total_value
    ) * after_tax_cost_of_debt

    if not isfinite(wacc) or wacc <= 0:
        return None
    return wacc


def compute_implied_growth(
    *,
    enterprise_value: float | None,
    free_cash_flow: float | None,
    wacc: float | None,
) -> float | None:
    """Resuelve el crecimiento perpetuo implícito (reverse DCF de Gordon).

    Usa la forma cerrada exacta de ``EV = FCFF_0 * (1 + g) / (WACC - g)``:

    ``g = (EV * WACC - FCFF_0) / (EV + FCFF_0)``

    Parameters
    ----------
    enterprise_value:
        Valor de empresa (EV) actual, > 0.
    free_cash_flow:
        Flujo de caja libre normalizado de referencia (FCFF_0), > 0.
    wacc:
        Coste de capital medio ponderado, > 0.

    Returns
    -------
    float | None
        Crecimiento implícito como tanto por uno, o ``None`` si falta
        cualquier entrada, si ``FCFF_0 <= 0`` (sin ancla), o si el
        resultado no es finito.
    """
    ev = _safe_float(enterprise_value)
    fcf = _safe_float(free_cash_flow)
    w = _safe_float(wacc)
    if ev is None or fcf is None or w is None:
        return None
    if ev <= 0 or fcf <= 0 or w <= 0:
        return None

    denominator = ev + fcf
    if denominator == 0:
        return None
    growth = (ev * w - fcf) / denominator
    return growth if isfinite(growth) else None


def compute_cagr(values: Sequence[float | None], *, min_years: int = 3) -> float | None:
    """Calcula el CAGR (tasa de crecimiento anual compuesta) de una serie.

    La serie se interpreta de la más antigua a la más reciente. Se descartan
    los ``None`` (años sin dato) y se exige un mínimo de ``min_years`` puntos
    y extremos (primero y último) positivos: un crecimiento compuesto sobre
    beneficios o FCF negativos no es interpretable.

    Parameters
    ----------
    values:
        Serie temporal ordenada de la más antigua a la más reciente.
    min_years:
        Número mínimo de observaciones exigido (por defecto 3).

    Returns
    -------
    float | None
        CAGR como tanto por uno, o ``None`` si no hay datos suficientes o
        los extremos no son positivos.
    """
    cleaned = [float(v) for v in values if v is not None and isfinite(float(v))]
    if len(cleaned) < max(2, min_years):
        return None
    first = cleaned[0]
    last = cleaned[-1]
    if first <= 0 or last <= 0:
        return None
    ratio = last / first
    growth = ratio ** (1.0 / (len(cleaned) - 1)) - 1.0
    return growth if isfinite(growth) else None


def compute_expectations_gap(
    implied_growth: float | None,
    realized_growth: float | None,
) -> float | None:
    """Diferencia entre el crecimiento implícito en el precio y el realizado."""
    if implied_growth is None or realized_growth is None:
        return None
    return implied_growth - realized_growth


def classify_expectations(
    implied_growth: float | None,
    gap: float | None,
    *,
    threshold: float = 0.05,
) -> str:
    """Clasifica el desalineamiento entre expectativas implícitas y realidad.

    Parameters
    ----------
    implied_growth:
        Crecimiento implícito (tanto por uno). ``None`` → ``SIN_ANCLA``.
    gap:
        Gap de expectativas (implícito - realizado). ``None`` → ``ALINEADO``
        (no hay histórico con qué comparar, pero sí ancla de FCF).
    threshold:
        Umbral en tanto por uno (por defecto 0.05 = 5 pp) para considerar
        desalineamiento significativo.

    Returns
    -------
    str
        Una de las constantes ``CLASSIFICATION_*``.
    """
    if implied_growth is None:
        return CLASSIFICATION_NO_ANCHOR
    if gap is None:
        return CLASSIFICATION_ALIGNED
    if gap <= -threshold:
        return CLASSIFICATION_DISCOUNTED
    if gap >= threshold:
        return CLASSIFICATION_PREMIUM
    return CLASSIFICATION_ALIGNED


def _consensus_gap(
    primary_gap: float | None,
    fcf_gap: float | None,
) -> float | None:
    """Combina el gap primario (ingresos) con el de FCF para clasificar.

    Un descuento/prima solo se confirma si ingresos y FCF están de acuerdo:
    - ambos negativos → el menos negativo (exige que los dos sean claros)
    - ambos positivos → el menos positivo
    - se contradicen (uno barato, otro caro) → ``0.0`` (sin señal clara, ALINEADO)

    Si falta el gap de FCF, manda el primario.
    """
    if primary_gap is not None and fcf_gap is not None:
        if primary_gap <= 0 and fcf_gap <= 0:
            return max(primary_gap, fcf_gap)
        if primary_gap >= 0 and fcf_gap >= 0:
            return min(primary_gap, fcf_gap)
        return 0.0
    return primary_gap if primary_gap is not None else fcf_gap


def damp_growth(cagr: float | None, *, cap: float = DEFAULT_SUSTAINABLE_GROWTH_CAP) -> float | None:
    """Amortigua un CAGR histórico a un nivel sostenible para la comparación.

    Un CAGR de 4 años del +100% (p. ej. un boom de la IA) no es un ritmo
    que pueda sostenerse en perpetuidad: comparar el crecimiento implícito
    contra él produciría «descuentos» falsos. Esta función recorta el lado
    positivo del CAGR al ``cap`` (por defecto 20%) y conserva el lado
    negativo tal cual (una empresa en contracción no se disfraza).

    Returns
    -------
    float | None
        El CAGR amortiguado, o ``None`` si la entrada es ``None``.
    """
    value = _safe_float(cagr)
    if value is None:
        return None
    ceiling = max(0.0, float(cap))
    if value <= 0.0:
        return value
    return min(value, ceiling)


def classify_implied_expectations(
    implied_growth: float | None,
    revenue_cagr: float | None,
    net_income_cagr: float | None,
    fcf_cagr: float | None,
    *,
    threshold: float = 0.05,
    implied_ceiling: float = DEFAULT_IMPLIED_GROWTH_CEILING,
    sustainable_cap: float = DEFAULT_SUSTAINABLE_GROWTH_CAP,
) -> tuple[str, float | None, dict[str, float | None]]:
    """Clasifica el desalineamiento con techo de crecimiento y CAGR amortiguado.

    A diferencia de ``classify_expectations`` (que compara contra el CAGR
    crudo), aquí se aplican dos correcciones para que las recomendaciones
    sean creíbles:

    1. **Techo de crecimiento perpetuo**: si el precio ya descuenta un
       ``implied_growth`` por encima de ``implied_ceiling`` (p. ej. 8%), la
       expectativa es exigente y se clasifica como PRIMA aunque el histórico
       reciente haya crecido más.
    2. **CAGR amortiguado**: los CAGRs históricos se recortan a
       ``sustainable_cap`` antes de calcular el gap, para no premiar booms
       insostenibles.

    Returns
    -------
    tuple[str, float | None, dict[str, float | None]]
        ``(classification, consensus_gap, damped_gaps)`` donde
        ``damped_gaps`` trae ``gap_revenue``/``gap_net_income``/
        ``gap_fcf`` ya calculados con los CAGRs amortiguados.
    """
    damped_revenue = damp_growth(revenue_cagr, cap=sustainable_cap)
    damped_net_income = damp_growth(net_income_cagr, cap=sustainable_cap)
    damped_fcf = damp_growth(fcf_cagr, cap=sustainable_cap)

    gaps = {
        "gap_revenue": compute_expectations_gap(implied_growth, damped_revenue),
        "gap_net_income": compute_expectations_gap(implied_growth, damped_net_income),
        "gap_fcf": compute_expectations_gap(implied_growth, damped_fcf),
    }

    if implied_growth is None:
        return CLASSIFICATION_NO_ANCHOR, None, gaps
    if implied_growth > implied_ceiling:
        return CLASSIFICATION_PREMIUM, None, gaps

    primary = gaps["gap_revenue"] if gaps["gap_revenue"] is not None else gaps["gap_net_income"]
    consensus = _consensus_gap(primary, gaps["gap_fcf"])
    classification = classify_expectations(implied_growth, consensus, threshold=threshold)
    return classification, consensus, gaps


def _normalize_fcf(values: Sequence[float | None]) -> tuple[float | None, int]:
    """Normaliza el FCF de referencia como mediana de los últimos 3 años positivos."""
    positives = [
        float(v)
        for v in values
        if v is not None and isfinite(float(v)) and float(v) > 0
    ]
    if not positives:
        return None, 0
    sample = positives[-3:]
    return float(median(sample)), len(sample)


def compute_quality_score(
    *,
    net_income_positive: bool | None,
    debt_ratio: float | None,
    fcf_years_used: int,
    revenue_growth_recent: float | None,
    debt_ratio_max: float = DEFAULT_DEBT_RATIO_MAX,
) -> float | None:
    """Puntuación de calidad (0-1) que filtra ideas no invertibles.

    Combina cuatro señales de calidad; un dato ausente no penaliza (se omite
    del promedio) para no castigar empresas con cobertura incompleta:

    - **rentabilidad**: beneficio neto positivo (0/1).
    - **apalancamiento**: ``debt_ratio`` <= ``debt_ratio_max`` (0/1).
    - **ancla de FCF**: >= 3 años positivos → 1.0, 2 años → 0.5, si no → 0.0.
    - **crecimiento reciente**: ingresos interanuales positivos (0/1).

    Returns
    -------
    float | None
        Promedio de las señales disponibles, o ``None`` si no hay ninguna.
    """
    components: list[float] = []
    if net_income_positive is not None:
        components.append(1.0 if net_income_positive else 0.0)
    if debt_ratio is not None:
        components.append(1.0 if debt_ratio <= debt_ratio_max else 0.0)
    components.append(
        1.0 if fcf_years_used >= 3 else (0.5 if fcf_years_used == 2 else 0.0)
    )
    if revenue_growth_recent is not None:
        components.append(1.0 if revenue_growth_recent > 0.0 else 0.0)
    if not components:
        return None
    return sum(components) / len(components)


def _gordon_ev(fcff: float, wacc: float, growth: float) -> float | None:
    """Valor de empresa por el modelo de Gordon: EV = FCFF_0·(1+g)/(WACC−g)."""
    if wacc <= growth:
        return None
    return fcff * (1.0 + growth) / (wacc - growth)


def compute_scenarios(candidate: ExpectationsCandidate) -> dict[str, Any] | None:
    """Escenarios alcista/base/bajista deterministas de un candidato.

    No usa IA ni red. Base = crecimiento implícito actual; bajista = revertir
    al crecimiento sostenible realizado (mínimo 0); alcista = techo
    sostenible. Valora cada escenario con Gordon y devuelve el rango de EV,
    la pérdida/ganancia potencial y la incertidumbre. Devuelve ``None`` si no
    hay ancla (sin FCF, WACC o crecimiento implícito).
    """
    implied = _safe_float(candidate.implied_growth)
    wacc = _safe_float(candidate.wacc)
    fcff = _safe_float(candidate.free_cash_flow)
    if implied is None or wacc is None or fcff is None or fcff <= 0:
        return None

    bear_growth = _safe_float(candidate.sustainable_growth)
    if bear_growth is None:
        bear_growth = damp_growth(candidate.realized_revenue_cagr)
    bear_growth = max(0.0, bear_growth or 0.0)

    bull_growth = DEFAULT_SUSTAINABLE_GROWTH_CAP

    ceiling = wacc - 0.005  # el modelo exige g < WACC
    base_growth = min(implied, ceiling)
    bear_growth = min(bear_growth, ceiling)
    bull_growth = min(bull_growth, ceiling)

    base_ev = _gordon_ev(fcff, wacc, base_growth)
    bear_ev = _gordon_ev(fcff, wacc, bear_growth)
    bull_ev = _gordon_ev(fcff, wacc, bull_growth)
    if base_ev is None or bear_ev is None or bull_ev is None or base_ev <= 0:
        return None

    return {
        "base_growth": base_growth,
        "bear_growth": bear_growth,
        "bull_growth": bull_growth,
        "base_ev": base_ev,
        "bear_ev": bear_ev,
        "bull_ev": bull_ev,
        "potential_loss_pct": bear_ev / base_ev - 1.0,
        "potential_upside_pct": bull_ev / base_ev - 1.0,
        "uncertainty_spread_pct": (bull_ev - bear_ev) / base_ev,
    }


def _extract_annual_series(
    statements: pd.DataFrame | None,
    row_candidates: tuple[str, ...],
) -> list[float]:
    """Extrae una fila de un DataFrame anual de yfinance, de la más antigua a la más reciente.

    ``statements`` tiene las etiquetas de fila en el índice y las fechas de
    cierre (de la más reciente a la más antigua) como columnas. Se busca la
    primera fila cuya etiqueta coincida (sin distinguir mayúsculas) con
    alguna de ``row_candidates`` y se devuelven sus valores en orden
    cronológico, omitiendo ``NaN``/``None``.

    Parameters
    ----------
    statements:
        DataFrame anual (p. ej. ``Ticker.financials`` o ``Ticker.cashflow``).
    row_candidates:
        Etiquetas de fila aceptadas, en orden de preferencia.

    Returns
    -------
    list[float]
        Valores numéricos de la fila, del año más antiguo al más reciente.
    """
    if statements is None:
        return []
    if hasattr(statements, "empty") and statements.empty:
        return []

    index_labels = [str(label).strip().lower() for label in statements.index]
    chosen = None
    for candidate in row_candidates:
        target = candidate.strip().lower()
        for idx, label in enumerate(index_labels):
            if label == target:
                chosen = statements.iloc[idx]
                break
        if chosen is not None:
            break
    if chosen is None:
        return []

    values: list[float] = []
    for column in reversed(statements.columns):
        value = _safe_float(chosen[column])
        if value is not None:
            values.append(value)
    return values


# --------------------------------------------------------------------------
# Recopilación de datos y análisis por ticker (usa yfinance)
# --------------------------------------------------------------------------


def _extract_fcf_series(cashflow: pd.DataFrame | None) -> list[float]:
    """Devuelve la serie anual de FCF, con fallback a OCF - capex."""
    fcf = _extract_annual_series(cashflow, ("Free Cash Flow",))
    if fcf:
        return fcf

    operating_cash_flow = _extract_annual_series(
        cashflow, ("Operating Cash Flow",)
    )
    capex = _extract_annual_series(cashflow, ("Capital Expenditure",))
    if operating_cash_flow and len(operating_cash_flow) == len(capex):
        return [
            ocf - cap
            for ocf, cap in zip(operating_cash_flow, capex)
        ]
    return []


def analyze_expectations_ticker(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
) -> ExpectationsCandidate | None:
    """Analiza qué crecimiento está descontando el mercado en un ticker.

    Parameters
    ----------
    ticker:
        Símbolo de la empresa (se normaliza a mayúsculas).
    config:
        Configuración ya cargada. Si no se indica, se usa ``load_config()``.

    Returns
    -------
    ExpectationsCandidate | None
        El análisis, o ``None`` si no se pudo obtener un precio/market cap
        válido o falla la recopilación de datos.
    """
    symbol = str(ticker).strip().upper()
    if not symbol:
        return None

    cfg = config if config is not None else load_config()
    expectations_cfg = cfg.get("expectations", {}) or {}
    risk_free_rate = _safe_float(expectations_cfg.get("risk_free_rate", 0.045))
    equity_risk_premium = _safe_float(
        expectations_cfg.get("equity_risk_premium", 0.05)
    )
    cost_of_debt_spread = _safe_float(
        expectations_cfg.get("cost_of_debt_spread", 0.015)
    )
    tax_rate = _safe_float(expectations_cfg.get("tax_rate", 0.21))
    gap_threshold = _safe_float(expectations_cfg.get("gap_threshold", 0.05))
    min_history_years = int(expectations_cfg.get("min_history_years", 3) or 3)
    implied_ceiling = _safe_float(
        expectations_cfg.get("implied_growth_ceiling", DEFAULT_IMPLIED_GROWTH_CEILING)
    )
    sustainable_cap = _safe_float(
        expectations_cfg.get("sustainable_growth_cap", DEFAULT_SUSTAINABLE_GROWTH_CAP)
    )
    debt_ratio_max = _safe_float(
        expectations_cfg.get("debt_ratio_max", DEFAULT_DEBT_RATIO_MAX)
    )

    if risk_free_rate is None:
        risk_free_rate = 0.045
    if equity_risk_premium is None:
        equity_risk_premium = 0.05
    if cost_of_debt_spread is None:
        cost_of_debt_spread = 0.015
    if tax_rate is None:
        tax_rate = 0.21
    if gap_threshold is None:
        gap_threshold = 0.05
    if implied_ceiling is None:
        implied_ceiling = DEFAULT_IMPLIED_GROWTH_CEILING
    if sustainable_cap is None:
        sustainable_cap = DEFAULT_SUSTAINABLE_GROWTH_CAP
    if debt_ratio_max is None:
        debt_ratio_max = DEFAULT_DEBT_RATIO_MAX

    try:
        asset = yf.Ticker(symbol)
        info = asset.info or {}
        financials = asset.financials
        balance = asset.balance_sheet
        cashflow = asset.cashflow
    except Exception:
        return None

    if not info:
        return None

    history = None
    try:
        history = asset.history(period="1y", interval="1d")
    except Exception:
        history = None

    market_cap = _safe_float(info.get("marketCap"))
    if market_cap is None or market_cap <= 0:
        return None

    beta = _safe_float(info.get("beta"))
    listing_currency = info.get("currency")
    financial_currency = info.get("financialCurrency") or listing_currency
    company_name = str(
        info.get("longName") or info.get("shortName") or symbol
    )
    sector = info.get("sector")

    # Importes en USD (yfinance da estados en la moneda de reporte; la
    # capitalización, según el caso, en la moneda del listado).
    market_cap_usd = _convert_amount_to_usd(market_cap, listing_currency)

    revenue_series = _extract_annual_series(financials, ("Total Revenue",))
    net_income_series = _extract_annual_series(
        financials,
        ("Net Income", "Net Income Common Stockholders"),
    )
    debt_series = _extract_annual_series(balance, ("Total Debt",))
    cash_series = _extract_annual_series(
        balance,
        ("Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"),
    )
    fcf_series = _extract_fcf_series(cashflow)

    def _to_usd(value: float | None) -> float | None:
        return _convert_amount_to_usd(value, financial_currency)

    revenue_usd = [_to_usd(v) for v in revenue_series]
    net_income_usd = [_to_usd(v) for v in net_income_series]
    debt_usd = [_to_usd(v) for v in debt_series]
    cash_usd = [_to_usd(v) for v in cash_series]
    fcf_usd = [_to_usd(v) for v in fcf_series]

    total_debt = debt_usd[-1] if debt_usd else _to_usd(_safe_float(info.get("totalDebt")))
    total_cash = cash_usd[-1] if cash_usd else _to_usd(_safe_float(info.get("totalCash")))

    warnings: list[str] = []

    wacc = compute_wacc(
        market_cap=market_cap_usd,
        total_debt=total_debt,
        beta=beta,
        risk_free_rate=risk_free_rate,
        equity_risk_premium=equity_risk_premium,
        cost_of_debt_spread=cost_of_debt_spread,
        tax_rate=tax_rate,
    )

    fcf_norm, fcf_years = _normalize_fcf(fcf_usd)
    if fcf_norm is None:
        warnings.append(
            "Sin flujo de caja libre positivo en los últimos años: el "
            "crecimiento implícito no tiene ancla de FCF (empresa valorada "
            "por expectativas sin caja que lo respalde)."
        )

    enterprise_value = None
    if market_cap_usd is not None and market_cap_usd > 0:
        ev = market_cap_usd + (total_debt or 0.0) - (total_cash or 0.0)
        if ev > 0:
            enterprise_value = ev
    if enterprise_value is None:
        warnings.append(
            "Valor de empresa no positivo (market_cap + deuda - caja <= 0): "
            "no se puede calcular el crecimiento implícito."
        )

    implied_growth = compute_implied_growth(
        enterprise_value=enterprise_value,
        free_cash_flow=fcf_norm,
        wacc=wacc,
    )

    fcf_yield = (
        fcf_norm / enterprise_value
        if fcf_norm is not None and enterprise_value is not None and enterprise_value > 0
        else None
    )

    revenue_cagr = compute_cagr(revenue_usd, min_years=min_history_years)
    net_income_cagr = compute_cagr(net_income_usd, min_years=min_history_years)
    fcf_cagr = compute_cagr(fcf_usd, min_years=min_history_years)

    history_years = len(revenue_usd)
    if history_years < min_history_years:
        warnings.append(
            f"Histórico de ingresos corto ({history_years} año(s) < "
            f"{min_history_years}): el crecimiento realizado no es comparable."
        )

    sustainable_growth = damp_growth(revenue_cagr, cap=sustainable_cap)
    classification, consensus_gap, damped_gaps = classify_implied_expectations(
        implied_growth,
        revenue_cagr,
        net_income_cagr,
        fcf_cagr,
        threshold=gap_threshold,
        implied_ceiling=implied_ceiling,
        sustainable_cap=sustainable_cap,
    )
    gap_revenue = damped_gaps["gap_revenue"]
    gap_net_income = damped_gaps["gap_net_income"]
    gap_fcf = damped_gaps["gap_fcf"]

    if (
        classification == CLASSIFICATION_PREMIUM
        and implied_growth is not None
        and implied_growth > implied_ceiling
    ):
        warnings.append(
            f"El precio descuenta un crecimiento perpetuo del "
            f"{implied_growth * 100:.1f}% (por encima del techo sostenible del "
            f"{implied_ceiling * 100:.0f}%): expectativa exigente, se clasifica "
            "como PRIMA aunque el histórico reciente haya crecido más."
        )
    elif (
        consensus_gap is not None
        and implied_growth is not None
        and gap_revenue is not None
        and gap_fcf is not None
        and (gap_revenue > 0) != (gap_fcf > 0)
    ):
        warnings.append(
            "Gap de ingresos y de FCF se contradicen (uno barato, otro caro): "
            "sin descuento/prima claro, la clasificación queda ALINEADO."
        )

    current_price = _convert_amount_to_usd(
        _safe_float(info.get("currentPrice")), listing_currency
    )

    entry_context: dict[str, Any] = {}
    if isinstance(history, pd.DataFrame) and not history.empty:
        try:
            closes = pd.to_numeric(history["Close"], errors="coerce").dropna().tolist()
            entry_context = calculate_entry_context(closes)
        except Exception:
            entry_context = {}

    latest_revenue = revenue_usd[-1] if revenue_usd else None
    prev_revenue = revenue_usd[-2] if len(revenue_usd) >= 2 else None
    latest_net_income = net_income_usd[-1] if net_income_usd else None

    profit_margin = (
        latest_net_income / latest_revenue
        if latest_net_income is not None
        and latest_revenue is not None
        and latest_revenue > 0
        else None
    )
    net_income_positive = latest_net_income is not None and latest_net_income > 0

    debt_ratio = None
    if total_debt is not None and market_cap_usd is not None:
        base = market_cap_usd + max(0.0, total_debt)
        if base > 0:
            debt_ratio = _clamp(total_debt / base, 0.0, 1.0)

    fcf_margin = (
        fcf_norm / latest_revenue
        if fcf_norm is not None
        and latest_revenue is not None
        and latest_revenue > 0
        else None
    )
    revenue_growth_recent = (
        latest_revenue / prev_revenue - 1.0
        if latest_revenue is not None
        and prev_revenue is not None
        and prev_revenue > 0
        and latest_revenue > 0
        else None
    )
    quality_score = compute_quality_score(
        net_income_positive=net_income_positive,
        debt_ratio=debt_ratio,
        fcf_years_used=fcf_years,
        revenue_growth_recent=revenue_growth_recent,
        debt_ratio_max=debt_ratio_max,
    )

    return ExpectationsCandidate(
        ticker=symbol,
        company_name=company_name,
        sector=sector,
        current_price=current_price,
        market_cap=market_cap_usd,
        enterprise_value=enterprise_value,
        free_cash_flow=fcf_norm,
        fcf_years_used=fcf_years,
        beta=beta,
        wacc=wacc,
        fcf_yield=fcf_yield,
        implied_growth=implied_growth,
        realized_revenue_cagr=revenue_cagr,
        realized_net_income_cagr=net_income_cagr,
        realized_fcf_cagr=fcf_cagr,
        history_years=history_years,
        gap_revenue=gap_revenue,
        gap_net_income=gap_net_income,
        gap_fcf=gap_fcf,
        classification=classification,
        warnings=tuple(warnings),
        rsi_14=entry_context.get("rsi_14"),
        price_percentile_52w=entry_context.get("price_percentile_52w"),
        entry_signal=entry_context.get("entry_signal"),
        sustainable_growth=sustainable_growth,
        profit_margin=profit_margin,
        net_income_positive=net_income_positive,
        debt_ratio=debt_ratio,
        fcf_margin=fcf_margin,
        revenue_growth_recent=revenue_growth_recent,
        quality_score=quality_score,
        debt_ratio_max=debt_ratio_max,
    )


# --------------------------------------------------------------------------
# Screener y reporte
# --------------------------------------------------------------------------


def _rank_key(candidate: ExpectationsCandidate) -> tuple[float, float, float]:
    rank = _CLASS_RANK.get(candidate.classification, 9)
    gap = candidate.gap_revenue
    if gap is None:
        gap = candidate.gap_net_income
    if gap is None:
        gap = 0.0
    # En PRIMA (caro), interesa primero el gap más alto; en el resto, el más bajo.
    sort_gap = -gap if candidate.classification == CLASSIFICATION_PREMIUM else gap
    return (rank, sort_gap, -(candidate.market_cap or 0.0))


def resolve_expectations_universe(
    *,
    config: dict[str, Any] | None = None,
) -> list[str]:
    """Obtiene un universo de mercado combinando FMP + yfinance + YahooQuery.

    Mismo criterio que los demás comandos de screening: un universo aditivo
    construido a partir de los screeners de los tres proveedores, con
    duplicados eliminados.
    """
    from investmentops.data_providers.yfinance_screener import get_combined_universe

    screener_cfg = (config or {}).get("expectations", {}) or {}
    return get_combined_universe(
        config=config,
        limit_per_screener=int(screener_cfg.get("universe_limit_per_screener", 50) or 50),
        profile="portfolio",
    )


def screen_expectations(
    tickers: Iterable[str],
    *,
    limit: int = 20,
    config: dict[str, Any] | None = None,
) -> list[ExpectationsCandidate]:
    """Analiza un conjunto de tickers y los ordena por desalineamiento de expectativas.

    Parameters
    ----------
    tickers:
        Tickers a analizar (se deduplican conservando mayúsculas).
    limit:
        Número máximo de resultados a devolver.
    config:
        Configuración ya cargada.

    Returns
    -------
    list[ExpectationsCandidate]
        Candidatos ordenados (más barato vs expectativas primero) y
        truncados a ``limit``.
    """
    cfg = (config or {}).get("expectations", {}) or {}
    analysis_limit = int(cfg.get("universe_analysis_limit", 100) or 100)
    deduped = list(
        dict.fromkeys(str(value).strip().upper() for value in tickers if str(value).strip())
    )
    tickers_to_analyze = deduped[: max(1, analysis_limit)] if analysis_limit > 0 else deduped

    candidates: list[ExpectationsCandidate] = []
    for ticker in tickers_to_analyze:
        if _is_secondary_listing(ticker):
            continue
        try:
            candidate = analyze_expectations_ticker(ticker, config=config)
        except Exception:
            # Un error transitorio de red en un ticker no tumba el screener.
            continue
        if candidate is None:
            continue
        if not passes_min_price(candidate.current_price, config):
            continue
        candidates.append(candidate)

    candidates.sort(key=_rank_key)
    candidates = _deduplicate_company_listings(candidates)
    candidates.sort(key=_rank_key)
    return candidates[: max(1, int(limit))]


def _pct(value: float | None) -> str:
    if value is None:
        return "n/d"
    return f"{value * 100:+.1f}%"


def _quality_label(value: float | None) -> str:
    if value is None:
        return "n/d"
    return f"{value:.2f}"


_ENTRY_LABEL: dict[str, str] = {
    "OVERBOUGHT": "Sobrecompra",
    "OVERSOLD": "Sobreventa",
    "NEUTRAL": "Neutral",
}


def _entry_label(signal: str | None) -> str:
    if signal is None:
        return "n/d"
    return _ENTRY_LABEL.get(signal, signal)


def _num(value: float | None) -> str:
    if value is None:
        return "n/d"
    return f"{value:.1f}"


def format_expectations_candidate(candidate: ExpectationsCandidate) -> str:
    """Formatea un único candidato como texto plano para consola."""
    lines = [
        f"Expectativas del mercado: {candidate.ticker} ({candidate.company_name})",
        f"Clasificación: {candidate.classification} — {_CLASS_LABEL.get(candidate.classification, '')}",
    ]
    if candidate.current_price is not None:
        lines.append(f"Precio: ${candidate.current_price:.2f}")
    if candidate.market_cap is not None:
        lines.append(f"Market cap: ${candidate.market_cap:,.0f}")
    if candidate.enterprise_value is not None:
        lines.append(f"Enterprise value: ${candidate.enterprise_value:,.0f}")
    lines.append(f"FCF normalizado: {_usd(candidate.free_cash_flow)} "
                 f"({candidate.fcf_years_used} año(s) usados)")
    lines.append(f"WACC: {_pct(candidate.wacc)} (beta {candidate.beta or 1.0:.2f})")
    lines.append(f"FCF yield: {_pct(candidate.fcf_yield)}")
    lines.append(f"Crecimiento implícito en el precio: {_pct(candidate.implied_growth)}")
    lines.append(
        f"Crecimiento realizado (CAGR, {candidate.history_years} años): "
        f"ingresos {_pct(candidate.realized_revenue_cagr)}, "
        f"beneficio {_pct(candidate.realized_net_income_cagr)}, "
        f"FCF {_pct(candidate.realized_fcf_cagr)}"
    )
    lines.append(
        f"Gap de expectativas: ingresos {_pct(candidate.gap_revenue)}, "
        f"beneficio {_pct(candidate.gap_net_income)}, FCF {_pct(candidate.gap_fcf)}"
    )
    lines.append(
        f"Contexto de entrada: RSI(14) {_num(candidate.rsi_14)}, "
        f"percentil 52s {_num(candidate.price_percentile_52w)}%, "
        f"señal {_entry_label(candidate.entry_signal)}"
    )
    if candidate.sustainable_growth is not None:
        lines.append(
            f"Crecimiento sostenible asumido (CAGR amortiguado): "
            f"{_pct(candidate.sustainable_growth)}"
        )
    if candidate.profit_margin is not None:
        lines.append(f"Margen neto: {_pct(candidate.profit_margin)}")
    if candidate.debt_ratio is not None:
        lines.append(f"Deuda / (E+D): {_pct(candidate.debt_ratio)}")
    if candidate.fcf_margin is not None:
        lines.append(f"Margen FCF: {_pct(candidate.fcf_margin)}")
    if candidate.revenue_growth_recent is not None:
        lines.append(
            f"Crecimiento ingresos (YoY): {_pct(candidate.revenue_growth_recent)}"
        )
    if candidate.quality_score is not None:
        lines.append(f"Calidad: {candidate.quality_score:.2f}/1.00")
    scenario_summary = _scenario_summary(candidate)
    if scenario_summary:
        lines.append(f"Escenarios: {scenario_summary}")
    if candidate.warnings:
        lines.append("Advertencias:")
        for warning in candidate.warnings:
            lines.append(f"  - {warning}")
    return "\n".join(lines)


def _usd(value: float | None) -> str:
    if value is None:
        return "n/d"
    return f"${value:,.0f}"


def build_expectations_ai_payload(
    candidates: Iterable[ExpectationsCandidate],
    *,
    max_candidates: int = AI_PAYLOAD_LIMIT,
    portfolio: Any = None,
) -> dict[str, Any]:
    """Construye el contrato compacto que recibe el agente de expectativas.

    Se limita a ``max_candidates`` empresas para no saturar a la IA. Incluye el
    contexto de la cartera para que la IA sepa el efectivo disponible, pero sin
    recomendar compras solo por tener efectivo.
    """
    rows = list(candidates)[: max(1, int(max_candidates))]
    portfolio_context = {
        "cash_available": getattr(portfolio, "cash", None),
        "cash_buffer": getattr(portfolio, "cash_buffer", 0.0),
        "deployable_cash": (
            max(
                0.0,
                float(getattr(portfolio, "cash", 0.0) or 0.0)
                - float(getattr(portfolio, "cash_buffer", 0.0) or 0.0),
            )
            if portfolio is not None
            else None
        ),
        "held_tickers": [
            position.ticker for position in getattr(portfolio, "positions", ())
        ],
    }
    return {
        "screening_type": "expectations",
        "objective": (
            "Estimar qué expectativas de crecimiento descuenta el precio y "
            "presentar escenarios alcista/base/bajista con sus supuestos, "
            "riesgos y condiciones que los invalidarían. NO emitir "
            "recomendaciones de compra o venta."
        ),
        "portfolio_context": portfolio_context,
        "decision_rules": {
            "expectation_not_recommendation": True,
            "no_buy_sell_verdict": True,
            "scenario_based": True,
            "require_risks_and_invalidation": True,
            "do_not_force_buy": True,
            "no_buy_just_because_cash_available": True,
            "no_optimistic_scenario_without_evidence": True,
        },
        "classifications": {
            CLASSIFICATION_DISCOUNTED: "el precio descuenta MENOS crecimiento del que la empresa entrega (posible oportunidad)",
            CLASSIFICATION_ALIGNED: "el precio está alineado con el crecimiento histórico",
            CLASSIFICATION_PREMIUM: "el precio paga MÁS crecimiento del que la empresa ha demostrado (riesgo de corrección)",
            CLASSIFICATION_NO_ANCHOR: "sin FCF positivo que ancle el cálculo",
        },
        "candidates": [
            {
                "ticker": candidate.ticker,
                "company": candidate.company_name,
                "sector": candidate.sector,
                "classification": candidate.classification,
                "implied_growth": candidate.implied_growth,
                "realized_revenue_cagr": candidate.realized_revenue_cagr,
                "realized_net_income_cagr": candidate.realized_net_income_cagr,
                "realized_fcf_cagr": candidate.realized_fcf_cagr,
                "gap_revenue": candidate.gap_revenue,
                "gap_net_income": candidate.gap_net_income,
                "gap_fcf": candidate.gap_fcf,
                "wacc": candidate.wacc,
                "fcf_yield": candidate.fcf_yield,
                "market_cap": candidate.market_cap,
                "history_years": candidate.history_years,
                "fcf_years_used": candidate.fcf_years_used,
                "sustainable_growth": candidate.sustainable_growth,
                "profit_margin": candidate.profit_margin,
                "net_income_positive": candidate.net_income_positive,
                "debt_ratio": candidate.debt_ratio,
                "fcf_margin": candidate.fcf_margin,
                "revenue_growth_recent": candidate.revenue_growth_recent,
                "quality_score": candidate.quality_score,
                "warnings": list(candidate.warnings),
                "rsi_14": candidate.rsi_14,
                "price_percentile_52w": candidate.price_percentile_52w,
                "entry_signal": candidate.entry_signal,
                "scenarios": compute_scenarios(candidate),
            }
            for candidate in rows
        ],
        "candidate_count": len(rows),
    }


def _buy_reason(candidate: ExpectationsCandidate) -> str:
    """Razón de una frase para comprar un candidato con descuento.

    Usa el mismo gap que impulsa la clasificación (ingresos → beneficio →
    FCF) y añade FCF yield y margen para que la idea se entienda sola.
    """
    parts: list[str] = []
    if candidate.gap_revenue is not None:
        parts.append(f"gap ingresos {_pct(candidate.gap_revenue)}")
    elif candidate.gap_net_income is not None:
        parts.append(f"gap beneficio {_pct(candidate.gap_net_income)}")
    elif candidate.gap_fcf is not None:
        parts.append(f"gap FCF {_pct(candidate.gap_fcf)}")
    else:
        parts.append("descuento vs historial")
    if candidate.fcf_yield is not None:
        parts.append(f"FCF yield {_pct(candidate.fcf_yield)}")
    if candidate.profit_margin is not None:
        parts.append(f"margen {_pct(candidate.profit_margin)}")
    parts.append(f"entrada {_entry_label(candidate.entry_signal)}")
    return " · ".join(parts)


def _buy_skip_reason(candidate: ExpectationsCandidate) -> str | None:
    """Devuelve por qué un DESCUENTO no es comprable, o ``None`` si lo es.

    Los criterios se aplican en orden y un dato ausente no penaliza (solo
    excluye cuando el dato está presente y es malo), para no descartar
    empresas con cobertura incompleta.
    """
    if candidate.entry_signal == "OVERBOUGHT":
        return "descuento, pero entrada sobrecomprada (esperar corrección)"
    if (candidate.fcf_years_used or 0) < 3:
        return "descuento con menos de 3 años de FCF positivo (ancla débil)"
    if candidate.net_income_positive is False:
        return "descuento, pero con beneficio neto negativo (posible value trap)"
    if (
        candidate.debt_ratio is not None
        and candidate.debt_ratio > candidate.debt_ratio_max
    ):
        return (
            f"descuento, pero con apalancamiento alto "
            f"(deuda > {candidate.debt_ratio_max:.0%} del valor)"
        )
    if (
        candidate.revenue_growth_recent is not None
        and candidate.revenue_growth_recent <= 0
    ):
        return "descuento, pero con ingresos en contracción"
    return None


def _buy_rank_key(candidate: ExpectationsCandidate) -> tuple[float, float, float]:
    """Ordena los comprables: mayor descuento, mayor calidad, mayor FCF yield."""
    gap = candidate.gap_revenue
    if gap is None:
        gap = candidate.gap_net_income
    if gap is None:
        gap = candidate.gap_fcf
    if gap is None:
        gap = 0.0
    quality = candidate.quality_score if candidate.quality_score is not None else 0.0
    fcf_yield = candidate.fcf_yield if candidate.fcf_yield is not None else 0.0
    return (gap, -quality, -fcf_yield)


def _scenario_summary(candidate: ExpectationsCandidate) -> str:
    """Resumen compacto de escenarios para mostrar junto a un candidato."""
    scenarios = compute_scenarios(candidate)
    if not scenarios:
        return ""
    return (
        f"escenarios: base {scenarios['base_growth']:.1%}, "
        f"bajista {scenarios['bear_growth']:.1%} (pérdida potencial "
        f"{scenarios['potential_loss_pct']:.1%}), alcista "
        f"{scenarios['bull_growth']:.1%} "
        f"(+{scenarios['potential_upside_pct']:.1%}); incertidumbre "
        f"{scenarios['uncertainty_spread_pct']:.1%}"
    )


def _deterministic_reading(candidates: Sequence[ExpectationsCandidate]) -> str:
    """Frase resumen del conjunto, determinista y sin IA (sin recomendación)."""
    discounted = [
        c
        for c in candidates
        if c.classification == CLASSIFICATION_DISCOUNTED
        and _buy_skip_reason(c) is None
    ]
    premium = [c for c in candidates if c.classification == CLASSIFICATION_PREMIUM]
    if discounted and not premium:
        noun = "empresa" if len(discounted) == 1 else "empresas"
        return (
            f"hay {len(discounted)} {noun} con expectativa de descuento "
            "(el precio descuenta menos crecimiento del que entrega); "
            "son candidatas a revisión, no una orden de compra."
        )
    if premium and not discounted:
        return (
            "mayormente caro vs expectativas (el precio paga más crecimiento "
            "del que se ha demostrado); riesgo de corrección."
        )
    return "mixto o alineado con su historial."


def render_expectations_decision(
    candidates: Sequence[ExpectationsCandidate],
    *,
    reading: str | None = None,
) -> str:
    """Renderiza una lectura determinista de expectativas (sin recomendación).

    Separa en dos bloques las empresas cuya expectativa es de descuento
    (candidatas a revisión) del resto, con una razón de una frase por grupo y
    el escenario bajista/alcista con pérdida potencial e incertidumbre. La
    lista de candidatas se ordena por descuento, calidad y FCF yield.
    """
    buy: list[ExpectationsCandidate] = []
    skip_groups: dict[str, list[str]] = {}

    for candidate in candidates:
        if candidate.classification == CLASSIFICATION_DISCOUNTED:
            reason = _buy_skip_reason(candidate)
            if reason:
                skip_groups.setdefault(reason, []).append(candidate.ticker)
            else:
                buy.append(candidate)
        elif candidate.classification == CLASSIFICATION_PREMIUM:
            if (
                candidate.implied_growth is not None
                and candidate.implied_growth > DEFAULT_IMPLIED_GROWTH_CEILING
            ):
                skip_groups.setdefault(
                    "el precio descuenta un crecimiento perpetuo exigente "
                    f"(> {DEFAULT_IMPLIED_GROWTH_CEILING:.0%})", []
                ).append(candidate.ticker)
            else:
                skip_groups.setdefault(
                    "el precio paga MÁS crecimiento del que ha demostrado", []
                ).append(candidate.ticker)
        elif candidate.classification == CLASSIFICATION_NO_ANCHOR:
            skip_groups.setdefault(
                "sin FCF positivo que ancle el cálculo", []
            ).append(candidate.ticker)
        else:
            skip_groups.setdefault(
                "precio alineado con su historial", []
            ).append(candidate.ticker)

    buy.sort(key=_buy_rank_key)

    lines = [
        "## Lectura de expectativas",
        "",
        "**Respuesta corta:** este análisis es una EXPECTATIVA, no una "
        "recomendación de compra. Identifica candidatas a REVISIÓN según si el "
        "precio descuenta menos crecimiento del que la empresa entrega.",
        "",
        "**Candidatas a revisar (expectativa de descuento):**",
    ]
    if buy:
        for candidate in buy:
            line = f"- **{candidate.ticker}** — {_buy_reason(candidate)}"
            scenario = _scenario_summary(candidate)
            if scenario:
                line += f" · {scenario}"
            lines.append(line + ".")
    else:
        lines.append("- Ninguna.")

    lines.extend(["", "**Resto (expectativa no favorable o sin ancla):**"])
    if skip_groups:
        for label, tickers in skip_groups.items():
            lines.append(f"- {', '.join(tickers)} — {label}.")
    else:
        lines.append("- Ninguna.")

    lines.extend(
        [
            "",
            f"**Lectura global:** {reading or _deterministic_reading(candidates)}",
            "",
            "*Criterios para considerar una empresa candidata a revisión: "
            "`DESCUENTO_EXPECTATIVAS` (gap con CAGR amortiguado + crecimiento "
            "implícito bajo el techo sostenible) + FCF positivo ≥3 años + "
            "beneficio neto positivo + deuda no excesiva + ingresos no en "
            "contracción + entrada distinta de `OVERBOUGHT`.*",
            "",
            "*Cada escenario se invalida si: el FCF deja de ser positivo, el "
            "crecimiento realizado cae por debajo del escenario bajista, o el "
            "WACC sube hasta alcanzar el crecimiento implícito. La decisión "
            "final es siempre del usuario.*",
        ]
    )
    return "\n".join(lines)


def _fallback_expectations_summary(
    candidates: Sequence[ExpectationsCandidate],
) -> str:
    """Conclusión determinista cuando la IA no está disponible."""
    return render_expectations_decision(candidates)


def _extract_ai_reading(text: str) -> str | None:
    """Extrae solo la frase «Lectura global» de una respuesta de IA.

    Devuelve ``None`` si la respuesta no trae una lectura global corta y
    limpia; en ese caso se descarta el texto de la IA por completo.
    """
    if not text or len(text) > 1500:
        return None
    for line in text.splitlines():
        stripped = line.strip().lstrip("-*·• ").strip()
        match = re.match(
            r"(?i)(?:lectura global|reading|lectura)\s*[:\-]\s*(.+)", stripped
        )
        if match:
            reading = match.group(1).strip().rstrip(".")
            if 10 < len(reading) <= 400:
                return reading
    return None


def summarize_expectations_with_ai(
    candidates: Iterable[ExpectationsCandidate],
    *,
    config: dict[str, Any] | None = None,
) -> str:
    """Genera la sección «Decisión» del reporte de expectativas.

    La lista de COMPRAR / NO COMPRAR es **siempre determinista** y organizada
    (no depende de que la IA respete un formato): la IA solo aporta, si
    devuelve una frase limpia, la «Lectura global». Si la IA falla o responde
    desordenada, se usa la lectura global determinista.
    """
    rows = list(candidates)
    cfg = config if config is not None else load_config()
    expectations_cfg = cfg.get("expectations", {}) or {}
    max_candidates = int(
        expectations_cfg.get("ai_payload_limit", AI_PAYLOAD_LIMIT) or AI_PAYLOAD_LIMIT
    )
    capped_rows = rows[:max_candidates] if max_candidates > 0 else rows
    if not capped_rows:
        return "## Decisión\n\nNo hay candidatos con datos suficientes para resumir."

    reading: str | None = None
    try:
        portfolio = load_portfolio_profile(None, config=cfg)
    except Exception:
        portfolio = None
    payload = build_expectations_ai_payload(
        capped_rows, max_candidates=max_candidates, portfolio=portfolio
    )

    try:
        prompt = load_prompt("expectations")
    except Exception:
        return render_expectations_decision(capped_rows)

    try:
        selection = resolve_agent_provider("portfolio", cfg)
    except Exception:
        provider_name = (cfg.get("ai_providers") or {}).get("default", {}).get("provider")
        if not provider_name:
            return render_expectations_decision(capped_rows)
        selection = type("_Selection", (), {"provider": provider_name})()

    try:
        try:
            provider = build_ai_provider(selection.provider, config=cfg, timeout=600.0)
        except TypeError:
            provider = build_ai_provider(selection.provider, config=cfg)
        response = provider.complete(prompt, data=payload)
        text = str(getattr(response, "content", response)).strip()
        reading = _extract_ai_reading(text)
    except Exception:
        reading = None

    return render_expectations_decision(capped_rows, reading=reading)


def render_expectations_report(
    candidates: Iterable[ExpectationsCandidate],
    *,
    ai_summary: str | None = None,
) -> str:
    """Renderiza el reporte Markdown del análisis de expectativas."""
    rows = list(candidates)
    if not rows:
        base = (
            "# Expectativas del mercado\n\n"
            "No se encontraron empresas con datos suficientes para estimar "
            "las expectativas incorporadas en el precio."
        )
        return f"{base}\n\n{ai_summary}" if ai_summary else base

    discounted = sum(1 for c in rows if c.classification == CLASSIFICATION_DISCOUNTED)
    aligned = sum(1 for c in rows if c.classification == CLASSIFICATION_ALIGNED)
    premium = sum(1 for c in rows if c.classification == CLASSIFICATION_PREMIUM)
    no_anchor = sum(1 for c in rows if c.classification == CLASSIFICATION_NO_ANCHOR)
    buyable = sum(
        1
        for c in rows
        if c.classification == CLASSIFICATION_DISCOUNTED
        and _buy_skip_reason(c) is None
    )

    lines = [
        "# Expectativas del mercado",
        "",
        "Crecimiento perpetuo implícito en el precio (reverse DCF) frente al "
        "crecimiento histórico realmente conseguido, amortiguado a un nivel "
        "sostenible. Un gap positivo indica que el mercado paga más "
        "crecimiento del que la empresa puede sostener; un gap negativo, que "
        "descuenta menos del que entrega.",
        "",
        f"**Universo:** {len(rows)} empresa(s) analizada(s) · "
        f"{discounted} con descuento · {aligned} alineada(s) · "
        f"{premium} con prima · {no_anchor} sin ancla de FCF · "
        f"**{buyable} candidata(s) a revisar** según los criterios.",
        "",
        "| Ticker | Empresa | Sector | Implícito | Crec. sost. | Gap (rev) | Gap (FCF) | FCF yield | WACC | Margen neto | Calidad | Entrada | Clasificación |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for candidate in rows:
        lines.append(
            f"| {candidate.ticker} | {candidate.company_name} | "
            f"{candidate.sector or 'n/d'} | "
            f"{_pct(candidate.implied_growth)} | "
            f"{_pct(candidate.sustainable_growth)} | "
            f"{_pct(candidate.gap_revenue)} | "
            f"{_pct(candidate.gap_fcf)} | "
            f"{_pct(candidate.fcf_yield)} | "
            f"{_pct(candidate.wacc)} | "
            f"{_pct(candidate.profit_margin)} | "
            f"{_quality_label(candidate.quality_score)} | "
            f"{_entry_label(candidate.entry_signal)} | "
            f"{candidate.classification} |"
        )

    lines.extend(["", "## Detalle"])
    for candidate in rows:
        lines.append("")
        lines.append(format_expectations_candidate(candidate))
    if ai_summary:
        lines.extend(["", ai_summary])
    return "\n".join(lines)
