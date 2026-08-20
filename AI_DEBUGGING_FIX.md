# Corrección de "IA no disponible" en Earnings Screener

## Problema Identificado

El usuario reportó que el earnings-screener dice "IA no disponible" cuando la IA está disponible y funciona en otros comandos. Además, las noticias no se estaban pasando completas a la IA para su interpretación.

## Causas del Problema

### 1. Duplicación de Fetching de Noticias
Las noticias se estaban buscando dos veces:
- Una vez en `analyze_ticker_earnings_opportunity()` (línea ~1918)
- Otra vez en el payload building (línea 2841)

Esto era ineficiente y podía causar errores.

### 2. Noticias No Incluidas en Payload
El payload solo incluía:
- `news_sentiment`: etiqueta (positive/neutral/negative)
- `news_sentiment_score`: score numérico
- `recent_news_count`: cantidad de noticias

**NO incluía las noticias completas** (`recent_news`), por lo que la IA no podía interpretar si las noticias eran:
- Directamente relacionadas con el ticker
- Indirectas (sectoriales)
- Exageradamente positivas (posible "priced in")

### 3. Error Real Oculto
El bloque `except Exception` capturaba cualquier error sin mostrar el error específico, haciendo imposible debuggear.

## Solución Implementada

### 1. Almacenar Noticias Completas en Candidate

**Nuevo campo en `EarningsOpportunityCandidate`:**
```python
recent_news_items: list[dict[str, Any]] | None = None  # Actual news items for AI analysis
```

**En `analyze_ticker_earnings_opportunity()`:**
```python
news_items = _fetch_ticker_specific_news(normalized)
news_sentiment_score, news_sentiment_label = _analyze_news_sentiment(news_items)

return EarningsOpportunityCandidate(
    **candidate.__dict__,
    # ... otros campos ...
    recent_news_items=news_items,  # Store news items for AI analysis
)
```

### 2. Incluir Noticias Completas en Payload

**Payload actualizado:**
```python
"news_sentiment": candidate.news_sentiment_label or "neutral",
"news_sentiment_score": candidate.news_sentiment_score or 0.0,
"recent_news_count": candidate.recent_news_count or 0,
"recent_news": candidate.recent_news_items or [],  # Include full news items for AI interpretation
```

### 3. Eliminar Duplicación de Fetching

**Eliminado el bloque duplicado:**
```python
# REMOVED: This was causing duplication
# for candidate_data in payload["candidates"]:
#     ticker = candidate_data["ticker"]
#     news_items = _fetch_ticker_specific_news(ticker, config=cfg)
#     ...
```

### 4. Agregar Logging de Error Real

**En el bloque `except Exception`:**
```python
except Exception as e:
    # Log the actual error for debugging
    import traceback
    error_msg = f"Error en IA: {str(e)}\n{traceback.format_exc()}"
    print(f"[ERROR] {error_msg}")  # Log to console for debugging
```

### 5. Debug Logging

**Antes de llamar a la IA:**
```python
print(f"[DEBUG] Candidates for AI: {len(payload['opportunities'])}")
print(f"[DEBUG] First candidate ticker: {payload['opportunities'][0]['ticker'] if payload['opportunities'] else 'None'}")
print(f"[DEBUG] First candidate has news: {bool(payload['opportunities'][0].get('recent_news')) if payload['opportunities'] else 'None'}")
```

### 6. Actualizar Prompt para Análisis de Noticias

**Nueva sección en `earnings_trading.md`:**
```markdown
### ANÁLISIS DE NOTICIAS:
- **Revisa las noticias completas (recent_news)** para cada candidato
- **Verifica si la noticia es DIRECTAMENTE relacionada con el ticker** (menciona el nombre de la empresa o ticker)
- **Si es noticia sectorial**, indica que el impacto es INDIRECTO y menos confiable
- **Si es noticia específica del ticker**, analiza su impacto en el setup técnico
- **NOTICIAS POSITIVAS INDIRECTAS** (sectoriales) tienen menos peso que noticias directas
- **NO uses noticias sectoriales generales como criterio principal para trading**
- **Identifica si las noticias son exageradamente positivas** (pueden estar "priced in")
```

## Flujo Corregido

```
1. analyze_ticker_earnings_opportunity(ticker)
   └─> _fetch_ticker_specific_news(ticker)
   └─> _analyze_news_sentiment(news_items)
   └─> Almacena news_items en candidate.recent_news_items

2. build_earnings_screener_ai_payload(candidates)
   └─> Incluye candidate.recent_news_items en payload["opportunities"][i]["recent_news"]
   └─> NO vuelve a buscar noticias (eliminada duplicación)

3. Llamar a IA con payload completo
   └─> Payload incluye noticias completas para interpretación
   └─> Si hay error, logging muestra el error específico
```

## Próximos Pasos

1. Ejecutar `earnings-screener` para ver el error específico en la consola
2. Verificar que las noticias se incluyen en el payload (debug logging)
3. Verificar que la IA interpreta correctamente las noticias directas vs indirectas
