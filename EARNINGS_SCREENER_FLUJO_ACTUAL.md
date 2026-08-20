# Flujo Actual de Earnings-Screener (Trading Corto Plazo)

## 1. Universo de Empresas

### Fuentes de Tickers (en orden de prioridad)

**1. YahooQuery Screeners (Principal)** - 65 screeners
- **Actividad y volumen**: most_actives, most_watched, high_volume, unusual_volume, volume_leaders
- **Movimiento de precio**: day_gainers, day_losers, small/mid/large_cap_gainers/losers
- **Volatilidad**: most_volatile, high_volatility, high_beta_stocks
- **Short interest**: most_shorted_stocks, high_short_interest
- **Crecimiento y valor**: high_growth_stocks, growth_technology_stocks, undervalued_growth_stocks, growth_stocks, value_stocks
- **Indicadores técnicos**: momentum, strong_momentum, stocks_near_52_week_high/low, technical_breakouts, oversold, overbought, gap_up/low
- **Earnings catalysts**: earnings_growth, earnings_gainers/losers, earnings_surprises, earnings_this/next_week
- **Analyst ratings**: upgrades_downgrades, analyst_strong_buy, analyst_upgrades, price_target_upgrades
- **Institucional**: most_institutionally_owned/bought/sold
- **Aggressive caps**: aggressive_small_caps, small/mid_cap_most_actives

**2. Default Universe (Fallback)** - 40 tickers principales
- AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, AVGO, AMD, LLY, COST, XOM, CVX, JPM, WMT, PG, NFLX, CRM, NKE, DIS, CAT, MCD, V, MA, AXP, IBM, ORCL, SAP, ASML, INTC, QCOM, TXN, MU, SMCI, ABNB, SHOP, PLTR, PYPL, UBER, PDD, BABA, TME, EA, SNOW, AI, LMT, RTX, HON

**3. Market Candidate List (Fallback)** - Archivos locales
- tickers_potential.txt
- tmp_tickers.txt

### Tamaño del Universo
- **YahooQuery**: ~1,300 tickers (65 screeners × 20 tickers/screener)
- **Default Universe**: 40 tickers
- **Market Candidate List**: Variable (depende de archivos locales)
- **Total estimado**: ~1,300-1,500 tickers únicos

## 2. Filtrado de Candidatos

### Filtros Aplicados (en `screen_earnings_opportunities`)

1. **Filtro de earnings próximos**: Solo empresas con earnings dentro de 30 días
2. **Filtro de market cap**: Solo empresas con market cap >= min_market_cap (configurable)
3. **Filtro de datos**: Solo empresas con datos suficientes (no falla al analizar)

## 3. Cálculo de Indicadores

### Para cada ticker, se calcula:

**Indicadores Técnicos (PRINCIPALES para trading):**
- RSI 14 + señal (oversold/overbought/neutral)
- EMA 9 + EMA 21 + señal (bullish/bearish/neutral)
- Bollinger Bands (upper/lower/position)
- RVOL + señal (high/normal/low)
- Bid/Ask Ratio + señal (strong_buy/buy/sell/strong_sell)
- Current Price

**Estadísticas Históricas de Earnings (SECUNDARIAS):**
- EPS Beat Rate, Revenue Beat Rate
- Avg/Median/Max EPS/Revenue Surprise
- Avg/Median/Best/Worst Next Day Return
- Positive Next Day Rate
- EPS/Revenue Beat Streaks (4, 8 quarters)
- EPS/Revenue Trends (4, 8 quarters)
- Earnings Reaction Volatility
- Surprise-to-Reaction Correlation
- Number of Earnings Observations

**Momentum Actual:**
- Momentum actual (basado en precios recientes)
- Volatilidad

**Noticias Específicas:**
- Noticias FMP (filtradas por ticker específico)
- Noticias yfinance (filtradas por ticker específico)
- Máximo 5 noticias recientes

## 4. Scoring de Candidatos

### Función: `calculate_earnings_opportunity_score`

**Pesos de los Componentes:**

**A. Indicadores Técnicos Actuales (60% del peso total):**
- RSI Oversold: +12% (buena oportunidad)
- RSI Overbought: -15% (penalización fuerte)
- RSI Neutral: +8%
- EMA Bullish: +10%
- EMA Bearish: -10%
- Bollinger Oversold: +12%
- Bollinger Overbought: -12%
- Bollinger Neutral: +6%
- RVOL High: +8%
- RVOL Low: -8%
- RVOL Normal: +4%
- Order Flow Strong Buy: +10%
- Order Flow Strong Sell: -10%
- Order Flow Buy: +8%
- Order Flow Sell: -8%

**B. Estadísticas Históricas de Earnings (25% del peso total):**
- EPS Beat Rate >= 70%: +20%
- EPS Beat Rate < 70%: +10% (penalizado)
- Revenue Beat Rate >= 70%: +15%
- Revenue Beat Rate < 70%: +8% (penalizado)
- Post-earnings Return: +12%
- Positive Next Day Rate: +8%
- Sample Size Confidence: +8%
- Correlation Bonus: +4%

**C. Momentum Actual (15% del peso total):**
- Momentum: +3% (bajo peso, no debe dominar)

**D. Otros (Opcional):**
- Revenue Growth >= 10%: +8%
- Revenue Growth < 10%: +4% (penalizado)
- EPS Growth >= 10%: +7%
- EPS Growth < 10%: +4% (penalizado)
- Days to Earnings: +4%
- Risk Penalty: -10% (al final)

## 5. Ranking de Candidatos

### Función: `_priority_key` (en `screen_earnings_opportunities`)

**Orden de Prioridad (CRÍTICO para trading):**

1. **RSI Priority** (oversold > neutral > overbought):
   - RSI < 30: Priority 0 (mejor)
   - RSI 30-40: Priority 1 (muy bueno)
   - RSI 40-60: Priority 2 (neutral)
   - RSI 60-70: Priority 3 (malo)
   - RSI > 70: Priority 4 (peor)

2. **EMA Signal Priority** (bullish > neutral > bearish):
   - EMA Bullish: Priority 0 (mejor)
   - EMA Neutral: Priority 1 (neutral)
   - EMA Bearish: Priority 2 (peor)

3. **RVOL Priority** (high > normal > low):
   - RVOL High: Priority 0 (mejor)
   - RVOL Normal: Priority 1 (neutral)
   - RVOL Low: Priority 2 (peor)

4. **Bid/Ask Ratio Priority** (strong_buy > buy > sell > strong_sell):
   - Strong Buy: Priority 0 (mejor)
   - Buy: Priority 1 (bueno)
   - Neutral: Priority 2 (neutral)
   - Sell: Priority 3 (malo)
   - Strong Sell: Priority 4 (peor)

5. **Bollinger Position Priority** (below_lower > between > above_upper):
   - Below Lower: Priority 0 (mejor)
   - Between: Priority 1 (neutral)
   - Above Upper: Priority 2 (peor)

6. **Score** (ya incluye indicadores técnicos): Invertido (mayor score = mejor)

7. **Ticker**: Para estabilidad del ranking

**Resultado del Ranking:**
- Las empresas con setup técnico perfecto (RSI oversold + EMA bullish + RVOL high) se escogen primero
- Las empresas con setup técnico malo (RSI overbought + EMA bearish + RVOL low) se penalizan
- El score de estadísticas históricas es secundario al setup técnico

## 6. Payload Enviado a la IA

### Estructura del Payload

```python
{
    "screening_type": "earnings_screener",
    "screening_goal": "event_driven_earnings_trading",
    "risk_profile": "aggressive",
    "context_focus": "corto plazo",
    "portfolio_context": {...},
    "price_recommendations": {...},
    "analysis_priority": [
        "earnings_surprise",
        "earnings_reaction",
        "earnings_proximity",
        "beat_probability",
        "growth_acceleration",
        "momentum_secondary",
        "volatility_risk",
    ],
    "candidates": [
        {
            "ticker": "...",
            "company": "...",
            "score": 0-100,
            "classification": "STRONG_OPPORTUNITY/OPPORTUNITY/WATCH/LOW_OPPORTUNITY",
            "days_to_earnings": int,
            "earnings_date": "YYYY-MM-DD",
            "suggested_entry_price": float,
            "suggested_exit_price": float,
            # EPS metrics
            "eps_beat_rate": float,
            "avg_eps_surprise": float,
            "median_eps_surprise": float,
            "max_eps_surprise": float,
            "num_eps_beats": int,
            "num_eps_misses": int,
            "eps_beat_confidence": float,
            # Revenue metrics
            "revenue_beat_rate": float,
            "avg_revenue_surprise": float,
            "median_revenue_surprise": float,
            "max_revenue_surprise": float,
            "num_revenue_beats": int,
            "num_revenue_misses": int,
            "revenue_beat_confidence": float,
            # Post-earnings reaction
            "avg_next_day_return": float,
            "median_next_day_return": float,
            "best_next_day_return": float,
            "worst_next_day_return": float,
            "next_day_return_std": float,
            "positive_next_day_rate": float,
            "earnings_reaction_volatility": float,
            "avg_2day_return": float,
            "avg_3day_return": float,
            "avg_5day_return": float,
            # Growth and momentum
            "revenue_growth": float,
            "eps_growth": float,
            "momentum": float,
            "volatility": float,
            # Trend and consistency
            "eps_beat_streak_4": int,
            "eps_beat_streak_8": int,
            "eps_trend_4": float,
            "eps_trend_8": float,
            "revenue_trend_4": float,
            "revenue_trend_8": float,
            # Other metrics
            "beat_probability": float,
            "expectation_difficulty": str,
            "surprise_to_reaction_correlation": float,
            "num_earnings_observations": int,
            "sector": str,
            "market_cap": float,
            "is_current_holding": bool,
            # Technical indicators (PRINCIPALES)
            "rsi_14": float,
            "rsi_signal": str,
            "ema_9": float,
            "ema_21": float,
            "ema_signal": str,
            "bollinger_upper": float,
            "bollinger_lower": float,
            "bollinger_position": str,
            "rvol": float,
            "rvol_signal": str,
            "bid_ask_ratio": float,
            "order_flow_signal": str,
            "current_price": float,
            # News and sentiment
            "recent_news": [],
            "news_sentiment": str,
        }
    ]
}
```

## 7. Prompt de la IA

### Prompt Base: `prompts/earnings_trading.md`

**Instrucciones Clave:**
- Enfoque puramente TÉCNICO Y DE CORTO PLAZO
- NO evaluar calidad de negocio, valor intrínseco ni inversión a largo plazo
- Identificar SETUP TÉCNICO FAVORABLE combinado con catalyst de earnings

**Reglas de Trading (No Violar Nunca):**
- NO COMPRAR cuando: RSI > 70, Precio < EMA9, RVOL < 1.0, Bid/Ask < 1.0, Precio > Upper Bollinger
- ENTRADA IDEAL cuando: RSI 30-70, Precio > EMA9, RVOL > 2.0, Bid/Ask > 1.0, Precio entre Bollinger

**Prioridades:**
1. Setup técnico perfecto > earnings catalysts fuertes
2. Volumen Real (RVOL > 2.0) es obligatorio
3. Flujo de Órdenes Positivo (Bid/Ask > 1.0) - emoción viva
4. No Sobrecompra (RSI < 70) - evitar comprar en pico
5. Tendencia Alcista (Precio > EMA9) - no luchar contra tendencia

**Sobre Noticias:**
- Las noticias sectoriales afectan INDIRECTAMENTE a las empresas
- Solo considerar noticias DIRECTAMENTE relacionadas con el ticker específico
- Sentimiento negativo general NO es razón para evitar trading si setup técnico es perfecto

## 8. Clasificación de Oportunidades

### Umbrales de Score

- **STRONG_OPPORTUNITY**: Score >= 85 (solo scores excepcionales)
- **OPPORTUNITY**: Score >= 70 (alto pero no excepcional)
- **WATCH**: Score >= 50 (potencial pero requiere más análisis)
- **LOW_OPPORTUNITY**: Score < 50 (no recomendable para trading)

## 9. Salida del Sistema

### Reporte Markdown

Tabla con las siguientes columnas:
- Ticker, Company, Earnings, Days, Score
- EPS Beat Rate, Revenue Beat Rate
- Avg Next Day, Median Next Day, Best Next Day, Worst Next Day
- Positive Rate, Obs, Revenue Growth, Momentum, Risk
- Entry Target, Exit Target

### Resumen de IA

- Recomendación de trading basada en setup técnico
- Precios de entrada/salida específicos
- Análisis de momentum y noticias
- Nivel de confianza basado en calidad del setup técnico

## 10. Verificación

### Tests Realizados

1. **Test de Scoring**: Indicadores técnicos afectan el score
   - Setup técnico bullish: Score 73.3
   - Setup técnico bearish: Score 41.7
   - Sin indicadores técnicos: Score 66.9
   - Diferencia significativa: 31.6 puntos

2. **Test de Ranking**: Ranking prioriza indicadores técnicos
   - PERFECT (RSI=25, EMA=bullish, RVOL=high, score=70) → PRIMERO
   - NEUTRAL (RSI=50, EMA=neutral, RVOL=normal, score=80) → SEGUNDO
   - BAD (RSI=75, EMA=bearish, RVOL=low, score=85) → ÚLTIMO

## Conclusión

El flujo actual está **CORRECTAMENTE configurado para trading de corto plazo**:

✅ Universo expandido con 65 screeners de YahooQuery (~1,300 tickers)
✅ Ranking prioriza indicadores técnicos actuales (NO SEC filing days)
✅ Scoring incluye indicadores técnicos (60% del peso)
✅ Payload incluye noticias específicas del ticker y momentum
✅ Prompt enfoca en setup técnico actual en lugar de estadísticas históricas
✅ Reglas de trading basadas en indicadores técnicos

El sistema escoge empresas basándose en **setup técnico actual** para trading, no en estadísticas históricas de earnings.
