# Propuesta de Mejora para Portfolio Report

## Uso Actual de SEC Edgar

**Estado actual en portfolio report:**
- SEC Edgar se usa solo en el reporte final (líneas 5640-5670)
- Muestra el último filing SEC y insights básicos:
  - Form type (10-K, 10-Q, 8-K)
  - Filing date
  - Material 8-K detectado
  - Guidance change
  - MD&A excerpt (si disponible)

**Limitaciones actuales:**
- SEC data NO está en el payload de la IA
- SEC data NO está en el confidence score
- SEC data solo se muestra al final del reporte, no se usa en la toma de decisiones

---

## Propuesta de Mejora Específica

### Título: Integrar SEC Edgar en Payload de IA para Toma de Decisiones

**Descripción:**
Agregar datos de SEC Edgar al payload enviado a la IA para que considere filings regulatorios (10-K, 10-Q, 8-K) en sus recomendaciones de compra/venta.

**Por qué esta mejora:**
1. **Combina datos cuantitativos + cualitativos:**
   - 3 proveedores financieros (FMP, yfinance, Alpha Vantage) = datos cuantitativos
   - SEC Edgar = datos regulatorios cualitativos y contexto de riesgo

2. **Detecta catalysts y riesgos que datos financieros no muestran:**
   - Material 8-K = eventos importantes no capturados en datos financieros
   - Guidance changes = expectativas futuras de la empresa
   - MD&A = narrativa de la empresa sobre su situación

3. **Validación cruzada de datos:**
   - Si SEC muestra guidance negativo pero FMP muestra growth positivo = señal alerta
   - Si SEC muestra material 8-K pero datos financieros parecen estables = riesgo oculto

---

## Implementación Propuesta

### 1. Agregar SEC Data al Payload de IA

**Archivo:** `investmentops/core/orchestrator.py` - `_build_ai_signal_payload()`

**Cambio:**
```python
# NEW: Add SEC Edgar data to universe for AI decision-making
for item in universe[:AI_SUMMARY_SHORTLIST_LIMIT]:
    ticker = item.get("ticker")
    if ticker:
        try:
            from investmentops.sec_edgar import fetch_filings_metadata, analyze_filings_for_insights
            
            # Get recent filings metadata
            filings_meta = fetch_filings_metadata(ticker, limit=3)
            sec_data = {}
            
            if filings_meta:
                latest_filing = filings_meta[0]
                sec_data["latest_filing_form"] = latest_filing.get("form")
                sec_data["latest_filing_date"] = latest_filing.get("filing_date")
                sec_data["latest_filing_href"] = latest_filing.get("filing_href")
                
                # Get insights for risk assessment
                insights = analyze_filings_for_insights(ticker, limit=1)
                if insights:
                    ins = insights[0]
                    sec_data["has_material_8k"] = ins.get("material_8k", False)
                    sec_data["guidance_change"] = ins.get("guidance_change")
                    sec_data["mdna_excerpt"] = ins.get("mdna_excerpt")
            
            clean_universe.append({
                ... (campos existentes)
                "sec_data": sec_data if sec_data else None,
            })
        except Exception:
            # Don't block AI if SEC data fails
            clean_universe.append({
                ... (campos existentes)
                "sec_data": None,
            })
```

---

### 2. Agregar SEC Data al Confidence Score

**Archivo:** `investmentops/core/orchestrator.py` - cálculo de confidence

**Cambio:**
```python
# NEW: Check SEC data availability for confidence
sec_data_available = any(ev.get("sec_data") is not None for ev in universe)
if sec_data_available:
    confidence_score += 1
```

---

### 3. Mejorar Prompt para Considerar SEC Data

**Archivo:** `prompts/portfolio.md`

**Cambio:**
```python
**IMPORTANTE: CONSIDERA FILINGS SEC EN TU ANÁLISIS**

Para cada empresa, verifica si hay datos SEC disponibles:
- Si hay **material 8-K reciente**: Es un catalyst de riesgo/resultado, analiza el impacto
- Si hay **guidance change negativo**: Considera reducción de expectativas futuras
- Si hay **MD&A excerpt**: Usa la narrativa de la empresa para entender su situación
- Si NO hay datos SEC: Evalúa solo con datos financieros de FMP/yfinance/Alpha Vantage

Validación cruzada:
- Si SEC muestra guidance negativo pero datos financieros muestran growth = señal de alerta
- Si SEC muestra material 8-K pero datos financieros parecen estables = riesgo oculto
- Si SEC data contradice datos financieros = prioriza SEC data (regulatorio es más fiable)
```

---

## Beneficios Esperados

### 1. Detección de Catalysts y Riesgos
- Material 8-K detecta eventos importantes (restructuraciones, adquisiciones, etc.)
- Guidance changes muestran expectativas futuras de la empresa
- MD&A da contexto cualitativo que datos financieros no capturan

### 2. Validación Cruzada de Datos
- Si SEC y FMP/yfinance discrepan = señal de alerta
- Prioridad a datos regulatorios sobre financieros en caso de conflicto
- Mayor robustez en el análisis

### 3. Mayor Confianza en Recomendaciones
- Confidence score aumenta cuando SEC data está disponible
- IA tiene más contexto para decisiones informadas
- Portfolio report más completo y confiable

### 4. Complementa los 3 Proveedores
- FMP/yfinance/Alpha Vantage = datos cuantitativos financieros
- SEC Edgar = datos regulatorios cualitativos
- Combinación = análisis más completo y robusto

---

## Riesgos y Consideraciones

### Riesgos:
- **Latencia adicional:** SEC Edgar puede ser lento en algunas consultas
- **Fallos posibles:** SEC API puede fallar temporalmente
- **Complejidad:** Añade más campos al payload

### Mitigaciones:
- **Try/except:** No bloquear el flujo si SEC data falla
- **Fallback:** IA puede funcionar sin SEC data (menos confiable pero funcional)
- **Timeout:** Límite de tiempo para consultas SEC
- **Optional:** SEC data es opcional en payload (None si falla)

---

## Resumen

**Mejora propuesta:** Integrar SEC Edgar en el payload de la IA para que considere filings regulatorios en sus recomendaciones.

**Beneficio clave:** Combinar datos cuantitativos (3 proveedores financieros) con datos cualitativos (SEC Edgar) para decisiones más informadas y robustas.

**Impacto:** Mayor confianza en recomendaciones, detección de catalysts/riesgos ocultos, validación cruzada de datos.

Esta mejora aprovecha todas las herramientas disponibles en el proyecto (3 proveedores + SEC Edgar) de forma coherente y específica.