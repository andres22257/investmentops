# Propuesta de Mejoras para Portfolio Review

## Estado Actual de Portfolio Review

**Función:** `review_portfolio()` en `investmentops/core/orchestrator.py`

**Funcionalidad actual:**
- Analiza solo posiciones existentes del portafolio
- Usa price_statistics (recommended_buy_price, recommended_sell_price, current_percentile)
- Calcula momentum (7d, 30d, 90d)
- Detecta sentimiento de noticias
- Determina estado de posición (MANTENER, VENDER, etc.)
- Genera reporte Markdown

**Limitaciones actuales:**
- No usa SEC Edgar para contexto regulatorio
- No tiene confidence score como portfolio
- No muestra fuentes de datos explícitamente (FMP, yfinance, Alpha Vantage)
- No tiene timestamp de generación
- No tiene analyst ratings como complemento
- No tiene screener_score como contexto de calidad

---

## Mejoras Aplicables desde Portfolio

### 1. SEC Edgar Data (Contexto Regulatorio) ⭐

**Causa:** Portfolio ya tiene SEC data en payload y confidence score. Portfolio-review debería tener el mismo contexto regulatorio.

**Implementación:**
```python
# En review_portfolio(), agregar para cada posición:
try:
    from investmentops.sec_edgar import fetch_filings_metadata, analyze_filings_for_insights
    
    filings_meta = fetch_filings_metadata(ticker, limit=3)
    if filings_meta:
        latest_filing = filings_meta[0]
        lines.append("**Contexto Regulatorio SEC:**")
        lines.append(f"- Último filing: {latest_filing.get('form')} ({latest_filing.get('filing_date')})")
        
        insights = analyze_filings_for_insights(ticker, limit=1)
        if insights:
            ins = insights[0]
            if ins.get("material_8k"):
                lines.append("- Material 8-K detectado (catalyst/riesgo)")
            if ins.get("guidance_change"):
                lines.append(f"- Cambio en guidance: {ins.get('guidance_change')}")
        lines.append("")
except Exception:
    pass  # No bloquear si SEC falla
```

**Beneficio:** Contexto regulatorio complementario (filings, guidance, material 8-K) para evaluar posiciones existentes.

---

### 2. Confidence Score para el Review ⭐

**Causa:** Portfolio tiene confidence score 10/10 con explicación detallada. Portfolio-review debería tener el mismo nivel de transparencia.

**Implementación:**
```python
# Calcular confidence score para cada posición
position_confidence = 0
if result and result.price_statistics:
    ps = result.price_statistics
    if ps.current_price is not None:
        position_confidence += 1
    if ps.current_percentile is not None:
        position_confidence += 1
    if ps.recommended_buy_price is not None:
        position_confidence += 1
    if ps.recommended_sell_price is not None:
        position_confidence += 1

# Agregar SEC data al confidence
if filings_meta:
    position_confidence += 1

# Agregar al reporte
lines.append(f"**Nivel de confianza en el análisis:** {position_confidence}/5")
lines.append("")
```

**Beneficio:** Transparencia sobre la calidad de datos disponibles para cada posición.

---

### 3. Fuentes de Datos Explícitas ⭐

**Causa:** Portfolio muestra FMP, yfinance, Alpha Vantage, SEC EDGAR explícitamente. Portfolio-review debería hacer lo mismo.

**Implementación:**
```python
# Al inicio del reporte, agregar sección de fuentes
lines.append("## Fuentes de Datos Utilizadas")
lines.append("")
lines.append("**Datos financieros:**")
lines.append("- Financial Modeling Prep (FMP): fundamentales, ratios, analyst ratings")
lines.append("- yfinance: precios, momentum, datos de mercado")
lines.append("- Alpha Vantage: datos financieros complementarios")
lines.append("")
lines.append("**Datos regulatorios:**")
lines.append("- SEC EDGAR: filings (10-K, 10-Q, 8-K), guidance, material events")
lines.append("")
```

**Beneficio:** Transparencia sobre de dónde vienen los datos.

---

### 4. Timestamp de Generación ⭐

**Causa:** Portfolio tiene timestamp de generación. Portfolio-review debería tener el mismo.

**Implementación:**
```python
# Ya existe fecha en el reporte (línea 6169)
# Pero agregar también hora exacta
from datetime import datetime
lines.append(f"**Fecha y hora de generación:** {datetime.now().isoformat()}")
```

**Beneficio:** Rastreabilidad exacta de cuándo se generó el review.

---

### 5. Analyst Ratings como Complemento ⭐

**Causa:** Portfolio tiene analyst ratings como complemento (no principal). Portfolio-review debería hacer lo mismo.

**Implementación:**
```python
# En análisis fundamental, agregar analyst ratings
if result and result.analysis_results:
    for analysis in result.analysis_results:
        # Agregar analyst ratings si están disponibles
        metrics = getattr(analysis, "supporting_metrics", None)
        if metrics and isinstance(metrics, dict):
            target_mean_price = metrics.get("target_mean_price")
            analyst_count = metrics.get("analyst_count")
            if target_mean_price or analyst_count:
                lines.append("**Analyst Ratings (complementario):**")
                if target_mean_price:
                    lines.append(f"- Precio objetivo promedio: ${target_mean_price:.2f}")
                if analyst_count:
                    lines.append(f"- Número de analistas: {analyst_count}")
                lines.append("- (Analyst ratings son complemento, no criterio principal)")
                lines.append("")
```

**Beneficio:** Contexto de sentimiento de analistas como complemento, no como criterio principal.

---

### 6. Screener Score como Contexto de Calidad ⭐

**Causa:** Portfolio tiene screener_score como contexto de calidad. Portfolio-review debería tener el mismo.

**Implementación:**
```python
# Si los datos del ticker incluyen screener_score, mostrarlo
if result and result.analysis_results:
    for analysis in result.analysis_results:
        metrics = getattr(analysis, "supporting_metrics", None)
        if metrics and isinstance(metrics, dict):
            screener_score = metrics.get("screener_score")
            if screener_score:
                lines.append(f"**Screener Score:** {screener_score:.1f}")
                lines.append("(Indica calidad basada en screeners de valor y crecimiento)")
                lines.append("")
```

**Beneficio:** Contexto de calidad basado en screeners institucionales.

---

## Resumen de Mejoras Propuestas

| Mejora | Prioridad | Impacto | Complejidad |
|--------|-----------|---------|-------------|
| SEC Edgar Data | Alta | Alto | Media |
| Confidence Score | Alta | Alto | Baja |
| Fuentes de Datos | Media | Medio | Baja |
| Timestamp | Media | Bajo | Muy baja |
| Analyst Ratings | Media | Medio | Baja |
| Screener Score | Baja | Bajo | Baja |

---

## Recomendación de Implementación

**FASE 1 (Alta prioridad):**
1. SEC Edgar Data (contexto regulatorio)
2. Confidence Score (transparencia)

**FASE 2 (Media prioridad):**
3. Fuentes de Datos (transparencia)
4. Analyst Ratings (complemento)

**FASE 3 (Baja prioridad):**
5. Timestamp (rastreabilidad)
6. Screener Score (contexto calidad)

---

## Beneficio Global

Las mejoras harían que portfolio-review tenga el mismo nivel de transparencia y calidad de datos que portfolio:
- ✅ Contexto regulatorio SEC Edgar
- ✅ Confidence score para cada posición
- ✅ Fuentes de datos explícitas
- ✅ Timestamp de generación
- ✅ Analyst ratings como complemento
- ✅ Screener score como contexto de calidad

**Resultado:** Portfolio-review sería tan robusto y transparente como portfolio.