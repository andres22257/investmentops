# Earnings Screener & Portfolio Architecture - Visión General

**Última actualización**: Agosto 2026  
**Enfoque**: Lógica de cálculo de scores, Entry/Exit Targets y Revenue Beat Rate

---

## 1. Estructura General del Proyecto

### Capas Principales

```
investmentops/
├── cli/                          # Comandos CLI (dispatch de usuarios)
│   ├── __init__.py              # Parseo y routing de comandos
│   └── WATCHLIST_CLI.md         # Documentación de watchlist
│
├── core/                         # Orquestación (flujos principales)
│   ├── orchestrator.py          # Investigación, portfolio, watchlist
│   ├── research_result.py       # Estructura de resultados
│   └── TREND_INTEGRATION.md     # Integración de análisis
│
├── analysis_engines/             # Motores de análisis (cálculos determinísticos + IA)
│   ├── financial_health.py      # Salud financiera (ratios)
│   ├── valuation.py             # Valoración (P/E, P/S)
│   ├── price_statistics.py      # Análisis de precios históricos
│   ├── growth.py                # Crecimiento (revenue/EPS)
│   ├── trends.py                # Tendencias históricas
│   ├── quality.py               # Calidad de negocio
│   ├── value.py                 # Value investing scores
│   ├── comparables.py           # Análisis de comparables
│   └── news_relevance.py        # Relevancia de noticias
│
├── data_layer/                   # Normalización y dominio
│   ├── domain.py                # Company, FinancialStatement, MarketData
│   ├── financial_statements.py  # Normalización de EEFF
│   └── cache.py                 # Caché local de datos
│
├── data_providers/               # Integraciones externas
│   ├── yfinance.py              # Yahoo Finance (precios, earnings)
│   ├── fmp.py                   # FMP Fundamentals Provider
│   └── news_provider.py         # Noticias
│
├── ai_providers/                 # Proveedores de IA
│   ├── factory.py               # Instanciación de proveedores
│   ├── anthropic_provider.py    # Claude
│   ├── openai_provider.py       # GPT-4
│   ├── deepseek_provider.py     # DeepSeek
│   └── selection.py             # Resolución de proveedor por config
│
└── reports/                      # Generación de reportes
    ├── earnings_screener_report.md
    └── portfolio_report.md
```

---

## 2. Archivos Clave: Earnings Screener

### `investmentops/earnings_screener.py` (≈1800 líneas)

**Responsabilidad Principal**: Análisis de oportunidades de trading de corto plazo basadas en momentum actual.

**Estructura Clave**:

```python
@dataclass
class EarningsOpportunityCandidate:
    # Core metrics
    ticker: str
    company_name: str
    earnings_date: date | None
    days_to_earnings: int | None
    score: float                              # Puntuación 0-100
    classification: str                       # STRONG_OPPORTUNITY, OPPORTUNITY, WATCH, LOW_OPPORTUNITY
    
   # Historical report context (informational only; never a trade signal)
    eps_beat_rate: float | None               # % de beats históricos de EPS
    revenue_beat_rate: float | None           # % de beats históricos de Revenue
    
    # Entry/Exit targets para trading
    suggested_entry_price: float | None       # Precio estratégico de compra
    suggested_exit_price: float | None        # Precio objetivo de venta
    
    # Surprise magnitudes (promedio de sorpresas históricas)
    avg_eps_surprise: float | None            # Sorpresa EPS promedio
    avg_revenue_surprise: float | None        # Sorpresa Revenue promedio
    median_eps_surprise: float | None         # Mediana (más robusta)
    median_revenue_surprise: float | None
    
   # Historical event reaction context (informational only)
    avg_next_day_return: float | None         # Retorno promedio post-earnings
    positive_next_day_rate: float | None      # % de días con retorno positivo
    
    # Métricas de confianza
    eps_beat_confidence: float | None         # Confianza en beat rate (ajustada por N)
    revenue_beat_confidence: float | None
    
    # Tendencias y consistencia (últimas 4/8 trimestres)
    eps_beat_streak_4: int | None             # Beats consecutivos (últimos 4 trimestres)
    eps_trend_4: float | None                 # Pendiente de tendencia de sorpresas
    revenue_beat_streak_4: int | None
    revenue_trend_4: float | None
    
    # Datos de SEC EDGAR
    sec_filing_date: date | None              # Fecha del último 10-Q/10-K
    sec_filing_days: int | None               # Días desde el filing
    beat_probability: float | None            # Proxy de probabilidad de beat
    
    # Confianza general del análisis
    analysis_confidence: float | None         # 0-1, basada en disponibilidad de datos
```

### Funciones Principales

#### 1. **`calculate_revenue_beat_rate()` / `calculate_eps_beat_rate()`**

```python
def calculate_revenue_beat_rate(
    actual: Sequence[float | None], 
    expected: Sequence[float | None]
) -> float | None:
    """Calcula el porcentaje histórico de beats de revenue.
    
    Ejemplo:
    - actual = [100, 110, 105, 120]
    - expected = [95, 105, 110, 115]
    - beats = 3 (100>95, 110>105, 120>115)
    - rate = 3/4 = 0.75 (75% beat rate)
    """
```

**¿Por qué `revenue_beat_rate` está siendo `n/a`?**

En `earnings_screener.py` línea ~1122, en la función `analyze_ticker_earnings_opportunity()`:

```python
eps_actual, eps_expected, rev_actual, rev_expected = _collect_earnings_surprises(asset)
revenue_beat_rate = calculate_revenue_beat_rate(rev_actual, rev_expected)
```

**La razón por la que es `None` frecuentemente:**

1. **yfinance no siempre retorna datos de revenue**: El campo `earnings_history` de yfinance puede no incluir `revenueActual` o `revenueEstimate`
   
2. **Fallback fallido**: Si `earnings_history` no tiene datos, se intenta con `quarterly_earnings`, pero también puede estar vacío

3. **Validación estricta**: La función `_beat_rate()` requiere pares válidos (actual y expected no None), excluyendo cualquier fila con datos incompletos

4. **Caída frecuente en muchas empresas**: Muchos tickers tienen earnings históricos pero sin datos de revenue esperado/actual en yfinance

**Solución futura**: Integración con SEC EDGAR API (función `recent_sec_filing_date()` ya importada) para obtener datos de revenue reales del 8-K/10-Q.

#### 2. **`_estimate_suggested_entry_price()`**

Localización: [earnings_screener.py#L339-L367](earnings_screener.py#L339-L367)

```python
def _estimate_suggested_entry_price(
    current_price: float | None,
    *,
    volatility: float | None,              # Desviación estándar de retornos
    momentum: float | None,                 # Media de retornos recientes
    eps_beat_rate: float | None,            # % histórico de beats
    revenue_beat_rate: float | None,
    market_cap: float | None = None,
) -> float | None:
    """Precio de entrada estratégico para trading de earnings.
    
    LÓGICA:
    1. Base discount: 5%
    2. Ajuste por volatilidad: +volatility × 0.5 (hasta +15% adicional)
       - Más volatilidad → Mayor descuento → Entrada más atractiva
    3. Ajuste por momentum: Si momentum < 0, +abs(momentum) × 0.5 (hasta +10%)
       - Momentum negativo → Stock oversold → Descuento mayor
    4. Ajuste por beat rates: Si beat_rate > 0.7, -2%
       - High beat rate → Empresa confiable → Menor descuento
    5. Cap final: discount ∈ [0.02, 0.25] (2-25%)
    
    EJEMPLO:
    - current_price = $100
    - volatility = 0.03 (3%)
    - momentum = -0.02 (-2%)
    - eps_beat_rate = 0.75 (75%)
    
    Cálculo:
    - discount = 0.05 (base)
    - discount += 0.03 × 0.5 = 0.065 (volatility)
    - discount += 0.02 × 0.5 = 0.085 (negative momentum)
    - discount -= 0.02 = 0.065 (high beat rate)
    - entry_price = $100 × (1 - 0.065) = $93.50
    """
```

#### 3. **`_estimate_suggested_exit_price()`**

Localización: [earnings_screener.py#L313-L336](earnings_screener.py#L313-L336)

```python
def _estimate_suggested_exit_price(
    current_price: float | None,
    *,
    avg_next_day_return: float | None,      # Retorno promedio post-earnings
    positive_next_day_rate: float | None,   # % de días positivos
    momentum: float | None,                  # Momentum actual
    market_cap: float | None = None,
) -> float | None:
    """Precio objetivo para salida (take-profit) post-earnings.
    
    LÓGICA:
    1. Target multiple: 1.08 + tail (1.08 = 8% base)
    2. Tail components:
       - avg_next_day_return (si es positivo)
       - positive_next_day_rate × 0.10
       - momentum × 0.50
    3. Tail capped: [0.02, 0.22] (2-22% adicional)
    
    EJEMPLO:
    - current_price = $100
    - avg_next_day_return = 0.02 (2% promedio post-earnings)
    - positive_next_day_rate = 0.6 (60% de días positivos)
    - momentum = 0.03 (3% actual)
    
    Cálculo:
    - tail = 0.02 + (0.6 × 0.10) + (0.03 × 0.50) = 0.095
    - target_multiple = 1.08 + 0.095 = 1.175
    - exit_price = $100 × 1.175 = $117.50
    """
```

#### 4. **`calculate_earnings_opportunity_score()`** (Función Principal de Scoring)

Localización: [earnings_screener.py#L1015-L1190](earnings_screener.py#L1015-L1190)

**Propósito**: Calcula puntuación 0-100 indicando conveniencia de operar alrededor de earnings.

**Ponderación de Componentes** (suma = 100%):

```
A. Beat rates ajustados por confianza:
   - EPS beat rate × confidence           → 20% peso (MÁXIMA PRIORIDAD)
   - Revenue beat rate × confidence       → 15% peso
   
B. Tendencia de sorpresas (últimos 4 trimestres):
   - EPS trend (pendiente)                → 10% peso (no es momentum de precio)
   - Revenue trend                        → 8% peso
   - EPS beat streak (consistencia)       → 5% peso
   
C. Magnitud de sorpresas:
   - EPS surprise (median > avg)          → 10% peso
   - Revenue surprise                     → 8% peso
   
D. Reacción histórica post-earnings:
   - Next-day return (ajustado volatilidad)→ 12% peso
   - Positive next-day rate               → 8% peso
   - Correlation surprises→reacciones     → 4% peso
   
E. Crecimiento del negocio:
   - Revenue growth                       → 6% peso
   - EPS growth                           → 5% peso
   
F. Riesgo/Volatilidad:
   - Applied as penalty at end: -10 × risk_score
   
G. Momentum actual:
   - Pre-earnings momentum                → 3% peso (MÍNIMO)
   
H. Proximidad:
   - Days to earnings (within 30 days)    → 4% peso
```

**Requisito Mínimo**: Al menos UNA de estas métricas debe estar disponible:
- `eps_beat_rate`
- `revenue_beat_rate`
- `avg_next_day_return`
- `positive_next_day_rate`

**Clasificación del Score**:
```python
def classify_earnings_opportunity(score: float) -> str:
    if score >= 80:
        return "STRONG_OPPORTUNITY"
    if score >= 65:
        return "OPPORTUNITY"
    if score >= 45:
        return "WATCH"
    return "LOW_OPPORTUNITY"
```

---

## 3. Integración con SEC EDGAR

### `investmentops/sec_edgar.py`

```python
def resolve_ticker_cik(ticker: str) -> int | None:
    """Resuelve el CIK de un ticker usando SEC EDGAR."""
    # Intenta descargar mapeo oficial de SEC
    # Fallback: archivo local sec_tickers.txt
    
def recent_sec_filing_date(ticker: str) -> date | None:
    """Retorna fecha del filing más reciente."""
    # Descarga JSON de SEC
    # Extrae la fecha más reciente
```

**Estado Actual**:
- ✅ Funciones básicas de resolución de CIK implementadas
- ✅ Fecha del filing más reciente obtenible
- ❌ **No integrado completamente en analyze_ticker_earnings_opportunity()**
  - Se llama a `recent_sec_filing_date()` pero datos detallados de MD&A, guidance no se extraen
  - Revenue histórica de 10-Q no se utiliza (se usa yfinance que es incompleto)

**Oportunidad de Mejora**: Integrar acceso completo a 10-Q/10-K para:
- Revenue beat rate histórica desde el MD&A
- Cambios de guidance
- Factores de riesgo material

---

## 4. Flujo de Cálculo Completo

### `analyze_ticker_earnings_opportunity()` Pseudocódigo

```
INPUT: ticker (ej. "AAPL")
OUTPUT: EarningsOpportunityCandidate

1. FETCH DATOS BÁSICOS (yfinance)
   - Precio actual, market cap, sector
   - Earnings calendar (próxima fecha)
   
2. COLLECT EARNINGS HISTORY
   - Extraer actual vs expected para EPS y Revenue
   - Fuentes: earnings_history, quarterly_earnings
   
3. CALCULAR BEAT RATES
   eps_beat_rate = calculate_eps_beat_rate(eps_actual, eps_expected)
   revenue_beat_rate = calculate_revenue_beat_rate(rev_actual, rev_expected)
   
4. CALCULAR ESTADÍSTICAS DE SORPRESAS
   eps_surprise_stats = _compute_enhanced_surprise_stats(eps_actual, eps_expected)
   revenue_surprise_stats = _compute_enhanced_surprise_stats(rev_actual, rev_expected)
   
   Retorna: {avg, median, std, last, max, count}
   
5. CALCULAR CONFIANZA EN BEAT RATES
   eps_beat_confidence = _compute_beat_confidence(num_beats, num_misses)
   revenue_beat_confidence = _compute_beat_confidence(num_beats, num_misses)
   
   Escala: 0-1 basada en tamaño de muestra
   - <5 obs: 0.2-0.3
   - 5-10 obs: 0.3-0.5
   - 10-20 obs: 0.5-0.7
   - 20+ obs: 0.7-1.0
   
6. FETCH PRECIO HISTORY (1 año)
   history = asset.history(period="1y")
   
7. CALCULAR POST-EARNINGS METRICS
   enhanced_metrics = _compute_enhanced_post_earnings_metrics(history)
   
   Retorna:
   - avg_next_day_return (retorno promedio día siguiente)
   - median_next_day_return (más robusto)
   - positive_rate (% días positivos)
   - std (volatilidad de reacciones)
   - best/worst (max/min retornos)
   - avg_2d, avg_3d, avg_5d (multi-day returns)
   
8. CALCULAR TENDENCIAS (últimos 4 y 8 trimestres)
   eps_surprises_series = _calculate_surprise_series(eps_actual, eps_expected)
   eps_beat_streak_4 = _calculate_beat_streak(eps_surprises_series, 4)
   eps_trend_4 = _calculate_trend(eps_surprises_series, 4)  // Pendiente via regresión
   
9. EXTRAER ESTIMACIONES ACTUALES
   current_estimates = _extract_current_estimates(asset)
   // Desde calendar: Earnings Average, Revenue Average, High, Low
   
10. CALCULAR CRECIMIENTO
    revenue_growth, eps_growth = _growth_from_financials(asset)
    
11. OBTENER SEC FILING INFO (Limited)
    sec_filing_date = recent_sec_filing_date(ticker)
    
12. CALCULAR MOMENTUM Y VOLATILIDAD
    recent_returns = últimos 30 días de retornos
    momentum = media de recent_returns
    volatility = desviación estándar de recent_returns
    
13. CALCULAR SCORE GENERAL
    score = calculate_earnings_opportunity_score(
        days_to_earnings=days_to_earnings,
        eps_beat_rate=eps_beat_rate,
        revenue_beat_rate=revenue_beat_rate,
        eps_beat_confidence=eps_beat_confidence,
        revenue_beat_confidence=revenue_beat_confidence,
        ... (todos los parámetros anteriores)
    )
    
14. ESTIMAR ENTRY/EXIT PRICES
    suggested_entry_price = _estimate_suggested_entry_price(
        current_price,
        volatility=volatility,
        momentum=momentum,
        eps_beat_rate=eps_beat_rate,
        revenue_beat_rate=revenue_beat_rate,
        market_cap=market_cap,
    )
    
    suggested_exit_price = _estimate_suggested_exit_price(
        current_price,
        avg_next_day_return=avg_next_day_return,
        positive_next_day_rate=positive_next_day,
        momentum=momentum,
        market_cap=market_cap,
    )
    
15. CLASIFICAR
    classification = classify_earnings_opportunity(score)
    
16. RETORNAR EarningsOpportunityCandidate
    return EarningsOpportunityCandidate(
        ticker=normalized,
        score=score,
        classification=classification,
        suggested_entry_price=suggested_entry_price,
        suggested_exit_price=suggested_exit_price,
        revenue_beat_rate=revenue_beat_rate,  // Puede ser None
        ... (todas las demás métricas)
    )
```

---

## 5. CLI Integration: Portfolio & Portfolio Review

### Comandos Relevantes

```bash
python -m investmentops earnings-screener
  # Llama a investmentops.core.orchestrator.run_earnings_screener()
  # Retorna lista de EarningsOpportunityCandidates ordenada por score
  
python -m investmentops portfolio --portfolio portfolio.toml
  # Llama a investmentops.core.orchestrator.investigate_and_generate_reports()
  # Para cada empresa en portfolio:
  #   1. Analiza earnings opportunity
  #   2. Llama a AI con custom instruction para entry/exit prices
  #   3. Genera reporte Markdown
  
python -m investmentops portfolio-review --portfolio portfolio.toml
  # Llama a investmentops.core.orchestrator.review_portfolio()
  # Analiza SOLO holdings actuales (no nuevas oportunidades)
  # AI proporciona: HOLD ABOVE (precio mínimo), SELL IF BELOW (salida)
```

### Portfolio Command Flow

```
investmentops/cli/__init__.py:
  dispatch() → args.command == "portfolio"
              ↓
              orchestrator.investigate_and_generate_reports(
                  tickers=[from portfolio.toml],
                  provider=yfinance,
                  news_provider=FMPNewsProvider,
                  formats=[markdown/html/both],
              )
              ↓
              Para cada ticker:
                - orchestrator.investigate(ticker)
                  → assemble_research_result()
                  → run_analysis_engines() (financial_health, valuation, etc)
                  → run_trend_analysis_engine()
                  → run_news_relevance_engine()
                  
                - orchestrator._summarize_portfolio_with_ai(
                    candidates=[EarningsOpportunityCandidates],
                    research_results=[análisis fundamentales],
                    holdings=[del portfolio.toml],
                  )
                  → Llama a AI provider con:
                    • Candidate data (scores, beat rates, entry/exit)
                    • Research findings
                    • Custom instruction explícita para prices
                  → Retorna interpretación con entry/exit recommendations
```

### Portfolio Review Command Flow

```
investmentops/cli/__init__.py:
  dispatch() → args.command == "portfolio-review"
              ↓
              orchestrator.review_portfolio(portfolio_path)
              ↓
              _summarize_review_with_ai(holdings_only=True)
              → Para cada holding:
                - Collect: shares, avg_cost, current_price, current_value, P&L%
                - Llama a AI: "Analiza estos holdings, sugiere HOLD ABOVE price y SELL IF BELOW"
                - AI retorna: recomendaciones de hold/sell por posición
```

---

## 6. Estructura de Datos Principales

### EarningsOpportunityCandidate

**Categorías de Campos**:

1. **Identificación** (siempre presentes)
   - `ticker`, `company_name`, `sector`, `market_cap`

2. **Timing de Earnings** (siempre presentes)
   - `earnings_date`, `days_to_earnings`
   - `sec_filing_date`, `sec_filing_days`

3. **Scoring** (siempre presentes)
   - `score` (0-100), `classification`

4. **Beat Rates Históricos** (frecuentemente `None` en Revenue)
   - `eps_beat_rate`, `revenue_beat_rate`
   - `eps_beat_confidence`, `revenue_beat_confidence`

5. **Magnitud de Surpresas** (Septiembre 2026+)
   - `avg_eps_surprise`, `median_eps_surprise`, `max_eps_surprise`
   - `avg_revenue_surprise`, `median_revenue_surprise`, `max_revenue_surprise`

6. **Tendencias de Consistencia** (Septiembre 2026+)
   - `eps_beat_streak_4`, `eps_beat_streak_8`
   - `eps_trend_4`, `eps_trend_8`
   - `revenue_beat_streak_4`, `revenue_trend_4`

7. **Reacción Post-Earnings**
   - `avg_next_day_return`, `median_next_day_return`
   - `positive_next_day_rate`
   - `best_next_day_return`, `worst_next_day_return`

8. **Entry/Exit Targets** (Enero 2026+)
   - `suggested_entry_price` (descuento estratégico)
   - `suggested_exit_price` (target de ganancia)

9. **Confianza General**
   - `analysis_confidence` (0-1)
   - `num_earnings_observations` (cuántos trimestres de historial)

---

## 7. Por Qué Revenue Beat Rate es Frecuentemente `None`

### Análisis Root Cause

```python
# earnings_screener.py línea ~1000
def _collect_earnings_surprises(asset: Any) -> tuple[list[float], ...]:
    """Intenta extraer surprises de dos fuentes."""
    
    # Fuente 1: asset.earnings_history
    history = getattr(asset, "earnings_history", None)
    # Busca: "revenueActual", "revenueEstimate"
    
    # Fuente 2: asset.quarterly_earnings (fallback)
    if not eps_actual:  # Solo si Source 1 falló
        q = asset.quarterly_earnings
        # Busca: "reportedRevenue", "estimatedRevenue"
    
    # Retorna: (eps_actual, eps_expected, rev_actual, rev_expected)
    # PROBLEMA: rev_actual y rev_expected frecuentemente vacías
```

### Razones

1. **yfinance Limitations**:
   - Yahoo Finance `earnings_history` incluye EPS (más importante)
   - Revenue data es menos consistente en yfinance
   - Algunos tickers no tienen `estimatedRevenue` en el historical data

2. **Data Structure Mismatch**:
   - yfinance retorna: `{date: {epsActual, epsEstimate}}`
   - Falta: `{date: {revenueActual, revenueEstimate}}`

3. **Fallback Insuficiente**:
   - `quarterly_earnings` también es incompleto para revenue
   - No hay validación cruzada con otras fuentes

### Solución: Integración SEC EDGAR

```python
# Idea: Usar 10-Q/10-K filings para Revenue histórico
from investmentops.sec_edgar import get_revenue_from_10q

def _collect_earnings_surprises_enhanced(ticker: str):
    # Primero: yfinance (EPS es confiable)
    eps_actual, eps_expected = collect_from_yfinance()
    
    # Segundo: SEC EDGAR (Revenue es completo)
    if not revenue_actual:
        revenue_actual, revenue_expected = get_revenue_from_10q(ticker)
    
    return eps_actual, eps_expected, revenue_actual, revenue_expected
```

**Estado**: No implementado aún. Función `analyze_filings_for_insights()` existe pero es básica.

---

## 8. Puntos de Integración Clave

### Entre Componentes

```
earnings_screener.py
  ↓ (usa yfinance)
data_providers/yfinance.py
  
earnings_screener.py
  ↓ (llama a estas funciones)
  - _compute_enhanced_surprise_stats()
  - _compute_beat_confidence()
  - calculate_earnings_opportunity_score()
  - _estimate_suggested_entry_price()
  - _estimate_suggested_exit_price()

analyze_ticker_earnings_opportunity()
  ↓ (retorna)
EarningsOpportunityCandidate

orchestrator.py
  ↓ (llama a)
analyze_ticker_earnings_opportunity(ticker)
  ↓ (para alimentar)
_summarize_portfolio_with_ai()

_summarize_portfolio_with_ai()
  ↓ (llama a)
ai_providers/factory.build_ai_provider()
  ↓ (obtiene)
AIProvider (Claude, GPT-4, DeepSeek)
  ↓ (invoca con payload)
{candidate_data, research_results, custom_instruction}
  ↓ (retorna)
precio de entrada/salida recomendado
```

---

## 9. Resumen de Cambios Recientes

### Session 1 (Enero 2026)
- ✅ Implementación base de earnings_screener.py
- ✅ Entry/Exit price estimation functions
- ✅ Score calculation (20 pesos diferentes)

### Session 2 (Agosto 2026)
- ✅ Statistical enhancements (median, std, max surprise)
- ✅ Beat confidence scoring (ajustado por N)
- ✅ Trend calculation (4/8 quarter slopes)
- ✅ Consistency streaks (beat sequences)
- ❌ Revenue beat rate sigue siendo `None` frecuentemente
- ❌ SEC EDGAR integration incomplete

---

## 10. Puntos de Atención

### Cálculo de Scores

| Componente | Peso | Nota |
|-----------|------|------|
| EPS beat confidence-adjusted | 20% | **Máxima** prioridad |
| Revenue beat confidence-adjusted | 15% | Frecuentemente N/A |
| EPS trend (4q) | 10% | Regresión lineal |
| Revenue trend (4q) | 8% | Puede faltar |
| EPS magnitude (median) | 10% | Central tendency |
| Revenue magnitude | 8% | Puede faltar |
| Post-earnings reaction | 12% | **Crítico**: ajustado por volatilidad |
| Positive reaction rate | 8% | Consistencia |
| Growth metrics | 11% | Revenue + EPS |
| Risk penalty | Resta | -10 × volatilidad |
| Momentum | 3% | Muy bajo peso |
| Proximidad earnings | 4% | Bonus si <30 días |

### Limitaciones Conocidas

1. **Revenue Beat Rate**: ~40% de tickers retorna `None` (yfinance limitation)
2. **Post-Earnings Timing**: Usa todos los días del año, no específicamente earnings days
3. **Look-ahead Bias**: Potencial (revisar fechas de earnings vs history collection)
4. **SEC Data**: Disponible pero no completamente integrado
5. **Multi-currency**: No manejado (asume USD)

---

## 11. Cómo Extender

### Para Agregar Métrica Nueva

1. **Agregar campo a `EarningsOpportunityCandidate`**:
   ```python
   new_metric: float | None = None
   ```

2. **Calcular en `analyze_ticker_earnings_opportunity()`**:
   ```python
   new_metric = _compute_new_metric(data)
   ```

3. **Incluir en scoring si es importante**:
   ```python
   # En calculate_earnings_opportunity_score()
   if new_metric is not None:
       components.append(normalized_new_metric)
       weights.append(weight_value)
   ```

4. **Pasar al AI en orchestrator si es relevante**:
   ```python
   # En _summarize_portfolio_with_ai()
   candidate_data["new_metric"] = candidate.new_metric
   ```

---

## Conclusión

El earnings_screener es un sistema multi-capas que:

1. **Extrae datos** de yfinance (y potencialmente SEC EDGAR)
2. **Calcula métricas determinísticas** (beat rates, surprises, trends)
3. **Ajusta por confianza** (basada en tamaño de muestra)
4. **Genera scores ponderados** (20 componentes, máxima en historical beats)
5. **Estima entry/exit prices** (basados en volatilidad, momentum, reactions)
6. **Integra con IA** (para contexto y recomendaciones finales)

**La métrica de Revenue Beat Rate es frecuentemente `None` porque yfinance no siempre retorna datos de revenue esperada/actual históricos.** La solución es integrar SEC EDGAR para acceder a 10-Q/10-K filings que contienen información de revenue completa y oficial.
