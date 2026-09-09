# investmentops/analysis_engines/sudden_move.py
"""Detección de subidas repentinas de precio y búsqueda de su explicación.

Cuando una posición sube de golpe (ej. +8-10% en un día o en pocos días),
conviene distinguir dos escenarios:

1. **Subida explicada** (earnings, guidance, upgrade, fusión, aprobación
   regulatoria, contrato, etc.): hay una razón lógica que puede sostener la
   continuación de la subida → conviene evaluar MANTENER.
2. **Subida sin explicación** (sin noticias, sin filings, sin catalizador):
   probablemente sea un desliz, especulación o pico técnico que se revertirá
   → conviene recomendar VENDER/REDUCIR.

Este módulo:

- Detecta el salto reciente de precio a partir de la serie diaria
  (``detect_sudden_surge``, puro y testeable).
- Clasifica si el salto tiene explicación lógica (``explain_surge``, puro).
- Reúne evidencia real (noticias de empresa y sector, filings SEC, volumen)
  y emite una recomendación (``analyze_sudden_move``).

El resto del orquestador consume ``analyze_sudden_move`` tanto en el reporte
Markdown como en el payload que recibe la IA.
"""

from __future__ import annotations

from typing import Any, Optional, Sequence

DEFAULT_SURGE_THRESHOLD = 0.08  # +8% en un día
DEFAULT_LOOKBACK_DAYS = 5

# ---------------------------------------------------------------------------
# Términos de explicación (se comparan en minúsculas sobre títulos de noticias)
# ---------------------------------------------------------------------------

_EARNINGS_TERMS = (
    "earnings",
    "resultados",
    "resultado trimestral",
    "quarter",
    "trimestre",
    "trimestral",
    "profit",
    "beneficio",
    "guidance",
    "revenue",
    "ingresos",
    "beat",
    "superó",
    "supera",
    "net income",
    "10-q",
    "10q",
    "q1 ",
    "q2 ",
    "q3 ",
    "q4 ",
)

_GUIDANCE_UP_TERMS = (
    "guidance",
    "outlook",
    "previsión",
    "forecast",
    "reitera",
    "eleva",
    "raises",
)

_UPGRADE_TERMS = (
    "upgrade",
    "mejora",
    "outperform",
    "price target",
    "precio objetivo",
    "raises target",
    "eleva",
    "overweight",
)

_DOWNGRADE_TERMS = (
    "downgrade",
    "rebaja",
    "recorta",
    "cuts",
    "reduce",
    "underweight",
)

_DEAL_TERMS = (
    "merger",
    "acquisition",
    "adquisición",
    "fusión",
    "fusion",
    "buyout",
    "opas",
    "partnership",
    "contract",
    "contrato",
    "acuerdo",
    "deal",
    "fda",
    "approval",
    "aprobación",
    "aprueba",
    "buyback",
    "recompra",
    "authorizes",
    "dividend",
    "dividendo",
)


def detect_sudden_surge(
    closes: Sequence[float],
    *,
    threshold: float = DEFAULT_SURGE_THRESHOLD,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
) -> dict[str, Any]:
    """Detecta un salto brusco al alza dentro de la ventana reciente.

    Parameters
    ----------
    closes:
        Serie de cierres ordenada de más antigua a más reciente.
    threshold:
        Ganancia mínima (fracción) para considerar "salto", p. ej. 0.08 = 8%.
    lookback_days:
        Número de días de trading recientes a inspeccionar.

    Returns
    -------
    dict
        ``detected`` (bool), ``surge_pct`` (ganancia detectada),
        ``surge_index`` (índice en `closes` donde terminó el salto),
        ``spread_days`` (1, 2 o 3 días en que se repartió la ganancia),
        ``change_since_surge`` (variación desde el cierre del salto hasta hoy)
        y ``days_since_surge``.
    """
    empty: dict[str, Any] = {
        "detected": False,
        "surge_pct": None,
        "surge_index": None,
        "spread_days": None,
        "change_since_surge": None,
        "days_since_surge": None,
    }
    if not closes:
        return empty
    values: list[float] = []
    for close in closes:
        try:
            value = float(close)
        except (TypeError, ValueError):
            continue
        values.append(value)
    if len(values) < 2:
        return empty

    last_index = len(values) - 1
    window_start = max(1, last_index - max(0, int(lookback_days)) + 1)

    best_pct: Optional[float] = None
    best_index: Optional[int] = None
    best_spread: int = 1

    # Saltos repartidos en 1, 2 o 3 días consecutivos.
    for span in (1, 2, 3):
        for i in range(window_start, len(values)):
            base_index = i - span
            if base_index < 0:
                continue
            base = values[base_index]
            if base <= 0:
                continue
            gain = values[i] / base - 1.0
            if gain >= threshold:
                if best_pct is None or gain > best_pct:
                    best_pct = gain
                    best_index = i
                    best_spread = span

    if best_pct is None:
        return empty

    change_since_surge: Optional[float] = None
    days_since_surge: Optional[int] = None
    if best_index is not None:
        if best_index < last_index and values[best_index] > 0:
            change_since_surge = values[last_index] / values[best_index] - 1.0
        elif best_index == last_index:
            change_since_surge = 0.0
        days_since_surge = last_index - best_index

    return {
        "detected": True,
        "surge_pct": best_pct,
        "surge_index": best_index,
        "spread_days": best_spread,
        "change_since_surge": change_since_surge,
        "days_since_surge": days_since_surge,
    }


def _any_term(text: str, terms: Sequence[str]) -> bool:
    lowered = text.lower()
    return any(term in lowered for term in terms)


def explain_surge(
    evidence: dict[str, Any],
    *,
    change_since_surge: Optional[float] = None,
) -> dict[str, Any]:
    """Clasifica si un salto tiene una explicación lógica y qué hacer.

    Parameters
    ----------
    evidence:
        Evidencia reunida: ``company_news_titles`` (list[str]),
        ``sector_news_titles`` (list[str]), ``sec_forms`` (list[str]),
        ``material_8k`` (bool), ``guidance_change`` (str|None),
        ``volume_spike`` (float|None).
    change_since_surge:
        Variación desde el cierre del salto hasta el precio actual.
        Si ya cayó más de un -5%, el salto se está revirtiendo de forma
        significativa.

    Returns
    -------
    dict
        ``explained``, ``positive``, ``reason``, ``recommendation``
        ("MANTENER", "REVISAR" o "VENDER"), ``confidence``, ``reasoning`` y ``action``.
    """
    company_titles = [str(t) for t in evidence.get("company_news_titles") or []]
    sector_titles = [str(t) for t in evidence.get("sector_news_titles") or []]
    sec_forms = [str(f) for f in evidence.get("sec_forms") or []]
    material_8k = bool(evidence.get("material_8k"))
    guidance_change = evidence.get("guidance_change")
    volume_spike = evidence.get("volume_spike")

    all_company_text = " ".join(company_titles)
    all_sector_text = " ".join(sector_titles)
    all_text = f"{all_company_text} {all_sector_text}"

    explained = False
    positive = False
    reason = ""

    if material_8k:
        explained, positive = True, True
        reason = "Evento material reportado ante la SEC (8-K)"
    elif guidance_change == "up":
        explained, positive = True, True
        reason = "La empresa elevó su guidance (perspectivas al alza)"
    elif guidance_change == "down":
        explained, positive = True, False
        reason = "La guía fue reducida: la subida contradice el fundamento"
    elif _any_term(all_text, _DEAL_TERMS):
        explained, positive = True, True
        reason = "Catalizador corporativo (fusión/adquisición/aprobación/contrato/recompra)"
    elif _any_term(all_text, _EARNINGS_TERMS):
        explained, positive = True, True
        reason = "Resultados financieros/earnings como catalizador"
    elif _any_term(all_text, _UPGRADE_TERMS):
        explained, positive = True, True
        reason = "Mejora de analistas o elevación de precio objetivo"
    elif _any_term(all_text, _DOWNGRADE_TERMS):
        explained, positive = True, False
        reason = "Rebaja de analistas: la subida carece de sustento"
    elif sector_titles and (volume_spike is None or volume_spike < 2.0):
        # Solo noticias del sector y sin volumen extremo: movimiento en línea
        # con la industria, no un catalizador específico de la empresa.
        explained, positive = True, True
        reason = "Movimiento alineado con el sector (contexto macro, sin catalizador propio)"
    else:
        explained, positive = False, False
        reason = (
            "Sin noticias ni filings que expliquen la subida"
            if not company_titles and not sec_forms
            else "Sin catalizador claro que justifique la magnitud de la subida"
        )

    # Una toma de beneficios moderada no confirma por sí sola un cambio de tendencia.
    reversing = change_since_surge is not None and change_since_surge <= -0.05

    if reversing:
        recommendation = "REVISAR"
        confidence = "Media"
        reasoning = (
            f"La subida ya se está revirtiendo (desde el salto: {change_since_surge:+.1%}). "
            "Aunque exista un catalizador, el movimiento perdió impulso; revisar la tesis "
            "sin forzar una venta mientras los fundamentales sigan vigentes."
        )
    elif explained and positive:
        recommendation = "MANTENER"
        confidence = "Alta" if (material_8k or guidance_change == "up") else "Media"
        reasoning = f"Subida explicada: {reason}. La razón justifica evaluar mantener la posición."
    elif explained and not positive:
        recommendation = "VENDER"
        confidence = "Media"
        reasoning = f"Subida contradictoria con el fundamento: {reason}."
    else:
        recommendation = "MANTENER"
        confidence = "Baja"
        reasoning = (
            f"No se encontró un catalizador claro: {reason}. "
            "La falta de noticias no confirma por sí sola un desliz; conviene mantener "
            "bajo vigilancia y confirmar una ruptura antes de vender."
        )

    if recommendation == "VENDER":
        action = (
            "Mantener la posición bajo vigilancia y confirmar una ruptura antes de vender."
        )
    elif recommendation == "REVISAR":
        action = (
            "Revisar fundamentales, soporte y horizonte de inversión; no vender automáticamente "
            "solo por la reversión del salto."
        )
    else:
        action = (
            "Mantener la posición con un stop cercano por debajo del nivel del salto "
            "y revisar en los próximos días que la subida se sostenga."
        )

    return {
        "explained": explained,
        "positive": positive,
        "reason": reason,
        "recommendation": recommendation,
        "confidence": confidence,
        "reasoning": reasoning,
        "action": action,
        "reversing": reversing,
    }


def analyze_sudden_move(
    ticker: str,
    *,
    config: dict[str, Any] | None = None,
    threshold: float = DEFAULT_SURGE_THRESHOLD,
    lookback_days: int = DEFAULT_LOOKBACK_DAYS,
) -> dict[str, Any]:
    """Detecta una subida repentina y reúne evidencia para explicarla.

    Hace fetch de datos reales (yfinance, noticias, SEC EDGAR) y devuelve un
    dict listo para el reporte y para el payload de IA. Nunca lanza: ante
    cualquier fallo devuelve ``{"ticker": ..., "detected": False}``.
    """
    result: dict[str, Any] = {"ticker": str(ticker).upper(), "detected": False}

    try:
        import yfinance as yf

        df = yf.Ticker(ticker).history(period="1y", interval="1d", auto_adjust=True)
    except Exception:
        return result

    if df is None or getattr(df, "empty", True) or "Close" not in df:
        return result

    try:
        closes = [float(c) for c in df["Close"].dropna()]
    except Exception:
        return result

    if len(closes) < 3:
        return result

    detection = detect_sudden_surge(
        closes, threshold=threshold, lookback_days=lookback_days
    )
    if not detection.get("detected"):
        return result

    result.update(detection)

    # Fecha del salto (a partir del índice de la serie de precios).
    try:
        dates = list(df.index)
        surge_index = detection.get("surge_index")
        if surge_index is not None and surge_index < len(dates):
            day = dates[surge_index]
            result["surge_date"] = day.date().isoformat() if hasattr(day, "date") else None
        else:
            result["surge_date"] = None
    except Exception:
        result["surge_date"] = None

    # Volumen del periodo (refuerza la lectura de especulación vs. catalizador).
    try:
        from investmentops.discovery import _volume_spike

        result["volume_spike"] = _volume_spike(df)
    except Exception:
        result["volume_spike"] = None

    evidence: dict[str, Any] = {
        "company_news_titles": [],
        "sector_news_titles": [],
        "sec_forms": [],
        "material_8k": False,
        "guidance_change": None,
        "volume_spike": result.get("volume_spike"),
    }

    # Noticias de la empresa y del sector.
    try:
        from investmentops.core.orchestrator import (
            _fetch_sector_news,
            fetch_and_normalize_news,
        )

        news_list = fetch_and_normalize_news(ticker, config=config) or []
        evidence["company_news_titles"] = [n.title for n in news_list[:10]]
        sector = _fetch_sector_news(ticker, max_news=5) or []
        evidence["sector_news_titles"] = [s.get("title") or "" for s in sector]
    except Exception:
        pass

    # Filings SEC y alertas (8-K material, cambio de guidance).
    try:
        from investmentops.sec_edgar import (
            analyze_filings_for_insights,
            fetch_filings_metadata,
        )

        filings = fetch_filings_metadata(ticker, limit=8) or []
        evidence["sec_forms"] = [
            f"{f.get('form')} ({f.get('filing_date')})" for f in filings
        ]
        insights = analyze_filings_for_insights(ticker, limit=1) or []
        if insights:
            insight = insights[0]
            evidence["material_8k"] = bool(insight.get("material_8k"))
            evidence["guidance_change"] = insight.get("guidance_change")
    except Exception:
        pass

    explanation = explain_surge(
        evidence, change_since_surge=detection.get("change_since_surge")
    )

    result["evidence"] = evidence
    result.update(explanation)
    return result
