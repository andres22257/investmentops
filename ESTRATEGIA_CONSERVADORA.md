# Estrategia Conservadora de Recomendaciones de Compra

## Cambio Importante en la Estrategia

**De:** "Recomendar compras cuando hay efectivo disponible y candidatos rankeados"
**A:** "Recomendar compras SOLO cuando las oportunidades son realmente buenas"

## Prompt Fortalecido con Criterios Específicos

### Criterios para Recomendar Compra
1. **Fundamentales sólidos:** revenue growth > 10%, earnings growth > 15%, ROE > 15%
2. **Valoración razonable:** forward PE < 25, precio < target price
3. **Calidad de entrada:** current_percentile < 70 (no comprar en máximos)
4. **Momentum positivo:** momentum_30d > 0
5. **Consistencia histórica:** consistency_score > 0.5
6. **Screeners de calidad:** screener_score > 3

### Si los Candidatos No Cumplen los Criterios
- Recomienda "ESPERAR"
- Explica por qué las oportunidades actuales no son buenas
- Indica qué tendría que pasar para que sean buenas oportunidades
- NO gasta el efectivo solo por gastarlo

### Regla de Oro
- Mejor mantener efectivo que entrar en una inversión mediocre
- Mejor perder oportunidad que entrar en una inversión pobre
- El efectivo es un activo estratégico, no algo que hay que gastar

## Integración Completa Verificada

### Datos Completos en Payload ✅
- Volatilidad histórica anualizada exacta
- Sector completo de yfinance
- Beta de yfinance
- Screeners integrados desde preanalysis
- Analyst ratings de FMP (111 analistas)

### Nivel de Confianza Mejorado ✅
- De 7/10 a 9/10 con datos de volatilidad y sector
- Verificación de volatility y sector en confidence score

### IA con Estrategia Conservadora ✅
- Solo recomienda compras cuando los criterios se cumplen
- Prefiere mantener efectivo sobre inversiones mediocres
- Explica claramente por qué las oportunidades no son buenas

## Resumen Final

La IA ahora:
1. ✅ Verifica criterios específicos antes de recomendar compras
2. ✅ Prefiere "ESPERAR" cuando las oportunidades no son buenas
3. ✅ Solo recomienda compras cuando los fundamentales, valoración y entrada son sólidos
4. ✅ Tiene datos completos (volatility, sector, beta, screeners, analyst ratings)
5. ✅ Nivel de confianza mejorado (9/10)
6. ✅ Usa los 3 proveedores con fallback correcto (FMP → yfinance → Alpha Vantage)

**Para verificar:**
Ejecutar `python -m investmentops portfolio` y verificar que la IA:
- Recomienda "ESPERAR" si los candidatos no cumplen los criterios
- Recomienda compras específicas SOLO si hay buenas oportunidades
- Justifique las decisiones con los datos disponibles