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
        ├── earnings-screener
        ├── portfolio
        └── portfolio-review
```

---

## Quick Scoring Reference

### Score Calculation (0-100)

```
INPUT: ticker → yfinance.Ticker(ticker)
        ↓
        [COLLECT HISTORICAL EARNINGS]
        eps_actual, eps_expected
        rev_actual, rev_expected
        
        ↓ [CALCULATE]
        
        20% ─── EPS beat rate × confidence     (HIGHEST PRIORITY)
        15% ─── Revenue beat rate × conf       (Often missing)
        10% ─── EPS trend (4 quarters)
         8% ─── Revenue trend
        10% ─── EPS surprise magnitude (median)
         8% ─── Revenue surprise magnitude
        12% ─── Post-earnings day return
         8% ─── Consistency (positive rate)
         4% ─── Surprise→reaction correlation
        11% ─── Growth (revenue + EPS)
         3% ─── Momentum (MINIMAL)
         4% ─── Earnings proximity
        
        THEN APPLY:
        -10 × volatility penalty
        
RESULT: Score 0-100
        └─→ STRONG_OPPORTUNITY (≥80)
        └─→ OPPORTUNITY (65-79)
        └─→ WATCH (45-64)
        └─→ LOW_OPPORTUNITY (<45)
```

---

## Entry/Exit Price Calculation

### ENTRY PRICE
```
Base: 5% discount from current_price

Adjustments:
+ volatility × 0.5          [Risk = bigger discount]
+ |negative_momentum| × 0.5  [Oversold = bigger discount]
- 2% if beat_rate > 0.7     [Proven performer = smaller discount]

Final: discount ∈ [2%, 25%]
entry_price = current_price × (1 - discount)
```

### EXIT PRICE
```
Base multiple: 1.08 (8% above current)

Tail adjustments:
+ avg_next_day_return       [Positive? add to target]
+ (positive_rate × 0.1)     [Consistency bonus]
+ (momentum × 0.5)          [Uptrend? bigger target]

Target multiple ∈ [1.08, 1.30] (8-30% above current)
exit_price = current_price × target_multiple
```

---

## Revenue Beat Rate: Why It's Often `None`

```
DATA FLOW:
yfinance.Ticker(ticker).earnings_history
    ├─ ✅ Has: epsActual, epsEstimate (RELIABLE)
    └─ ❌ Missing/Incomplete: revenueActual, revenueEstimate
    
FALLBACK:
yfinance.Ticker(ticker).quarterly_earnings
    ├─ ✅ Some: reportedEPS
    └─ ❌ Inconsistent: reportedRevenue, estimatedRevenue

RESULT:
    eps_beat_rate: Usually calculated ✅
    revenue_beat_rate: Often None ⚠️ (~40-50% of tickers)

SOLUTION (NOT YET IMPLEMENTED):
SEC EDGAR 10-Q/10-K
    ├─ ✅ Revenue actual (reported earnings)
    ├─ ✅ Revenue expected (guidance section)
    └─ ✅ Complete history (5+ years)
```

---

## CLI Commands & Flows

### 1. EARNINGS SCREENER
```bash
python -m investmentops earnings-screener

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
  - EPS Beat Rate (if available)
  - Revenue Beat Rate (if available)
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

# BEAT RATES (frequ. Revenue=None)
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

# POST-EARNINGS REACTIONS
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
🔴 RED: MUST HAVE (otherwise score = 0)
  - At least one of: eps_beat_rate, revenue_beat_rate, 
                     avg_next_day_return, positive_next_day_rate

🟠 ORANGE: VERY HIGH WEIGHT
  1. EPS beat rate (confidence-adjusted)       [20%]
  2. Revenue beat rate (confidence-adjusted)   [15%]
  3. Post-earnings reaction quality            [12%]

🟡 YELLOW: HIGH WEIGHT
  1. EPS trend direction (4 quarters)          [10%]
  2. EPS surprise magnitude                    [10%]
  3. Consistency metrics (streaks, positive%)  [13%]

🟢 GREEN: MEDIUM WEIGHT
  1. Growth metrics (revenue + EPS)            [11%]
  2. Volatility penalty                        [-10 × vol]

🔵 BLUE: LOW WEIGHT
  1. Momentum                                  [3%]
  2. Earnings proximity                        [4%]
```

---

## Common Issues & Fixes

### Issue 1: revenue_beat_rate is None
**Cause**: yfinance doesn't have revenue estimate data
**Check**: 
```python
from earnings_screener import analyze_ticker_earnings_opportunity
candidate = analyze_ticker_earnings_opportunity("AAPL")
print(candidate.revenue_beat_rate)  # None? Expected
print(candidate.eps_beat_rate)      # Should be available
```
**Fix**: Use SEC EDGAR integration (not yet complete)

### Issue 2: Entry price seems wrong
**Check**: Is volatility being calculated?
```python
# In analyze_ticker_earnings_opportunity()
volatility = _safe_pstdev(recent_returns)
if volatility is None:
    # Falls back to 0.0, entry price ≈ current_price × 0.95
```

### Issue 3: Score too low despite good beat rate
**Check**: Is confidence included?
```python
# Score uses: eps_beat_rate × confidence
# Not just: eps_beat_rate alone
# Low N (few observations) = lower confidence multiplier
```

### Issue 4: Revenue-only companies (SaaS) have low scores
**Why**: Revenue beat rate usually None, less weight given
**Fix**: Monitor eps_trend_4 and post_earnings return instead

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
      ├─ yf.Ticker(ticker).earnings_history → eps_actual, eps_expected
      ├─ yf.Ticker(ticker).history(1y) → price history
      ├─ _collect_earnings_surprises() → returns (eps_a, eps_e, rev_a, rev_e)
      ├─ calculate_eps_beat_rate()
      ├─ calculate_revenue_beat_rate() [Often None]
      ├─ _compute_enhanced_surprise_stats() → {avg, median, std, max}
      ├─ _compute_beat_confidence() → 0-1 based on N
      ├─ _compute_enhanced_post_earnings_metrics() → {avg_1d, median_1d, etc}
      ├─ _calculate_beat_streak() & _calculate_trend()
      ├─ _growth_from_financials() → revenue_growth, eps_growth
      ├─ calculate_earnings_opportunity_score() → 0-100
      │  └─ Calls with 30+ parameters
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
- [x] CLI command added (earnings-screener)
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
