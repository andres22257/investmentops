# Revisión y Mejoras en Portfolio Review

## Mejoras Implementadas

### 1. Priorización de Noticias Más Recientes ✅

**Problema:** Las noticias mixtas no priorizaban las más recientes, lo que podía diluir el sentimiento actual.

**Solución:** Implementado ponderación por fecha de noticias.

**Archivo:** `investmentops/core/orchestrator.py` - `review_portfolio()`

**Cambio:**
```python
# NEW: Prioritize most recent news with higher weight
# Collect all news items with their dates
news_items_with_dates = []
for analysis in result.analysis_results:
    sm = getattr(analysis, "supporting_metrics", None)
    if not sm or not isinstance(sm, dict):
        continue
    relevant = sm.get("relevant_news")
    if not relevant:
        continue
    
    for item in relevant:
        news_date = item.get("published_at") or item.get("date") or item.get("published")
        news_items_with_dates.append({
            "item": item,
            "date": news_date,
        })

# Sort by date (most recent first)
if news_items_with_dates:
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    
    def parse_date(date_str):
        if not date_str:
            return None
        try:
            for fmt in ["%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"]:
                try:
                    return datetime.strptime(date_str, fmt)
                except ValueError:
                    continue
            return None
        except Exception:
            return None
    
    news_items_with_dates.sort(
        key=lambda x: parse_date(x["date"]) or datetime.min,
        reverse=True
    )
    
    # Calculate weighted sentiment (more recent = higher weight)
    for idx, news_item in enumerate(news_items_with_dates):
        item = news_item["item"]
        date_str = news_item["date"]
        parsed_date = parse_date(date_str)
        
        # Weight decreases with age (most recent = weight 1.0, older = lower)
        if parsed_date:
            days_old = (now - parsed_date).days if parsed_date.tzinfo else (now - parsed_date.replace(tzinfo=timezone.utc)).days
            weight = max(0.1, 1.0 - (days_old / 30.0))  # Decay over 30 days
        else:
            weight = 0.5  # Default weight if no date
        
        text = f"{item.get('title','')} {item.get('summary','') or ''}".lower()
        for t in pos_tokens:
            if t in text:
                weighted_pos += weight
        for t in neg_tokens:
            if t in text:
                weighted_neg += weight
```

**Resultado:**
- Noticias ordenadas por fecha (más recientes primero)
- Ponderación por fecha: más recientes tienen más peso
- Decaimiento del peso en 30 días (news viejas pierden relevancia)
- Mensaje actualizado: "ponderado por fecha, más recientes tienen más peso"

---

## Otras Mejoras Posibles (No Implementadas)

### 1. Sección de Riesgos Clave Basada en Noticias ⭐

**Descripción:** Agregar una sección que identifique riesgos clave basados en noticias negativas recientes.

**Implementación propuesta:**
```python
# Agregar después del análisis de sentimiento
if sentiment == "negative" and weighted_neg > 2.0:
    lines.append("**⚠️ Riesgos Clave Identificados:**")
    lines.append("- Noticias negativas recientes sugieren riesgos potenciales")
    lines.append("- Monitorear de cerca los catalysts negativos identificados")
    lines.append("")
```

**Beneficio:** Identificación rápida de riesgos para no perder dinero.

---

### 2. Notas Temporales en Recomendaciones ⭐

**Descripción:** Agregar notas temporales basadas en catalysts de noticias recientes.

**Implementación propuesta:**
```python
# Si hay noticias positivas recientes
if sentiment == "positive" and weighted_pos > 2.0:
    lines.append("**Nota temporal:** Catalyzts positivos recientes pueden impulsar el precio a corto plazo.")
    lines.append("")

# Si hay noticias negativas recientes
if sentiment == "negative" and weighted_neg > 2.0:
    lines.append("**Nota temporal:** Catalysts negativos recientes pueden presionar el precio a corto plazo.")
    lines.append("")
```

**Beneficio:** Contexto temporal para decisiones de entrada/salida.

---

### 3. Filtrado de Noticias Complementarias por Relevancia ⭐

**Descripción:** La sección de noticias complementarias muestra noticias que pueden no ser relevantes. Filtrar por keywords importantes.

**Implementación propuesta:**
```python
# Filtrar noticias por keywords relevantes
relevant_keywords = ["earnings", "guidance", "merger", "acquisition", "regulation", "lawsuit", "product", "revenue", "profit"]
filtered_news = [news for news in news_list if any(kw in news.title.lower() for kw in relevant_keywords)]
```

**Beneficio:** Solo noticias realmente relevantes para decisiones de inversión.

---

### 4. Consolidación de Noticias por Sentimiento ⭐

**Descripción:** Agrupar noticias por sentimiento en lugar de mostrar todas cronológicamente.

**Implementación propuesta:**
```python
# Agrupar noticias por sentimiento
positive_news = [news for news in news_list if any(kw in news.title.lower() for kw in pos_tokens)]
negative_news = [news for news in news_list if any(kw in news.title.lower() for kw in neg_tokens)]

if positive_news:
    lines.append("### Noticias Positivas Recientes")
    for news in positive_news[:3]:
        lines.append(f"- {news.title}")

if negative_news:
    lines.append("### Noticias Negativas Recientes")
    for news in negative_news[:3]:
        lines.append(f"- {news.title}")
```

**Beneficio:** Más fácil ver balance de noticias positivas vs negativas.

---

## Resumen

### Mejoras Implementadas:
1. ✅ Priorización de noticias más recientes con ponderación por fecha
2. ✅ Decaimiento del peso en 30 días
3. ✅ Mensaje actualizado indicando ponderación por fecha

### Mejoras Propuestas (No Implementadas):
1. ⭐ Sección de Riesgos Clave basada en noticias negativas
2. ⭐ Notas temporales basadas en catalysts de noticias
3. ⭐ Filtrado de noticias complementarias por relevancia
4. ⭐ Consolidación de noticias por sentimiento

**Resultado:** La lógica de noticias ahora prioriza las más recientes con ponderación por fecha, resolviendo el problema de noticias mixtas.