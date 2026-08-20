# Integración de Noticias y Sentimiento en Earnings Screener

## Problema Identificado

El usuario tenía razón: las noticias y sentimiento NO estaban integrados correctamente en el sistema de trading. Solo se usaban en el payload de IA con un sentimiento binario (positive/neutral), sin análisis real ni peso en el score.

## Solución Implementada

### 1. Análisis de Sentimiento Real

**Nueva Función:** `_analyze_news_sentiment(news_items)`

Analiza las noticias usando palabras clave positivas y negativas en inglés y español:

**Palabras Positivas:**
- beat, exceed, surpass, strong, growth, raise, upgrade, buy, outperform
- record, high, increase, rally, surge, boost, gain, profit, win
- expansion, partnership, acquisition, launch, breakthrough, success
- gana, excede, supera, fuerte, crecimiento, sube, compra, superar
- récord, alto, aumento, rally, subida, impulso, ganancia, beneficio

**Palabras Negativas:**
- miss, fall short, decline, drop, loss, cut, downgrade, sell, underperform
- weak, low, decrease, plunge, crash, fall, risk, concern, warning
- layoff, closure, bankruptcy, fraud, scandal, investigation, lawsuit
- falla, declina, baja, pérdida, recorte, venta, debajo, débil
- disminución, caída, riesgo, preocupación, advertencia, despido

**Retorna:**
- `score`: valor numérico entre -1 y 1
- `label`: "very_positive", "positive", "neutral", "negative", "very_negative"

### 2. Nuevos Campos en EarningsOpportunityCandidate

```python
news_sentiment_score: float | None = None  # Sentiment score (-1 to 1)
news_sentiment_label: str | None = None  # "very_positive", "positive", "neutral", "negative", "very_negative"
recent_news_count: int | None = None  # Number of recent news items
```

### 3. Peso en el Score

**News Sentiment (8-10% del score):**
- `very_positive`: score 1.0, peso 0.10 (catalyst muy fuerte)
- `positive`: score 0.8, peso 0.08 (catalyst bueno)
- `neutral`: score 0.5, peso 0.04 (sin impacto)
- `negative`: score 0.2, peso 0.04 (catalyst negativo)
- `very_negative`: score 0.0, peso 0.10 (penalización fuerte)

**News Count (3% del score):**
- `>= 5 noticias`: score 1.0, peso 0.03 (mucha atención = alto volumen)
- `>= 3 noticias`: score 0.7, peso 0.02 (atención moderada)
- `>= 1 noticia`: score 0.5, peso 0.01 (atención baja)
- `0 noticias`: score 0.3, peso 0.01 (sin atención)

**Momentum (6% del score - aumentado de 1%):**
- Antes: 0.01 (prioridad muy baja)
- Ahora: 0.06 (prioridad media para trading)

### 4. Ranking Actualizado

**Nuevas Prioridades en `_priority_key()`:**
```python
def _priority_key(item: EarningsOpportunityCandidate) -> tuple[int, int, int, int, int, int, int, int, int, int, int, float, str]:
    """12 prioridades en total"""
    # 1. RSI
    # 2. EMA signal
    # 3. RVOL
    # 4. Bid/Ask ratio
    # 5. Bollinger position
    # 6. Short Interest
    # 7. Put/Call Ratio
    # 8. Sector ETF Momentum
    # 9. News Sentiment (NUEVO)
    # 10. Momentum (NUEVO)
    # 11. Score
    # 12. Ticker
```

**News Sentiment Priority:**
- `very_positive`: 0 (mejor)
- `positive`: 1 (bueno)
- `neutral`: 2 (aceptable)
- `negative`: 3 (malo)
- `very_negative`: 4 (peor)

**Momentum Priority:**
- `> 0.05`: 0 (fuerte positivo = mejor)
- `> 0`: 1 (positivo leve = bueno)
- `< -0.05`: 3 (fuerte negativo = peor)
- `0 a -0.05`: 2 (negativo leve = malo)

### 5. Prompt Actualizado

**Nueva Sección:** "Métricas de Noticias y Sentimiento"

**Reglas de "PRIORIDAD QUINTA":**
- News Sentiment Very Positive + Setup Técnico Perfecto = señal de rally inminente = PRIORIDAD MÁXIMA
- News Sentiment Positive + Setup Técnico Bueno = catalyst adicional = BONUS POINTS
- News Sentiment Very Negative = riesgo alto de caída = EVITAR
- News Count Alto + Sentimiento Positivo = atención del mercado + catalyst = BONUS POINTS

**Advertencia:**
- Noticias muy positivas pueden ser "priced in" - si ya subió mucho, cuidado con buy-the-rumor-sell-the-news

### 6. Payload de IA Actualizado

```python
"recent_news": news_items,
"news_sentiment": candidate.news_sentiment_label or "neutral",
"news_sentiment_score": candidate.news_sentiment_score or 0.0,
"recent_news_count": candidate.recent_news_count or 0,
```

## Tests Unitarios

**Test de Análisis de Sentimiento:**
```
Noticias positivas - Score: 0.60, Label: very_positive [OK]
Noticias negativas - Score: -0.27, Label: negative [OK]
Noticias neutrales - Score: 0.07, Label: neutral [OK]
Sin noticias - Score: 0.00, Label: neutral [OK]
```

## Pesos Finales para Trading de Corto Plazo

**Indicadores Técnicos Actuales:** ~60%
- RSI, EMA, Bollinger, RVOL, Order Flow

**Métricas Profesionales:** ~20-25%
- Short Interest, Days to Cover, Put/Call, IV, Sector Correlation

**News Sentiment:** ~8-10%
- Sentimiento de noticias como catalyst

**Momentum:** ~6%
- Dirección del movimiento actual

**Earnings History:** ~15-20%
- Beat rates, surprises, post-earnings reactions

**Growth:** ~3-4%
- Revenue growth, EPS growth

## Conclusión

Ahora el sistema incluye análisis de sentimiento de noticias real con peso significativo en el score y ranking. Las noticias muy positivas son catalysts poderosos para trading, especialmente cuando se combinan con un setup técnico perfecto. El momentum también tiene un peso más apropiado para trading (6% en lugar de 1%).
