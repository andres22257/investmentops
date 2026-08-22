# Earnings Screener - Referencia Rápida

## Mapa de Archivos Clave

```
📊 EARNINGS ANALYSIS
├── earnings_screener.py (1800 líneas)
│   ├── EarningsOpportunityCandidate (dataclass)
│   ├── analyze_ticker_earnings_opportunity() [MAIN]
│   ├── calculate_earnings_opportunity_score() [SCORING]
│   ├── calculate_eps_beat_rate()
│   ├── calculate_revenue_beat_rate() ⚠️ Often None
│   ├── _estimate_suggested_entry_price()
│   ├── _estimate_suggested_exit_price()
│   └── Helpers:
│       ├── _compute_enhanced_surprise_stats()
│       ├── _compute_beat_confidence()
│       ├── _calculate_beat_streak()
│       ├── _calculate_trend()
│       └── _compute_enhanced_post_earnings_metrics()
│
├── sec_edgar.py
│   ├── resolve_ticker_cik()
│   └── recent_sec_filing_date() [Partially integrated]
│
├── orchestrator.py
│   ├── run_earnings_screener() [MAIN CLI ENTRY]
│   ├── investigate_and_generate_reports()
│   ├── _summarize_portfolio_with_ai()
│   ├── _summarize_review_with_ai()
│   └── review_portfolio()
│
└── cli/__init__.py
    ├── dispatch() [CLI ROUTER]
    └── Command handlers for:
        ├── momentum-screener (alias: earnings-screener)
        ├── portfolio
        └── portfolio-review
```

---

## Quick Trading Reference

### Score Calculation (0-100)

```
INPUT: ticker → yfinance.Ticker(ticker)
        ↓
        [COLLECT CURRENT MARKET DATA]
        price, RSI, EMA, Bollinger, RVOL, flow, news
        
        ↓ [CALCULATE]
        
        CURRENT SETUP ─── trend, momentum, liquidity, peak risk
        DATA QUALITY ─── missing indicators reduce eligibility/confidence
        NEWS ─── direct current catalyst, never a substitute for setup
        
        HISTORICAL REPORT DATA ─── context only, no score influence
        
RESULT: Score 0-100
        └─→ STRONG_OPPORTUNITY (≥85)
        └─→ OPPORTUNITY (70-84)
        └─→ WATCH (50-69)
        └─→ LOW_OPPORTUNITY (<50)
```

---

## Entry/Exit Price Calculation

### ENTRY PRICE
```
Base: 5% discount from current_price

Adjustments:
+ volatility × 0.5          [Risk = bigger discount]
+ |negative_momentum| × 0.5  [Oversold = bigger discount]
Final: discount ∈ [5%, 35%]
entry_price = current_price × (1 - discount)
```

### EXIT PRICE
```
Base multiple: 1.08 (8% above current)

Tail adjustments:
+ (momentum × 0.5)          [Uptrend? bigger target]

Target multiple ∈ [1.08, 1.30] (8-30% above current)
exit_price = current_price × target_multiple
```

---

## Historical Report Context

```
Historical report fields may be collected for transparency, but they are
not used to select a trade or calculate score, entry, exit, or allocation.
Missing report fields therefore do not invalidate a technically confirmed
momentum setup, while missing current technical fields do.
```

---

## CLI Commands & Flows

### 1. MOMENTUM SCREENER
```bash
python -m investmentops momentum-screener

FLOW:
  cli/dispatch()
    ↓
  orchestrator.run_earnings_screener()
    ↓
  For each ticker in watchlist/predefined:
    analyze_ticker_earnings_opportunity(ticker)
    ↓
    Returns: EarningsOpportunityCandidate
  
OUTPUT:
  Table with:
  - Score (0-100)
  - Classification
  - Entry Target
  - Exit Target
  - Current technical setup and data coverage
  - Momentum, liquidity, news, and peak risk
```

### 2. PORTFOLIO COMMAND
```bash
python -m investmentops portfolio --portfolio portfolio.toml

FLOW:
  cli/dispatch()
    ↓
  orchestrator.investigate_and_generate_reports([tickers])
    ↓
  For each holding:
    1. analyze_ticker_earnings_opportunity()
    2. run_analysis_engines() [financial health, valuation, growth, etc]
    3. _summarize_portfolio_with_ai()
       ↓
       AI receives: earnings opportunity data + fundamentals
       AI returns: entry/exit prices + narrative analysis
  
OUTPUT:
  Markdown report with:
  - Current position details
  - Earnings opportunity score
  - AI-recommended entry/exit
  - Fundamental analysis
  - News relevance
```

### 3. PORTFOLIO REVIEW
```bash
python -m investmentops portfolio-review --portfolio portfolio.toml

FLOW:
  cli/dispatch()
    ↓
  orchestrator.review_portfolio()
    ↓
  _summarize_review_with_ai(holdings_only=True)
    ↓
    AI receives: current holdings only
    AI returns: "HOLD ABOVE $X" and "SELL BELOW $Y" per position
  
OUTPUT:
  Review with hold/sell thresholds for current positions
```

---

## Key Data Structures

### EarningsOpportunityCandidate Fields

```python
# ALWAYS PRESENT
ticker: str                          # "AAPL"
score: float                         # 0-100
classification: str                  # "STRONG_OPPORTUNITY"
earnings_date: date                  # Next earnings
days_to_earnings: int                # 7 days
company_name: str                    # "Apple Inc"
sector: str                          # "Technology"

# HISTORICAL REPORT CONTEXT (informational only)
eps_beat_rate: float | None          # 0.75 (75%)
revenue_beat_rate: float | None      # None ⚠️
eps_beat_confidence: float           # 0.6 (based on N)
revenue_beat_confidence: float       # 0.5

# PRICES (Always calculated if price available)
suggested_entry_price: float         # $150.00
suggested_exit_price: float          # $165.00
current_price: float

# SURPRISES (Newest fields - Aug 2026)
avg_eps_surprise: float              # 0.03 (3%)
median_eps_surprise: float           # 0.02 (more robust)
max_eps_surprise: float              # 0.15 (15% max)
avg_revenue_surprise: float | None
median_revenue_surprise: float | None
max_revenue_surprise: float | None

# HISTORICAL EVENT CONTEXT (informational only)
avg_next_day_return: float           # 0.012 (1.2%)
median_next_day_return: float        # 0.010
positive_next_day_rate: float        # 0.62 (62% positive)
best_next_day_return: float          # 0.045
worst_next_day_return: float         # -0.032

# TRENDS & CONSISTENCY (Newest fields - Aug 2026)
eps_beat_streak_4: int               # 4 consecutive beats
eps_beat_streak_8: int               # 6 consecutive beats
eps_trend_4: float                   # 0.01 (positive trend)
eps_trend_8: float                   # 0.002 (smaller slope)
revenue_beat_streak_4: int | None
revenue_trend_4: float | None

# SEC DATA (Partial integration)
sec_filing_date: date                # Latest 10-Q/10-K
sec_filing_days: int                 # Days ago
beat_probability: float              # Proxy estimate

# CONFIDENCE
analysis_confidence: float           # 0-1 (data quality)
num_earnings_observations: int       # How many quarters
```

---

## Scoring Priorities (Order of Importance)

```
🔴 RED: MUST HAVE (otherwise candidate is rejected)
  - RSI, EMA trend, RVOL, and positive current momentum

🟠 ORANGE: VERY HIGH WEIGHT
  1. Current trend and momentum
  2. Execution liquidity and buyer flow
  3. Peak-risk control

🟡 YELLOW: HIGH WEIGHT
  1. Current news directly related to the ticker
  2. Data completeness and confidence
  3. Current volatility and sector context

Historical report statistics are displayed for transparency only. They do
not affect score, classification, ranking, entry, exit, or allocation.
```

---

## Common Issues & Fixes

### Issue 1: Core technical data is missing
**Cause**: the current quote/history provider did not return RSI, EMA, or RVOL.
**Behavior**: the ticker is excluded from the AI list until the setup can be evaluated.

### Issue 2: Entry price seems wrong
**Check**: Is volatility being calculated?
```python
# In analyze_ticker_earnings_opportunity()
volatility = _safe_pstdev(recent_returns)
if volatility is None:
    # Falls back to 0.0, entry price ≈ current_price × 0.95
```

### Issue 3: Score too low despite good historical report data
**Behavior**: this is intentional. Historical report statistics cannot compensate for a weak current setup.

---

## Function Call Chain (Simplified)

```
USER
  ↓
CLI dispatch()
  ↓
orchestrator.run_earnings_screener()
  ↓
  For each ticker:
    analyze_ticker_earnings_opportunity(ticker)
      ├─ yf.Ticker(ticker).info → current_price, sector, market_cap
      ├─ yf.Ticker(ticker).history(1y) → price history
      ├─ Calculate current RSI, EMA, Bollinger, RVOL, and flow
      ├─ Fetch current ticker-specific news and trading metrics
      ├─ calculate_earnings_opportunity_score() → current setup score 0-100
      ├─ _estimate_suggested_entry_price()
      ├─ _estimate_suggested_exit_price()
      └─ Return EarningsOpportunityCandidate
  ↓
  Sort by score (DESC)
  ↓
CLI format_earnings_screener_output()
  ↓
PRINT TABLE with scores, entry/exit, beat rates
```

---

## Data Quality Signals

### GREEN (High confidence)
- ✅ eps_beat_rate available + high confidence
- ✅ 8+ earnings observations
- ✅ avg_next_day_return + positive_rate both calculated
- ✅ analysis_confidence > 0.7

### YELLOW (Medium confidence)
- ⚠️ revenue_beat_rate = None (yfinance limitation)
- ⚠️ 4-7 earnings observations
- ⚠️ eps_trend not available
- ⚠️ analysis_confidence 0.4-0.7

### RED (Low confidence)
- ❌ eps_beat_rate = None (no earnings data)
- ❌ <4 earnings observations
- ❌ analyze() returns None (ticker invalid)
- ❌ analysis_confidence < 0.4

---

## Test Validation

```bash
# Run earnings screener tests
pytest investmentops/tests/test_earnings_screener.py -v

# Key tests:
✅ test_calculate_revenue_beat_rate()
✅ test_analyze_ticker_earnings_opportunity()
✅ test_suggested_prices_calculation()
✅ test_score_calculation_with_beat_rates()
✅ test_classification_logic()
✅ test_enhanced_metrics_calculation()
✅ test_beat_confidence_scoring()

# All 21 tests passing (Agosto 2026)
```

---

## Integration Checklist

- [x] earnings_screener.py complete
- [x] Entry/Exit prices implemented
- [x] Score weighting finalized
- [x] CLI command added (momentum-screener; earnings-screener kept as alias)
- [x] Portfolio integration
- [x] Portfolio review integration
- [x] AI payload enrichment
- [x] Statistical enhancements (median, std, max)
- [x] Beat confidence scoring
- [x] Trend calculations (4/8 quarters)
- [ ] SEC EDGAR complete integration
- [ ] Revenue beat rate reliability (depends on SEC)
- [ ] Earnings-specific timing (not all 1-year returns)
- [ ] Look-ahead bias audit
- [ ] Multi-currency support
