# Resumen de Problemas Actuales en Portfolio Report

## Problemas Identificados

1. **La IA no recomienda compras específicas**
   - A pesar de tener $764.77 disponibles y 25 candidatos rankeados
   - La IA responde como si fuera "portfolio-review" (solo mantener posición existente)
   - Dice "Mantener la posición en KGC" en lugar de recomendar compras nuevas

2. **Nivel de confianza sigue siendo 7/10**
   - "los datos de posición exacta faltan, pero los fundamentales y el objetivo de precio son claros"
   - Debería ser 9/10 con los nuevos datos de volatilidad y sector

3. **Datos faltantes en el payload de IA**
   - `"volatility": null` - Volatilidad no incluida
   - `"sector": null` - Sector no incluido  
   - `"beta": null` - Beta no incluido
   - `"screeners": []` - Screeners ahora funcionan ✅

## Cambios Implementados pero no funcionando correctamente

### DiscoveryEntry (✅ Funcionando)
- Volatility, sector, beta se calculan correctamente
- Test muestra volatility=0.27, sector=Technology, beta=1.09 para AAPL

### _build_portfolio_summary_data (❌ No funcionando completamente)
- Los datos se agregan a `candidates` pero el payload usa `universe`
- El universe no tiene volatility, sector, beta
- Parece que hay dos fuentes de datos diferentes

### _build_ai_signal_payload (❌ No funcionando)
- Ya tiene código para incluir volatility, sector, beta en universe
- Pero el universe que recibe no tiene estos datos

### Prompt (✅ Implementado)
- Prompt fortalecido para obligar recomendaciones de compra
- Indicador de command_type agregado

## Diagnóstico del Problema

Hay un desacoplamiento entre:
1. **DiscoveryEntry** - tiene volatility, sector, beta
2. **_build_portfolio_summary_data** - agrega datos a `candidates`
3. **_build_ai_signal_payload** - lee de `universe` (no de `candidates`)
4. **universe real** - se construye en otro lugar y no tiene volatility, sector, beta

## Solución Necesaria

Necesito encontrar dónde se construye el universe real que se usa en el payload de IA y agregar volatility, sector, beta ahí directamente.

## Próximo Paso

Ejecutar el portfolio command real para ver el flujo completo y determinar dónde se debe agregar volatility, sector, beta definitivamente.