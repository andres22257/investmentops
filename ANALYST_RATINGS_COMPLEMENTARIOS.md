# Corrección: Analyst Ratings como Complemento, No Principal

## Problema

Analyst ratings fueron agregados al confidence score y payload, pero la IA no tenía instrucciones claras sobre cómo usarlos. Sin instrucciones, la IA podría darles demasiado peso en sus decisiones.

## Corrección Implementada

### Prompt Actualizado para Analyst Ratings Complementarios ✅

**Archivo:** `prompts/portfolio.md`

**Cambio agregado:**
```python
## ANALYST RATINGS (COMPLEMENTARIOS, NO PRINCIPALES)

**IMPORTANTE: Analyst Ratings COMPLEMENTAN, NO DEBEN TENER DEMASIADO PESO**

Para cada empresa, verifica si hay datos de analyst ratings disponibles:
- **target_mean_price:** Precio objetivo promedio de analistas
- **analyst_count:** Número de analistas cubriendo la empresa

**Cómo usar analyst ratings:**
- Analyst ratings **COMPLEMENTAN** el análisis fundamental y técnico
- Son datos de sentimiento, como momentum y sentimiento del mercado
- **NO deben tener demasiado peso** en la decisión final
- Fundamentales (revenue growth, earnings growth, ROE) son MÁS importantes
- Valoración (forward PE, price_to_book) es MÁS importante
- Consistencia histórica es MÁS importante
- Analyst ratings solo deben usarse como contexto adicional

**Validación cruzada inteligente:**
- Si analyst ratings son muy positivos pero fundamentales son débiles = prioriza fundamentales, no analistas
- Si analyst ratings son negativos pero fundamentales son sólidos = prioriza fundamentales, no analistas
- Si analyst ratings contradicen tus propios datos = prioriza tus datos (FMP/yfinance/Alpha Vantage), no analistas
- Si NO hay analyst ratings = evalúa normalmente con fundamentales y valoración, no penalices

**Ejemplos de uso inteligente:**
- Analyst ratings positivos + fundamentales sólidos = fuerte señal de oportunidad (pero fundamentales son clave)
- Analyst ratings negativos + fundamentales sólidos = investiga por qué discrepan, pero prioriza fundamentales
- Sin analyst ratings + fundamentales sólidos = evalúa normalmente, analyst ratings son complemento opcional

**RESUMEN:**
- Analyst ratings = complemento opcional, como momentum y sentimiento
- Fundamentales y valoración = principales criterios de decisión
- NO bases tu decisión principalmente en lo que dicen los analistas
```

## Jerarquía de Importancia en Decisiones

### 1. **PRINCIPALES (siempre priorizar):**
- Fundamentales sólidos (revenue growth, earnings growth, ROE)
- Valoración razonable (forward PE, price_to_book)
- Consistencia histórica (consistency_score)

### 2. **SECUNDARIOS (contexto adicional):**
- Momentum (momentum_30d, momentum_90d)
- Sentimiento del mercado (volume_spike)
- **Analyst ratings (target_mean_price, analyst_count)** ← COMPLEMENTARIO

### 3. **REGULATORIOS (contexto cualitativo):**
- SEC Edgar data (filings, guidance, material 8-K)

## Resultado Esperado

La IA ahora:
- ✅ Usa analyst ratings como complemento, no como criterio principal
- ✅ Prioriza fundamentales y valoración sobre lo que dicen los analistas
- ✅ Usa analyst ratings solo como contexto adicional, como momentum y sentimiento
- ✅ No penaliza empresas sin analyst ratings
- ✅ Investiga discrepancias entre analyst ratings y fundamentales

**Beneficio clave:** Decisions basadas en fundamentales sólidos y valoración, con analyst ratings como complemento opcional, no como factor determinante.