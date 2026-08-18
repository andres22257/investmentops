# Investigación: No-Determinismo en Comando Portfolio

## Problema

El comando portfolio puede generar recomendaciones significativamente distintas al ejecutarlo varias veces con pocos minutos de diferencia y los mismos datos.

## Fuentes de No-Determinismo Identificadas

### 1. DATOS: YahooQuery Screener - FUENTE PRINCIPAL ⚠️

**Ubicación:** `investmentops/cli/__init__.py` - `resolve_portfolio_universe()`

**Causa:**
- El universo de tickers se construye dinámicamente desde YahooQuery Screener
- Screeners usados son DÍNAMICOS y cambian en tiempo real:
  - `most_watched_tickers` - Cambia según interés del mercado
  - `most_actives` - Cambia según volumen/actividad
  - `portfolio_actions_most_added` - Cambia según acciones recientes
  - `portfolio_actions_most_added` - Cambia según comportamiento de hedge funds
  - `latest_analyst_upgraded_stocks` - Cambia según upgrades recientes
  - `earnings_growth`, `earnings_gainers` - Cambian según earnings recientes

**Impacto:** ALTO
- Cada ejecución puede obtener un universo diferente de tickers
- Aunque los pesos son constantes, los tickers disponibles cambian
- Esto explica recomendaciones diferentes con la misma configuración

**Evidencia:**
```python
# Líneas 292-334: Screeners dinámicos usados
screener_names = [
    "most_watched_tickers",           # DINÁMICO
    "portfolio_actions_most_added",  # DINÁMICO
    "stocks_most_bought_by_hedge_funds", # DINÁMICO
    "latest_analyst_upgraded_stocks", # DINÁMICO
    "earnings_growth",                # DINÁMICO
    "earnings_gainers",               # DINÁMICO
    ...
]
```

---

### 2. MODELO DE IA - FUENTE SECUNDARIA ⚠️

**Ubicación:** `investmentops/ai_providers/` - Todos los providers

**Causa:**
- La temperatura está fijada en 0.0 en todos los providers (determinista en teoría)
- PERO los modelos de IA pueden tener ligera variación interna incluso con temperatura 0.0
- Diferentes runs pueden producir resultados ligeramente diferentes

**Impacto:** MEDIO
- Temperatura 0.0 hace que el modelo sea determinista en teoría
- Pero variación interna del modelo puede causar pequeñas diferencias
- No explica "recomendaciones significativamente distintas"

**Evidencia:**
```python
# Todos los providers tienen temperature: 0.0
"temperature": 0.0,  # openrouter, deepseek, openai, ollama, anthropic
```

---

### 3. PROMPTS - FUENTE MENOR ✅

**Ubicación:** `prompts/portfolio.md`

**Causa:**
- El prompt es bastante específico y detallado
- Pero la IA puede interpretar criterios subjetivos
- Frases como "mejor oportunidad", "calidad suficiente" pueden tener interpretación variable

**Impacto:** BAJO
- El prompt es bastante consistente
- Variación de interpretación es menor
- No explica diferencias significativas

---

### 4. CÁLCULOS - FUENTE NULA ✅

**Ubicación:** `investmentops/discovery.py`, `investmentops/core/orchestrator.py`

**Causa:**
- Todos los cálculos son completamente deterministas
- No hay `random`, `sample`, o seed variables
- Algoritmos matemáticos reproducibles

**Impacto:** NULO
- Los cálculos son reproducibles
- No es una fuente de variación

**Evidencia:**
```python
# No se encontró "random" en discovery.py
# No se encontró "sample" en discovery.py
# Cálculos de score son puramente matemáticos
```

---

## Análisis de Impacto por Fuente

| Fuente | Impacto | Causa |
|--------|---------|-------|
| **YahooQuery Screener** | **ALTO** | Screeners dinámicos que cambian en tiempo real |
| **Modelo de IA** | MEDIO | Variación interna del modelo (temp 0.0) |
| **Prompts** | BAJO | Interpretación subjetiva de criterios |
| **Cálculos** | NULO | Son completamente deterministas |

---

## Conclusión

**CAUSA PRINCIPAL:** YahooQuery Screener (FUENTE ALTA)

Los screeners dinámicos de YahooQuery son la causa principal de no-determinismo:
- `most_watched_tickers` cambia según el interés del mercado en tiempo real
- `portfolio_actions_most_added` cambia según acciones recientes
- `latest_analyst_upgraded_stocks` cambia según upgrades recientes
- Esto hace que el universo de tickers sea diferente en cada ejecución

Aunque los pesos de los screeners son constantes, los tickers disponibles cambian, lo que produce un universo diferente y por lo tanto recomendaciones diferentes.

---

## Soluciones Propuestas (SIN IMPLEMENTAR AÚN)

### Solución 1: Usar Universo Estático ⭐ RECOMENDADA

**Descripción:**
- Permite que el usuario especifique un archivo estático de tickers
- El universo no cambia entre ejecuciones
- Recomendaciones son consistentes con los mismos datos

**Implementación:**
```python
# El usuario ya puede hacer esto con --universe file --file tickers.txt
# Solo necesita documentación clara
```

**Ventajas:**
- Solución simple y existente
- Elimina completamente la variación del universo
- Recomendaciones 100% deterministas con mismos datos

**Desventajas:**
- Requiere mantenimiento manual del archivo
- Pierde las ventajas de screeners dinámicos

---

### Solución 2: Cache Temporal de YahooQuery Screener ⭐ RECOMENDADA

**Descripción:**
- Cachea los resultados de YahooQuery Screener por X minutos
- Usa el mismo universo durante el período de cache
- Recomendaciones consistentes dentro del período de cache

**Implementación:**
```python
# Agregar cache temporal en resolve_portfolio_universe()
# Expiración configurable (ej: 15 minutos)
```

**Ventajas:**
- Mantiene ventajas de screeners dinámicos
- Recomendaciones consistentes en corto plazo
- Automático, sin intervención del usuario

**Desventajas:**
- Añade complejidad de cache
- Puede ser "stale" si se usa cache muy largo

---

### Solución 3: Seed Determinista para IA

**Descripción:**
- Fija un seed determinista para el modelo de IA
- Asegura que el modelo sea reproducible

**Implementación:**
```python
# Agregar seed fijo en configuración de providers
# Muchos providers soportan seed además de temperature
```

**Ventajas:**
- Hace que el modelo sea completamente determinista
- Elimina variación del modelo

**Desventajas:**
- No todos los providers soportan seed
- La variación del modelo es menor que la del screener

---

### Solución 4: Limitar a Screeners Estáticos

**Descripción:**
- Remover screeners dinámicos de `resolve_portfolio_universe()`
- Usar solo screeners basados en fundamentales (menos dinámicos)

**Implementación:**
```python
# Remover: most_watched_tickers, portfolio_actions_most_added, etc.
# Mantener: undervalued_growth_stocks, strong_undervalued_stocks, etc.
```

**Ventajas:**
- Universo más consistente entre ejecuciones
- Más determinista

**Desventajas:**
- Pierde señal de momentum/sentimiento actual
- Menos oportunistas

---

### Solución 5: Documentación y Configuración

**Descripción:**
- Documentar claramente que el universo es dinámico
- Permite configuración de período de cache
- Permite desactivar screeners dinámicos si se desea consistencia

**Implementación:**
```python
# Agregar opciones en config.toml
# cache_period: 15  # minutos
# use_dynamic_screeners: true/false
```

**Ventajas:**
- Flexibilidad para el usuario
- Sin cambios forzados

**Desventajas:**
- Requiere configuración manual

---

## Recomendación de Solución

**COMBINACIÓN OPTIMA:**

1. **Implementar Cache Temporal (Solución 2)** ⭐
   - Cache de 15 minutos por defecto
   - Configurable en config.toml
   - Mejor balance entre frescura y consistencia

2. **Mejorar Documentación (Solución 5)**
   - Documentar que el universo es dinámico
   - Explicar que puede variar entre ejecuciones
   - Explicar cómo usar archivo estático si se desea consistencia

3. **Opcional: Agregar Seed a Providers (Solución 3)**
   - Solo si el provider lo soporta
   - Impacto menor pero útil

---

## Próximos Pasos (SIN IMPLEMENTAR AÚN)

1. Implementar cache temporal en `resolve_portfolio_universe()`
2. Agregar configuración de cache period en config.toml
3. Documentar el comportamiento dinámico del universo
4. Opcional: Investigar seed en providers
5. Test unitario de cache temporal

**IMPORTANTE:** El usuario solicitó NO implementar cambios todavía, solo identificar la causa y soluciones propuestas.