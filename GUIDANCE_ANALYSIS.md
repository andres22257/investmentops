# Análisis: Guidance vs Expectativas en Earnings Trading

## El Problema Que Mencionaste

**Lo que preguntas:** ¿Hay forma de ver si la empresa supera históricamente su propio GUIDANCE (forward outlook que la empresa publica) vs las expectativas de analistas?

**Respuesta:** NO está implementado, y es **crítico**.

---

## Tipos Diferentes de "Estimados"

Es importante entender que existen 3 cosas diferentes:

### 1. **Analyst Consensus Estimate** (YA IMPLEMENTADO ✅)
- Qué piensan los analistas que va a pasar
- Fuente: Bloomberg, Yahoo Finance, etc.
- Accesible vía yfinance: `epsEstimate`, `revenueEstimate`
- En earnings_screener: comparamos actual vs consensus
- **El problema:** Diluy la señal - analistas a veces están desactualizados

### 2. **Company Guidance** (NO IMPLEMENTADO ❌ - CRÍTICO)
- Lo que la EMPRESA misma proyecta
- Publicado en earnings calls, 8-K filings, investor relations
- Ej: "Esperamos Q3 2026 revenue de $18-20B"
- **Por qué importa:**
  - Empresas conservadoras dan guidance baja → fácil de superar → patrón de +surprises
  - Empresas ambiciosas dan guidance alta → difícil de superar → patrón de -surprises
  - Correlación potencial más fuerte que analyst estimates

### 3. **Guidance Beat/Miss History** (NO IMPLEMENTADO ❌ - MÁS CRÍTICO)
- **Si históricamente la empresa supera O falla su propia guidance**
- Ej: AAPL siempre supera guidance (less risk) vs misses (more risk)
- **Por qué es crítico para trading:**
  - Empresa que siempre supera guidance = menos downside, más upside potential
  - Empresa que siempre falla guidance = más downside, menos upside
  - Este es un PATRÓN MÁS PREDECIBLE que analyst estimates

---

## ¿Qué Datos Tiene yfinance?

```python
info.get("targetPrice")           # Precio objetivo analistas
info.get("numberOfAnalysts")      # Cantidad de analistas
info.get("epsEstimate")           # EPS consensus (próximo earnings)
info.get("revenueEstimate")       # Revenue consensus
```

**Limitación:** yfinance NO proporciona:
- ✅ Company guidance (forward-looking)
- ✅ Guidance beat/miss history
- ✅ Guidance por trimestre específico

---

## Impacto en Earnings Trading

### Escenario 1: Empresa Conservadora
```
AAPL (ejemplo hipotético):
- Guidance Q3: Revenue $17.5B
- Analyst consensus: Revenue $17.8B
- Histórico: Supera guidance 85% de veces

Interpretación:
→ Guidance fácil de alcanzar (conservadora)
→ Patrón fuerte de beats vs guidance (no solo vs consensus)
→ Risk menor, upside mayor
```

### Escenario 2: Empresa Ambiciosa  
```
TSLA (ejemplo hipotético):
- Guidance Q3: Revenue $25B
- Analyst consensus: Revenue $24B
- Histórico: Falla guidance 60% de veces

Interpretación:
→ Guidance difícil (ambiciosa)
→ Patrón de misses
→ Risk mayor, downside potencial
→ Pero cuando gana, reacción puede ser violenta (superar guidance ambiciosa)
```

---

## Cómo Acceder a Guidance (Alternativas)

### Opción 1: SEC Filings (10-Q, 8-K)
```python
# No en yfinance, requeriría:
# - Edgar API (SEC)
# - Parse HTML de earnings call transcripts
# - Natural language processing para extraer guidance
```

### Opción 2: Financial APIs Mejores
- Bloomberg Terminal API (pago)
- Refinitiv/Reuters API (pago)
- Alpha Vantage (limitado, gratuito)
- Polygon.io (gratuito)

### Opción 3: Web Scraping
- Investor relations pages
- Earnings call transcripts
- Buscar patrones: "expect", "guidance", "forecast", "outlook"

### Opción 4: Simplificado (Rápido)
Usar `epsEstimate` vs `revenueEstimate` como **proxy** de guidance
- No es perfecto, pero es correlacionado
- Analistas generalmente conocen guidance
- Así podríamos al menos ver dirección

---

## Recomendación

### Para el Corto Plazo (1-2 horas):
Implementar **proxy simple**:
1. Usar `num_eps_beats` vs `num_eps_misses` ya implementado
2. Agregar lógica: si `num_eps_beats > num_eps_misses` → asume guidance conservadora
3. Si patrón claro, ajustar score de trading
4. Documentar como "PROXY - Guidance Beat History" (no guidance real)

### Para el Mediano Plazo (futuro):
1. Integrar SEC Edgar API para extraer guidance de 10-Q
2. Parse earnings call transcripts
3. Crear tabla: (quarter, guidance, actual, beat/miss)
4. Incluir en análisis de earnings screener

---

## Implementación Rápida: Guidance Beat Pattern

```python
def _classify_guidance_beat_pattern(num_beats: int, num_misses: int) -> str:
    """
    Clasifica si el patrón histórico sugiere conservadora o ambiciosa guidance.
    
    Returns:
        'CONSERVATIVE'  - Empresa supera guidance frecuentemente (beats > misses)
        'BALANCED'      - Alrededor del 50/50
        'AMBITIOUS'     - Empresa falla guidance frecuentemente (misses > beats)
        'INSUFFICIENT'  - No hay datos suficientes
    """
    if num_beats is None or num_misses is None:
        return 'INSUFFICIENT'
    
    total = num_beats + num_misses
    if total < 4:  # Menos de 4 trimestres no es significativo
        return 'INSUFFICIENT'
    
    beat_ratio = num_beats / total
    
    if beat_ratio >= 0.65:
        return 'CONSERVATIVE'  # Supera guidance 65%+ veces
    elif beat_ratio <= 0.35:
        return 'AMBITIOUS'     # Falla guidance 65%+ veces
    else:
        return 'BALANCED'      # Alrededor del 50%
```

**Agregarlo a EarningsOpportunityCandidate:**
```python
guidance_beat_pattern: str | None = None  # CONSERVATIVE, AMBITIOUS, BALANCED
```

**Usar en IA:**
- If CONSERVATIVE + num_beats alto → "Empresa supera guidance frecuentemente → lower risk"
- If AMBITIOUS + num_beats bajo → "Empresa falla guidance → higher risk"

---

## Por Qué No Está Implementado

1. **yfinance limitaciones** - No acceso directo a guidance
2. **Complejidad** - Requeriría parsing de SEC filings o transcripts
3. **Variabilidad** - Empresas con pocos trimestres de datos
4. **Estado actual del proyecto** - Se priorizó analyst consensus

---

## Conclusión

**Tu pregunta es 100% válida.** Guidance beat/miss pattern es:
- Más predecible que analyst estimates (controlado por empresa)
- Información asimétrica (trading edge)
- NO implementado actualmente ← OPORTUNIDAD

**Próximo paso:** Si quieres, implemento el "proxy simple" en 30min que usa `num_beats/num_misses` para clasificar guidance pattern.
