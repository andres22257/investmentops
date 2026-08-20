# Integración de Métricas Profesionales de Trading en Earnings Screener

## Problema Identificado

El usuario tenía razón: las métricas profesionales de trading (Short Interest, Days to Cover, Put/Call Ratio, Implied Volatility, Correlación Sectorial) se estaban:
1. ✅ Calculando correctamente en `_fetch_professional_trading_metrics()`
2. ✅ Agregando al `EarningsOpportunityCandidate`
3. ✅ Enviando al payload de IA
4. ❌ **NO se usaban en el cálculo del score**
5. ❌ **NO se usaban en el ranking**

Esto significaba que las métricas profesionales no tenían impacto real en la priorización de oportunidades.

## Solución Implementada

### 1. Agregar Parámetros al Score Function

**Archivo:** `investmentops/earnings_screener.py`
**Función:** `calculate_earnings_opportunity_score()`

Se agregaron los siguientes parámetros:
```python
# NEW: Professional trading metrics
short_interest: float | None = None,
short_interest_signal: str | None = None,
days_to_cover: float | None = None,
put_call_ratio: float | None = None,
put_call_signal: str | None = None,
implied_volatility: float | None = None,
iv_signal: str | None = None,
sector_etf_correlation: float | None = None,
sector_etf_ticker: str | None = None,
sector_etf_momentum: float | None = None,
```

### 2. Agregar Lógica de Scoring para Métricas Profesionales

Se agregó la sección "NEW: Professional trading metrics" después de los indicadores técnicos básicos:

**Short Interest (Prioridad de Short Squeeze):**
- `short_interest_signal == "high"` → score 1.0, peso 0.08
- `short_interest_signal == "elevated"` → score 0.8, peso 0.06
- `short_interest_signal == "normal"` → score 0.5, peso 0.04
- `short_interest_signal == "low"` → score 0.3, peso 0.02

**Days to Cover (Extensión del Short Squeeze):**
- `days_to_cover > 5` → score 1.0, peso 0.06
- `days_to_cover > 3` → score 0.8, peso 0.05
- `days_to_cover > 1` → score 0.5, peso 0.03
- `days_to_cover <= 1` → score 0.3, peso 0.02

**Put/Call Ratio (Sentimiento de Opciones):**
- `put_call_signal == "bullish"` → score 1.0, peso 0.07
- `put_call_signal == "neutral"` → score 0.5, peso 0.04
- `put_call_signal == "bearish"` → score 0.2, peso 0.04

**Implied Volatility (IV Crush Risk):**
- `iv_signal == "high"` → score 0.3, peso 0.05 (penalización por IV crush)
- `iv_signal == "normal"` → score 0.7, peso 0.05
- `iv_signal == "low"` → score 0.5, peso 0.03

**Sector ETF Correlation + Momentum:**
- `correlación > 0.7` + `momentum > 0` → score 1.0, peso 0.06
- `correlación > 0.7` + `momentum < 0` → score 0.2, peso 0.06
- `correlación > 0.4` + `momentum > 0` → score 0.7, peso 0.04
- `correlación > 0.4` + `momentum < 0` → score 0.4, peso 0.04
- `correlación < 0.4` → score 0.5, peso 0.02

### 3. Pasar Métricas al Score Function

**Archivo:** `investmentops/earnings_screener.py`
**Línea:** ~1900 en `analyze_ticker_earnings_opportunity()`

Se agregaron las métricas profesionales al llamar a `calculate_earnings_opportunity_score()`:
```python
# NEW: Professional trading metrics
short_interest=professional_metrics.get("short_interest"),
short_interest_signal=professional_metrics.get("short_interest_signal"),
days_to_cover=professional_metrics.get("days_to_cover"),
put_call_ratio=professional_metrics.get("put_call_ratio"),
put_call_signal=professional_metrics.get("put_call_signal"),
implied_volatility=professional_metrics.get("implied_volatility"),
iv_signal=professional_metrics.get("iv_signal"),
sector_etf_correlation=professional_metrics.get("sector_etf_correlation"),
sector_etf_ticker=professional_metrics.get("sector_etf_ticker"),
sector_etf_momentum=professional_metrics.get("sector_etf_momentum"),
```

### 4. Actualizar Ranking para Incluir Métricas Profesionales

**Archivo:** `investmentops/earnings_screener.py`
**Función:** `_priority_key()` en `screen_earnings_opportunities()`

Se actualizaron las prioridades de ranking de 7 a 10:
```python
def _priority_key(item: EarningsOpportunityCandidate) -> tuple[int, int, int, int, int, int, int, int, int, float, str]:
    """Prioriza por indicadores técnicos y métricas profesionales para trading corto plazo.

    Orden de prioridad:
    1. RSI (oversold > neutral > overbought)
    2. EMA signal (bullish > neutral > bearish)
    3. RVOL (high > normal > low)
    4. Bid/Ask ratio (strong_buy > buy > sell > strong_sell)
    5. Bollinger position (below_lower > between > above_upper)
    6. Short Interest (high > elevated > normal > low) - para identificar Short Squeezes
    7. Put/Call Ratio (bullish > neutral > bearish)
    8. Sector ETF Momentum (positive > negative)
    9. Score (que ya incluye indicadores técnicos y métricas profesionales)
    10. Ticker (para estabilidad)
    """
```

Se agregaron las siguientes prioridades:
- **Short Interest priority:** high (0) > elevated (1) > normal (2) > low (3)
- **Put/Call priority:** bullish (0) > neutral (1) > bearish (2)
- **Sector ETF Momentum priority:** fuerte positivo (0) > positivo leve (1) > negativo leve (2) > fuerte negativo (3)

### 5. Actualizar Prompt con Métricas Profesionales

**Archivo:** `prompts/earnings_trading.md`

Se agregó la sección "Métricas Profesionales de Trading" con:
- Explicación de Short Interest y Days to Cover (Short Squeeze Potential)
- Explicación de Put/Call Ratio (Sentimiento de Opciones)
- Explicación de Implied Volatility (IV Crush Risk)
- Explicación de Correlación Sectorial con ETFs
- Reglas de "PRIORIDAD CUARTA" para usar estas métricas en el análisis

## Tests Unitarios

Se creó `test_professional_metrics_integration.py` para verificar:

1. **Test de Score con Métricas Profesionales:**
   - Score base sin métricas profesionales: 66.30
   - Score con Short Interest alto: 71.95 (+5.65)
   - Score con Short Interest bajo: 60.38 (-5.92)
   - Diferencia entre alto vs bajo: 11.56 puntos

2. **Test de EarningsOpportunityCandidate:**
   - Verifica que todos los campos de métricas profesionales se almacenan correctamente

## Impacto en el Sistema

### Antes de la Corrección:
- Las métricas profesionales se calculaban pero no afectaban el score
- El ranking ignoraba Short Interest, Put/Call Ratio, IV, y correlación sectorial
- Una empresa con Short Interest alto era rankeada igual que una con Short Interest bajo

### Después de la Corrección:
- Las métricas profesionales contribuyen ~15-20% al score total
- El ranking prioriza empresas con Short Interest alto + Days to Cover alto (Short Squeeze potential)
- El ranking prioriza empresas con Put/Call Ratio bajo (sentimiento bullish)
- El ranking penaliza IV muy alta (IV crush risk)
- El ranking prioriza empresas con correlación sectorial alta + momentum positivo del ETF

### Peso de Métricas en el Score (CORREGIDO para Trading):
- **Indicadores Técnicos Básicos (RSI, EMA, Bollinger, RVOL, Order Flow):** ~60%
- **Métricas Profesionales (Short Interest, Put/Call, IV, Sector):** ~20-25%
- **Earnings History (Beat rates, surprises, reactions):** ~15-20%
- **Growth/Momentum:** ~5-10%

## Conclusión

Ahora el sistema completo de earnings-screener usa las métricas profesionales de trading en **TODOS los aspectos**:
1. ✅ Cálculo de métricas profesionales
2. ✅ Almacenamiento en EarningsOpportunityCandidate
3. ✅ Cálculo del score (con peso significativo)
4. ✅ Ranking de candidatos (priorizando Short Squeeze potential)
5. ✅ Payload de IA (para análisis cualitativo)
6. ✅ Prompt de IA (instrucciones de uso)

El flujo está completo y las métricas profesionales tienen impacto real en la identificación de oportunidades de trading.
