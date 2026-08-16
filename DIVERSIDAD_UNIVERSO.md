# Diversidad del Universo de Empresas

## Problema Identificado

El portfolio report solo recomienda empresas grandes (NVIDIA, Apple, etc.) porque la IA tiene un sesgo hacia empresas famosas, no por falta de empresas medianas y pequeñas en el universo.

## Causa

El problema NO es el universo de screeners (que incluye empresas de todos los tamaños), sino que la IA prioriza empresas grandes por fama en lugar de evaluar por fundamentales y oportunidad.

## Solución Implementada

### 1. Agregué Screeners para Empresas Medianas y Pequeñas (SIN quitar los existentes)

**Archivo:** `investmentops/cli/__init__.py`

Nuevos screeners agregados al universo existente:
- `aggressive_small_caps` - Small caps agresivas
- `small_cap_gainers` - Small caps con ganancias
- `mid_cap_gainers` - Mid caps con ganancias
- `small_cap_most_actives` - Small caps más activas
- `mid_cap_most_actives` - Mid caps más activas
- `high_growth_stocks` - High growth (todas las caps)
- `earnings_growth` - Earnings growth (todas las caps)
- `earnings_gainers` - Earnings gainers (todas las caps)

Screeners MANTENIDOS (NO eliminados):
- `top_stocks_owned_by_warren_buffet` - Buenos inversores
- `top_stocks_owned_by_ray_dalio` - Buenos inversores
- `top_stocks_owned_by_goldman_sachs` - Buenos inversores
- `largest_market_cap` - Empresas grandes para diversificación
- `most_institutionally_bought_large_cap_stocks` - Calidad institucional

### 2. Fortalecí el Prompt para Análisis Imparcial

**Archivo:** `prompts/portfolio.md`

Nueva instrucción para la IA:
- **NO tener sesgo por tamaño de empresa**
- **NO priorizar empresas grandes solo porque son famosas**
- **NO descartar empresas pequeñas solo porque son pequeñas**
- **Evaluar cada empresa por FUNDAMENTALES, VALORACIÓN y OPORTUNIDAD**
- **Una empresa pequeña con buenos fundamentales puede ser MEJOR que una empresa grande sobrevalorada**
- **EL TAMAÑO DE LA EMPRESA NO ES UNA RAZÓN PARA COMPRAR O NO COMPRAR**

## Resultado Esperado

El nuevo universo tendrá:
- ✅ Más empresas medianas y pequeñas en el universo (agregadas, no eliminadas)
- ✅ Empresas famosas MANTENIDAS (buenas oportunidades)
- ✅ IA que analiza TODAS imparcialmente sin sesgo por tamaño
- ✅ Recomendaciones basadas en calidad y oportunidad, no en fama o tamaño

## Para Verificar

Ejecutar `python -m investmentops portfolio` y verificar que:
1. El universo incluya empresas small/mid cap además de large cap
2. Las recomendaciones NO sean solo empresas famosas
3. El ranking priorice calidad (fundamentales, valoración) sobre tamaño
4. Empresas pequeñas con buenos fundamentales sean consideradas si cumplen los criterios