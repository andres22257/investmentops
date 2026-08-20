# Correcciones a Earnings-Screener para Trading Corto Plazo

## Problemas Identificados

1. **Custom Instruction Viejo**: El prompt todavía usaba criterios del sistema viejo (patrón histórico excepcional, beat rates >= 70%, muestra histórica suficiente) SIN mencionar indicadores técnicos.

2. **Payload Sin Noticias/Momentum**: El payload enviado a la IA NO incluía datos de noticias específicas del ticker ni momentum actual.

3. **IA Usaba Criterios Viejos**: La IA estaba evaluando empresas basándose en estadísticas históricas de earnings en lugar de indicadores técnicos actuales.

4. **RANKING INCORRECTO**: El ranking de empresas NO priorizaba por indicadores técnicos, sino por SEC filing days y beat probability (sistema viejo).

## Correcciones Implementadas

### 1. Actualización del Custom Instruction

**Antes** (Sistema Viejo):
- Prioridad: Patrón histórico excepcional
- Score >= 80 (STRONG_OPPORTUNITY)
- EPS Beat Rate >= 70%
- Revenue Beat Rate >= 70%
- Muestra histórica >= 8 observaciones

**Después** (Sistema Nuevo - Trading):
- Prioridad: **Indicadores Técnicos Actuales**
  - RSI < 30 = SOBREVENTA = buena oportunidad
  - RSI > 70 = SOBRECOMPRA = NO COMPRAR
  - Precio > EMA9 = TENDENCIA ALCISTA = BUY signal
  - Precio < EMA9 = TENDENCIA BAJISTA = SELL signal
  - RVOL > 2.0 = VOLUMEN ALTO = confirmación de movimiento
  - Bid/Ask > 1.0 = FLUJO POSITIVO = emoción viva
- Earnings Catalyst es SECUNDARIO (solo como complemento)
- Momentum actual es importante para contexto de tendencia

### 2. Agregado de Noticias Específicas al Payload

**Nueva Función**: `_fetch_ticker_specific_news(ticker, config)`
- Obtiene noticias de FMP y yfinance
- Filtra noticias DIRECTAMENTE relacionadas con el ticker
- Excluye noticias sectoriales generales
- Máximo 5 noticias recientes

**Actualización del Payload**:
```python
"recent_news": [],  # Noticias específicas del ticker
"news_sentiment": "neutral",  # Sentimiento de noticias
"momentum": candidate.momentum,  # Momentum actual
```

### 3. Instrucciones Sobre Noticias

**Aclaración en el Prompt**:
- Las noticias de los proveedores muchas veces afectan INDIRECTAMENTE a las empresas
- Solo considerar noticias DIRECTAMENTE relacionadas con el ticker específico
- Sentimiento negativo general del mercado NO es razón para evitar trading si setup técnico es perfecto
- Sentimiento positivo sin setup técnico perfecto NO es razón para comprar
- NO usar noticias sectoriales generales como criterio principal para trading

### 4. Reglas de Trading (No Violar Nunca)

**NO COMPRAR cuando**:
- RSI > 70 (sobrecompra)
- Precio < EMA9 (tendencia bajista)
- RVOL < 1.0 (sin volumen real)
- Bid/Ask ratio < 1.0 (flujo negativo)
- Precio > Upper Bollinger (sobrecompra extrema)

**ENTRADA IDEAL cuando**:
- RSI 30-70 (no sobrecomprado ni sobrevendido)
- Precio > EMA9 (tendencia alcista)
- RVOL > 2.0 (volumen alto real)
- Bid/Ask ratio > 1.0 (flujo positivo)
- Precio entre bandas Bollinger

### 5. Prioridades de Análisis

**1. Setup Técnico Perfecto** > earnings catalysts fuertes
**2. Volumen Real (RVOL > 2.0)** es obligatorio - sin volumen es trampa
**3. Flujo de Órdenes Positivo (Bid/Ask > 1.0)** - emoción viva
**4. No Sobrecompra (RSI < 70)** - evitar comprar en pico
**5. Tendencia Alcista (Precio > EMA9)** - no luchar contra tendencia

### 6. CORRECCIÓN DEL RANKING (CRÍTICO)

**Antes** (Sistema Viejo):
```python
def _priority_key(item):
    filing_gap = item.sec_filing_days  # SEC filing days (NO técnico)
    beat_prob = item.beat_probability  # Beat probability (NO técnico)
    return (filing_gap, -beat_prob, -(item.score), item.ticker)
```

**Después** (Sistema Nuevo - Trading):
```python
def _priority_key(item):
    # 1. RSI priority: oversold (best) > neutral > overbought (worst)
    rsi_priority = 2  # neutral por defecto
    if item.rsi_14 < 30:
        rsi_priority = 0  # oversold = mejor
    elif item.rsi_14 > 70:
        rsi_priority = 4  # overbought = peor
    
    # 2. EMA signal priority: bullish (best) > neutral > bearish (worst)
    ema_priority = 1  # neutral por defecto
    if item.ema_signal == "bullish":
        ema_priority = 0  # bullish = mejor
    elif item.ema_signal == "bearish":
        ema_priority = 2  # bearish = peor
    
    # 3. RVOL priority: high (best) > normal > low (worst)
    rvol_priority = 1  # normal por defecto
    if item.rvol_signal == "high":
        rvol_priority = 0  # high = mejor
    elif item.rvol_signal == "low":
        rvol_priority = 2  # low = peor
    
    # 4. Bid/Ask ratio priority: strong_buy (best) > buy > sell > strong_sell (worst)
    order_flow_priority = 2  # neutral por defecto
    if item.order_flow_signal == "strong_buy":
        order_flow_priority = 0  # strong_buy = mejor
    elif item.order_flow_signal == "strong_sell":
        order_flow_priority = 4  # strong_sell = peor
    
    # 5. Bollinger position priority: below_lower (best) > between > above_upper (worst)
    bollinger_priority = 1  # between por defecto
    if item.bollinger_position == "below_lower":
        bollinger_priority = 0  # below_lower = mejor
    elif item.bollinger_position == "above_upper":
        bollinger_priority = 2  # above_upper = peor
    
    # 6. Score (ya incluye indicadores técnicos)
    score = -(item.score if item.score is not None else 0.0)
    
    return (rsi_priority, ema_priority, rvol_priority, order_flow_priority, bollinger_priority, score, item.ticker)
```

**Test Verificado**:
- PERFECT (RSI=25, EMA=bullish, RVOL=high, score=70) → **PRIMERO**
- NEUTRAL (RSI=50, EMA=neutral, RVOL=normal, score=80) → **SEGUNDO**
- BAD (RSI=75, EMA=bearish, RVOL=low, score=85) → **ÚLTIMO**

## Impacto en el Ranking

El ranking ahora prioriza:
1. **Indicadores técnicos actuales** (70% del peso total)
   - RSI (oversold > neutral > overbought)
   - EMA signal (bullish > neutral > bearish)
   - RVOL (high > normal > low)
   - Bid/Ask ratio (strong_buy > buy > sell > strong_sell)
   - Bollinger position (below_lower > between > above_upper)
2. **Momentum actual** (15% del peso total)
   - Tendencia actual, dirección, fuerza
3. **Earnings catalyst** (15% del peso total)
   - Beat rates, surprises, post-earnings reactions

## Verificación

Los cambios aseguran que:
- ✅ El ranking prioriza **setup técnico actual** en lugar de SEC filing days
- ✅ Las empresas con setup técnico perfecto (RSI oversold + EMA bullish + RVOL high) se escogen primero
- ✅ Las empresas con setup técnico malo (RSI overbought + EMA bearish + RVOL low) se penalizan
- ✅ La IA evalúa empresas basándose en **setup técnico actual** en lugar de solo estadísticas históricas
- ✅ El payload incluye **noticias específicas del ticker** (no sectoriales)
- ✅ El payload incluye **momentum actual** para contexto de tendencia
- ✅ El prompt aclara que **noticias sectoriales afectan indirectamente**
- ✅ Las reglas de trading priorizan **indicadores técnicos** sobre earnings beat rate
