# Mejoras Implementadas en Earnings-Screener

## 1. Lógica Más Estricta para No Recomendar Compras Débiles ✅

**Archivo:** `investmentops/earnings_screener.py`

**Cambios en el prompt:**

### Umbrales Más Estrictos (ANTES → DESPUÉS):
- **Score mínimo para STRONG_OPPORTUNITY:** 80 → 85
- **Score mínimo para OPPORTUNITY:** 65 → 70
- **Score mínimo para WATCH:** 45 → 50
- **Observaciones mínimas:** 4 → 8
- **EPS Beat Rate mínimo:** 60% → 70%
- **Revenue Beat Rate mínimo:** 60% → 70%
- **Avg Next Day mínimo:** 0.5% → 2%
- **Positive Next Day Rate mínimo:** 50% → 60%
- **Spread entry/exit mínimo:** 5% → 8%
- **Growth mínimo:** positivo → >= 10%

### Nueva Lógica de Recomendación:
```python
"SOLO RECOMIENDA COMPRAR SI EL PATRÓN HISTÓRICO ES EXCEPCIONAL"
"- Score >= 85 (STRONG_OPPORTUNITY)"
"- num_earnings_observations >= 8"
"- EPS Beat Rate >= 70% y Revenue Beat Rate >= 70%"
"- Avg Next Day >= 2% y Median Next Day >= 2%"
"- Pos Rate >= 60%"
"- Revenue Growth >= 10% y EPS Growth >= 10%"
"- Spread entry/exit >= 8%"

"SI NO HAY SUFICIENTE EVIDENCIA (ESTO ES CRÍTICO):"
"RECOMIENDA EXPLÍCITAMENTE 'ESPERAR - NO HAY OPORTUNIDADES SUFICIENTEMENTE FORTES'"
```

---

## 2. Integración de 3 Proveedores de Finanzas ✅

**Archivo:** `investmentops/earnings_screener.py`

**Cambios implementados:**

### FMP como Principal (Analyst Ratings):
```python
# NEW: Enhanced fallback using 3 providers (FMP -> yfinance -> Alpha Vantage)
# Try to get analyst ratings and target prices from FMP first
analyst_ratings = None
target_price = None
try:
    from investmentops.core.orchestrator import _fetch_analyst_ratings
    analyst_ratings = _fetch_analyst_ratings(normalized)
    if analyst_ratings:
        target_price = analyst_ratings.get("target_mean_price")
except Exception:
    pass
```

### FMP para Earnings Calendar/History:
```python
# Try to get earnings calendar/history from FMP for better data
earnings_dates_fmp = None
try:
    from investmentops.data_providers.fmp_screener import FMPScreener
    fmp_screener = FMPScreener()
    earnings_fmp = fmp_screener.get_earnings_calendar(normalized)
    if earnings_fmp:
        earnings_dates_fmp = earnings_fmp
except Exception:
    pass
```

**Resultado:** Datos de earnings más precisos usando FMP como principal, yfinance como fallback, Alpha Vantage como último fallback.

---

## 3. Mejoras en Estadísticas y Ranking ✅

**Archivo:** `investmentops/earnings_screener.py`

### Umbrales de Scoring Más Estrictos:

#### A. Probabilidad de Superar Expectativas (Beats)
```python
# NUEVO: Más estricto - requiere beats >= 70% para obtener puntos
if eps_beat_rate >= 0.70:
    adjusted_eps_beat = eps_beat_rate * (0.5 + 0.5 * eps_beat_confidence)
    score_val = max(0.0, min(1.0, adjusted_eps_beat))
    add_component("eps_beat_rate", score_val, 0.20)
else:
    # Penalizar si beats < 70%
    score_val = max(0.0, min(1.0, eps_beat_rate * 0.5))  # Reducir puntos a la mitad
    add_component("eps_beat_rate_low", score_val, 0.10)  # Peso reducido
```

#### B. Tamaño de Muestra (Observaciones)
```python
# NUEVO: Más estricto - requiere >= 8 obs para buena confianza
if num_earnings_observations < 4:
    sample_confidence = 0.2  # Muy baja confianza (antes: 0.3)
elif num_earnings_observations < 8:
    sample_confidence = 0.4  # Baja confianza (antes: 0.5)
elif num_earnings_observations < 12:
    sample_confidence = 0.7  # Media confianza
else:
    sample_confidence = 1.0  # Alta confianza
add_component("sample_size_confidence", sample_confidence, 0.08)  # Peso aumentado (antes: 0.05)
```

#### C. Crecimiento (Revenue/EPS)
```python
# NUEVO: Más estricto - requiere growth >= 10% para obtener puntos
if revenue_growth >= 0.10:  # >= 10%
    normalized_rev_growth = max(0.0, min(1.0, (revenue_growth + 0.10) / 0.30))
    add_component("revenue_growth", normalized_rev_growth, 0.08)  # Peso aumentado (antes: 0.06)
else:
    # Penalizar si growth < 10%
    normalized_rev_growth = max(0.0, min(1.0, revenue_growth * 0.5))
    add_component("revenue_growth_low", normalized_rev_growth, 0.04)  # Peso reducido
```

### Clasificación Más Estricta:
```python
def classify_earnings_opportunity(score: float) -> str:
    """Clasifica la oportunidad de earnings con umbrales más estrictos."""
    if score >= 85:
        return "STRONG_OPPORTUNITY"  # Solo scores excepcionales (antes: 80)
    if score >= 70:
        return "OPPORTUNITY"  # Alto pero no excepcional (antes: 65)
    if score >= 50:
        return "WATCH"  # Potencial pero requiere más análisis (antes: 45)
    return "LOW_OPPORTUNITY"  # No recomendable para trading
```

---

## 4. IA Más Explícita sobre Qué, Cuánto y a Qué Precio ✅

**Archivo:** `investmentops/earnings_screener.py`

### Formato de Respuesta Obligatorio:
```python
"FORMATO DE RESPUESTA (OBLIGATORIO): "
"Si recomiendas comprar, responde con: "
"1) QUÉ comprar: ticker específico de la mejor oportunidad "
"2) CUÁNTAS acciones o FRACCIONES comprar (número exacto basado en precio actual y efectivo disponible) "
"3) PRECIO DE ENTRADA EXACTO: el precio máximo al que vale la pena comprar antes del earnings (rango intradía) "
"4) PRECIO DE SALIDA EXACTO: el precio al que cree que llegará la acción durante el día post-earnings (rango intradía) "
"5) Fundamentación DETALLADA: usa Median Next Day, Best/Worst Next Day, analyst ratings, beats y growth para justificar precios "
"Formato: 'COMPRAR [X.XX] acciones de [TICKER] a $XX.XX (entrada) | VENDER a $YY.YY (salida) | Razón: [explicación detallada]'. "

"Si recomiendas ESPERAR: 'ESPERAR - NO HAY OPORTUNIDADES SUFICIENTEMENTE FORTES | Mejor oportunidad: [ticker] con score [X] pero [razón específica]'. "
```

### Precio y Fracciones de Acciones:
```python
"- Entry price debe ser un precio INTRADÍA realista que pueda alcanzar antes del earnings "
"- Exit price debe ser un precio INTRADÍA realista post-earnings basado en Median Next Day y Best Next Day "
"- Usa analyst ratings (targetPrice, targetPriceUp, targetPriceDown) si están disponibles para ajustar precios "
"- NO recomiendo comprar solo porque hay efectivo disponible "
"- Solo recomienda comprar cuando el patrón histórico JUSTIFICA el riesgo al 100% "
"- Si el spread entry/exit es < 8%, recomienda ESPERAR (no vale la pena el riesgo) "
"- PUEDES COMPRAR FRACCIONES de acciones (0.5, 0.1, etc.) para usar mejor el efectivo disponible "
```

---

## Resumen de Todos los Cambios

### Umbrales Más Estrictos (Reducen Recomendaciones Débiles):
- ✅ Score STRONG_OPPORTUNITY: 80 → 85
- ✅ Score OPPORTUNITY: 65 → 70
- ✅ Score WATCH: 45 → 50
- ✅ Observaciones mínimas: 4 → 8
- ✅ EPS Beat Rate: 60% → 70%
- ✅ Revenue Beat Rate: 60% → 70%
- ✅ Avg Next Day: 0.5% → 2%
- ✅ Positive Next Day Rate: 50% → 60%
- ✅ Spread entry/exit: 5% → 8%
- ✅ Growth: positivo → >= 10%

### Integración de 3 Proveedores:
- ✅ FMP para analyst ratings (principal)
- ✅ FMP para earnings calendar/history
- ✅ yfinance como fallback
- ✅ Alpha Vantage como último fallback

### Scoring Mejorado:
- ✅ Penaliza beats < 70% (puntos reducidos a la mitad)
- ✅ Penaliza reacción < 2% (puntos reducidos)
- ✅ Penaliza growth < 10% (puntos reducidos)
- ✅ Penaliza muestra < 8 observaciones (confianza reducida)
- ✅ Peso de sample confidence aumentado (0.05 → 0.08)
- ✅ Peso de growth aumentado (0.06 → 0.08 para revenue, 0.05 → 0.07 para EPS)

### IA Más Explícita:
- ✅ Formato obligatorio: QUÉ, CUÁNTAS FRACCIONES, PRECIO ENTRADA, PRECIO SALIDA
- ✅ Instrucción explícita de fracciones de acciones
- ✅ Fundamentación detallada obligatoria
- ✅ Spread entry/exit >= 8% obligatorio
- ✅ Recomendación explícita de ESPERAR cuando no hay oportunidades fuertes

## Resultado Esperado

El earnings-screener ahora:
- ✅ NO recomienda compras cuando no vale la pena (umbrales más estrictos)
- ✅ Solo recomienda STRONG_OPPORTUNITY (score >= 85) con todos los criterios cumplidos
- ✅ Usa datos de 3 proveedores (FMP → yfinance → Alpha Vantage)
- ✅ IA es explícita sobre qué, cuántas fracciones, y a qué precio exacto
- ✅ Scoring más estricto penaliza setups débiles
- ✅ Mejor balance entre riesgo y oportunidad

## Tests Recomendados

Para verificar los cambios, crear tests unitarios que:
1. Verifiquen que scores < 85 no sean recomendados como STRONG_OPPORTUNITY
2. Verifiquen que beats < 70% sean penalizados en el scoring
3. Verifiquen que growth < 10% sea penalizado en el scoring
4. Verifiquen que muestra < 8 observaciones reduzca la confianza
5. Verifiquen que el formato de respuesta incluya qué, cuántas fracciones, y precios exactos