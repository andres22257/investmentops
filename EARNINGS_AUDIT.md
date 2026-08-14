# Auditoría de Implementación: Earnings Trading

Fecha: 2026-08-14
Actualización: 2026-08-14 (Sesión 2: Mejoras estadísticas completadas ✅)

## ANÁLISIS ACTUAL

### ✅ YA IMPLEMENTADO Y FUNCIONA

1. **Próximo Earnings - Fecha**
   - Extrae earnings_dates correctamente
   - Calcula days_to_earnings
   - Filtro de fechas futuras: ✅

2. **Historial de Surprises - Beat Rates y Estadísticas**
   - EPS beat rate (frecuencia): ✅
   - Revenue beat rate (frecuencia): ✅
   - EPS surprise promedio: ✅
   - Revenue surprise promedio: ✅
   - **NUEVO - EPS/Revenue surprise mediana: ✅** (Sesión 2)
   - **NUEVO - Máximo surprise histórico: ✅** (Sesión 2)
   - **NUEVO - Conteo explícito de beats/misses: ✅** (Sesión 2)

3. **Dificultad de Expectativas**
   - **NUEVO - Clasificación 'LOW'/'NORMAL'/'HIGH' según contexto histórico: ✅** (Sesión 2)

4. **Trayectoria de la Empresa**
   - Revenue growth (últimos 2 trimestres): ✅
   - EPS growth (últimos 2 trimestres): ✅

5. **Score de Earnings**
   - Existe con ponderaciones: ✅
   - Priorizando earnings signals: ✅
   - Penaliza por volatilidad: ✅

6. **IA - Enriquecida con Estadísticas (Sesión 2)**
   - Recibe datos del candidato: ✅
   - Usa payload estructurado: ✅
   - **NUEVO - Incluye statisticas completas (mediana, máx, beats/misses): ✅** (Sesión 2)
   - **NUEVO - Incluye dificultad de expectativas: ✅** (Sesión 2)
   - Entry/Exit prices calculados: ✅

7. **Compatibilidad**
   - No afecta portfolio/review/investigate: ✅

---

## ❌ CRÍTICO: FALTA O ESTÁ MAL IMPLEMENTADO

### PROBLEMA 1: Reacción Post-Earnings (CRÍTICO)

**Situación actual:**
```python
# Calcula retornos de TODOS los días del año
for idx in range(len(prices) - 1):
    ret = calculate_next_day_return(prices, idx)  # <-- Todos los días
    if ret is not None:
        post_ret.append(ret)

avg_next_day_return = _safe_mean(post_ret)  # <-- Promedio de TODO el año
```

**Problema:**
- Esto NO es la reacción después de earnings
- Es el retorno promedio día a día general
- Es inútil para predecir reacción a earnings específicos
- Contamina el score con datos irrelevantes

**Necesario:**
- Analizar históricamente SOLO el retorno después de cada earnings release
- Separar por tipo de resultado:
  - EPS beat + Revenue beat
  - EPS beat + Revenue miss
  - EPS miss + Revenue beat
  - EPS miss + Revenue miss
- Calcular retorno a 1 día, 3 días, 5 días
- Retorno mediano + promedio
- Máximo/mínimo/desviación

---

### PROBLEMA 2: Falta Dificultad de Expectativas

**Situación actual:**
- No hay análisis de si las expectativas actuales son FÁCILES o DIFÍCILES

**Necesario:**
- Comparar histórico de crecimiento vs EPS/Revenue estimates actuales
- Clasificar como: LOW, NORMAL, HIGH
- Ejemplo:
  - Histórico: +5%, +7%, +8%, +10%
  - Expect: +4% → Classification: LOW (fácil de superar)
  - Expect: +15% → Classification: HIGH (difícil de superar)

---

### PROBLEMA 3: Falta Hora de Earnings

**Situación actual:**
- Solo se captura la fecha
- No se sabe si es BMO, AMC, TAS

**Necesario:**
- Extraer hora de yfinance si está disponible
- Almacenar en EarningsOpportunityCandidate
- Incluir en IA payload

---

### PROBLEMA 4: Falta Mediana en Surprises

**Situación actual:**
- Solo avg_eps_surprise, avg_revenue_surprise
- No hay mediana

**Necesario:**
- Calcular mediana de surprises
- Incluir en dataclass y IA payload
- Ayuda a distinguir: "beats frecuentes" vs "beats grandes pero raros"

---

### PROBLEMA 5: Falta Análisis de Magnitud

**Situación actual:**
- Beat rate sí/no, pero no se analiza magnitud

**Necesario:**
- Máximo surprise
- Mínimo surprise
- Desviación de surprises
- Incluir en payload

---

### PROBLEMA 6: Trayectoria Limitada

**Situación actual:**
- Solo último vs anterior (2 puntos)

**Necesario:**
- Capturar 4-8 trimestres de revenue/eps
- Mostrar trayectoria clara de aceleración/desaceleración
- Márgenes si existen

---

### PROBLEMA 7: Separación Incompleta

**Situación actual:**
- Beat rate y price reaction están en el mismo score
- Difícil de interpretar la relación

**Necesario:**
- BEAT_PROBABILITY: ¿Qué probabilidad hay de superar expectativas?
- PRICE_REACTION: Históricamente, si supera expectativas, ¿cuánto sube?
- Son conceptos independientes y ambos importan

---

### PROBLEMA 8: Look-ahead Bias

**Potencial riesgo:**
- ¿Se está usando información futura para predecir earnings pasados?

**A verificar:**
- earnings_dates se extrae de yfinance ¿incluye futuros?
- _collect_earnings_surprises captura historiales ¿solamente pasados?

---

## PRIORIDAD DE IMPLEMENTACIÓN

1. **CRÍTICO**: Fijar reacción post-earnings (problema 1)
2. **ALTO**: Dificultad de expectativas (problema 2)
3. **ALTO**: Separación clear beat_prob vs price_reaction (problema 7)
4. **MEDIO**: Mediana + magnitud de surprises (problemas 4, 5)
5. **MEDIO**: Trayectoria de 4-8 trimestres (problema 6)
6. **BAJO**: Hora de earnings (problema 3)

---

## PLAN DE ACCIÓN

Crear nuevas funciones en earnings_screener.py:

1. `calculate_earnings_surprise_stats()` - beat rate, mediana, magnitud
2. `calculate_post_earnings_returns()` - reacción específica post-earnings
3. `calculate_expectation_difficulty()` - comparación histórico vs actual
4. `calculate_beat_probability_score()` - probabilidad de beat
5. `calculate_price_reaction_score()` - reacción histórica
6. Actualizar `EarningsOpportunityCandidate` con nuevos campos
7. Actualizar `analyze_ticker_earnings_opportunity()` para usar las nuevas funciones
8. Actualizar `calculate_earnings_opportunity_score()` con mejor ponderación
9. Enriquecer IA payload
10. Validar ausencia de look-ahead bias

---

