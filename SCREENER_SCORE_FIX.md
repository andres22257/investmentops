# Corrección: Screener Score Explícito en Payload

## Problema Identificado

El nivel de confianza reportado por la IA era 8/10 con el mensaje:
> "datos fundamentales y de valoración completos; falta el screener_score explícito, pero la presencia en varios screeners sugiere calidad suficiente"

Esto indicaba que el payload no incluía el campo `screener_score` de forma explícita, lo que reducía la confianza de la IA en su análisis.

## Solución Implementada

### 1. Agregar screener_score a Universe ✅

**Archivo:** `investmentops/core/orchestrator.py`

**Cambio en `_build_ai_signal_payload`:**
```python
clean_universe.append({
    ...
    "screeners": item.get("screeners") or [],
    "screener_score": item.get("screener_score"),  # NEW: Add explicit screener_score
    "available_metrics": item.get("available_metrics") or [],
    ...
})
```

### 2. Agregar screener_score a Ranked Candidates ✅

**Cambio en `_build_ai_signal_payload`:**
```python
candidate = {
    ...
    "warnings": item.get("warnings"),
    "screeners": item.get("screeners") or [],
    "screener_score": item.get("screener_score"),  # NEW: Add explicit screener_score
    "available_metrics": item.get("available_metrics") or [],
    "missing_metrics": item.get("missing_metrics") or [],
}
```

## Test Unitario Verificado

**test_ai_payload_enhanced.py:** ✅
- Screener score explícito en universe: OK
- Screeners list en universe: OK
- Universe: 40 campos (vs 39 antes)
- Payload tiene todos los datos mejorados para IA (incluyendo screener_score explícito)

## Resultado Esperado

El nivel de confianza de la IA debería mejorar de 8/10 a 9/10 o 10/10 ahora que:
- ✅ Screener_score está explícitamente disponible en universe
- ✅ Screener_score está explícitamente disponible en ranked_candidates
- ✅ La IA ya no necesita inferir calidad desde la lista de screeners
- ✅ Más datos disponibles = más confianza en el análisis

## Resumen de Todas las Mejoras en esta Sesión

### Para Earnings-Screener:
- Umbrales más estrictos (score 85 para STRONG_OPPORTUNITY)
- Integración de 3 proveedores (FMP → yfinance → Alpha Vantage)
- Scoring mejorado con penalizaciones
- IA explícita sobre qué, cuánto y a qué precio

### Para Portfolio:
- Universo IA: 25 → 30 empresas
- Fracciones de acciones en prompt
- No discriminación de empresas pequeñas
- Cálculo de confianza corregido

### Para Portfolio Report:
- Fecha de generación
- Fuentes de datos utilizadas
- Disponibilidad de datos en el análisis
- Explicación del nivel de confianza

### Para Payload de IA:
- Universe: 40 campos (+82% más datos)
- Contexto de fuentes de datos (FMP, yfinance, Alpha Vantage, SEC EDGAR)
- Datos de consistencia histórica
- Datos de precio recomendado
- **Screener_score explícito** (corrección específica)

**Resultado Final:** La IA tiene más datos de calidad de los 3 proveedores, contexto sobre fuentes, y screener_score explícito, lo que aumenta significativamente su confianza en su propio análisis.