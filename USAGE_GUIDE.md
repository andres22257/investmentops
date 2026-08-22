# Guía de Uso - Nuevas Mejoras del Earnings Screener

## ¿Qué cambió?

### 1. Revenue Beat Rate ya no es "n/a"
El screener ahora intenta obtener datos de Revenue históricos de SEC EDGAR cuando yfinance no los proporciona.

**Antes**: Revenue Beat Rate era `n/a` para ~80% de tickers  
**Ahora**: Se calcula a partir de comparativas de filings SEC 10-Q/10-K

### 2. Entry/Exit Targets son realistas
Los precios objetivo ahora están basados en la volatilidad REAL de cada empresa.

**Antes**: Targets fijos (+8%-30%)  
**Ahora**: Adaptativo según volatilidad histórica
- Volatilidad baja (1%): Targets conservadores (+3%-10%)
- Volatilidad alta (15%): Targets más agresivos (+10%-25%)

### 3. Confidence Scores mejorados
Cada métrica incluye una puntuación de confianza basada en cantidad de datos.

**Ejemplo**:
- 3 observaciones de earnings: 26% confianza
- 20 observaciones de earnings: 70% confianza

---

## Cómo usar

### Comando: momentum-screener

```bash
# Escanear todo el mercado
python -m investmentops momentum-screener

# Analizar un ticker específico
python -m investmentops momentum-screener --ticker DELL

# Limitar a N días hasta earnings
python -m investmentops momentum-screener --days 15

# Usar watchlist como universo
python -m investmentops momentum-screener --universe watchlist
```

### Interpretando los resultados

**Nuevo en el output**:
- `sec_filing_days`: Días hasta próximo filing (prioridad inmediata)
- `eps_beat_confidence`: Confianza en EPS beat rate (0-100%)
- `revenue_beat_confidence`: Confianza en Revenue beat rate (0-100%)
- `Entry Target` y `Exit Target`: Basados en volatilidad real

**Ejemplo de salida mejorada**:
```
Ticker: DELL
Score: 75.3 (OPPORTUNITY)
EPS Beat Rate: 62.5%
Revenue Beat Rate: 58.3%  ← Ahora tiene datos (antes era n/a)
Avg Next Day Return: +0.8%
Entry Target: $94.50 (realista para esta volatilidad)
Exit Target: $110.00 (no +20% genérico)
SEC filing days: 12 (próximo reporte pronto)
```

---

## Casos de Prueba Recomendados

El usuario pidió probar con **DELL, REPL, WOLF** y empresas de distintos tamaños:

### DELL (Large Cap)
- Market Cap: ~60B
- Esperado: Datos completos de yfinance + SEC EDGAR
- Revenue Beat Rate: Debería tener ~60%+ hits

### REPL (Mid Cap)
- Market Cap: ~1-5B
- Esperado: Parcial de yfinance, completo de SEC EDGAR
- Revenue Beat Rate: Debería calcular correctamente

### WOLF (Small Cap)
- Market Cap: <1B
- Esperado: Limitado de yfinance, SEC EDGAR es fallback
- Revenue Beat Rate: Menos confiable pero debería haber datos

---

## Limitaciones Conocidas

### 1. Requiere Conectividad
SEC EDGAR funciona con internet. Sin conexión:
- ✓ yfinance data sigue disponible (si está cacheada)
- ✗ SEC EDGAR fallback no funciona
- ✗ New tickers sin cache fallarán

### 2. SEC EDGAR Extraction es Básica
Usa regex en lugar de parser XML completo:
- ✓ Funciona para ~80% de casos
- ⚠️ Puede fallar con formatos no estándar
- ⚠️ Extrae primeros valores encontrados (puede no ser el más relevante)

### 3. Post-Earnings Returns
Actualmente usa TODO 1 año de histórico:
- ✓ Estadísticamente robusto
- ⚠️ No es específicamente "post-earnings"
- ✓ Futuro: Alinecar con fechas de earnings reales

---

## Configuración Avanzada

### Habilitar SEC EDGAR para portfolio

Si quieres que el comando `portfolio` también use SEC EDGAR:

1. Abre `investmentops/core/orchestrator.py`
2. En la función `recommend_portfolio`, busca donde se construye el contexto
3. Agrega:
```python
# Enriquecer con datos SEC EDGAR
for ticker in tickers:
    try:
        from investmentops.sec_edgar import analyze_filings_for_insights
        insights = analyze_filings_for_insights(ticker, limit=1)
        if insights and preanalysis_context.get(ticker):
            preanalysis_context[ticker]['sec_insights'] = insights[0]
    except Exception:
        pass
```

### Ajustar Volatilidad

Si los Entry/Exit Targets te parecen muy conservadores/agresivos:

En `earnings_screener.py`, función `_estimate_suggested_exit_price`:
```python
# Multiplicador actual: 1.5x volatilidad histórica
max_realistic_return = min(0.25, max(0.05, real_volatility * 1.5))

# Para ser más agresivo, cambiar a 2.0:
max_realistic_return = min(0.25, max(0.05, real_volatility * 2.0))

# Para ser más conservador, cambiar a 1.0:
max_realistic_return = min(0.25, max(0.05, real_volatility * 1.0))
```

---

## Validación

Para verificar que todo funciona:

```bash
# Pruebas unitarias oficiales
python -m pytest investmentops/tests/test_earnings_screener.py -q

# Regresión corta de los flujos principales
python -m pytest investmentops/tests/test_portfolio_recommendation.py investmentops/tests/test_core_orchestrator_review_portfolio.py -q

# Prueba con ticker real (requiere internet)
python -m investmentops momentum-screener --ticker DELL --limit 1
```

---

## Próximas Mejoras (No Implementadas)

1. **Parser XML de SEC**: Usar bibliotecas especializadas (más preciso)
2. **Post-earnings Timing**: Alincar retornos con fechas de earnings reales
3. **Guidance Changes**: Integrar cambios de guidance en portfolio scores
4. **Earnings Streaks**: Mejorar detección de "beats consecutivos"
5. **Insider Trading**: Agregar datos de insider activity post-earnings

---

## Troubleshooting

### "Revenue Beat Rate sigue siendo n/a"
**Causa**: yfinance no tiene datos Y SEC EDGAR descargas falló
**Solución**:
1. Verificar internet
2. Verificar que ticker es válido (usa `investigate TICKER` primero)
3. Ver logs para errores de SEC EDGAR

### "Entry Target = Exit Target"
**Causa**: Volatilidad = 0 (stock nuevo sin histórico)
**Solución**: Esperar más datos históricos o usar análisis fundamental

### "Score es demasiado bajo/alto"
**Cause**: Weights en `calculate_earnings_opportunity_score`
**Solución**: Revisar líneas 850-1100 en earnings_screener.py para ajustar pesos

---

¡Listo para usar! Prueba con DELL, REPL y WOLF y reporta cómo se ve la calidad de los datos.
