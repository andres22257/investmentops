# Earnings Screener - Diagramas de Flujo

## 1. Flujo Principal: analyze_ticker_earnings_opportunity()

```
INPUT: "AAPL"
│
├─ STEP 1: Fetch Basic Info (yfinance.Ticker)
│  ├─ Get: currentPrice, market_cap, sector, company_name
│  └─ Output: current_price = $175.50, market_cap = $2.5T
│
├─ STEP 2: Get Earnings Dates
│  ├─ Source: asset.earnings_history / asset.calendar
│  ├─ Filter: Only upcoming (>= today)
│  └─ Output: earnings_date = 2026-08-28, days_to_earnings = 7
│
├─ STEP 3: Collect Earnings Surprises (yfinance)
│  ├─ From: earnings_history
│  ├─ Extract: epsActual, epsEstimate ✅
│  ├─ Extract: revenueActual, revenueEstimate ❌ (Often missing)
│  └─ Output: 
│     eps_actual = [1.52, 1.45, 1.50, 1.47]
│     eps_expected = [1.50, 1.45, 1.48, 1.45]
│     rev_actual = [None, None, None, None] ⚠️
│
├─ STEP 4: Calculate Beat Rates
│  ├─ Function: _beat_rate(actual, expected)
│  ├─ Logic: Count(actual > expected) / Total
│  ├─ eps_beat_rate = 3/4 = 0.75 (75%) ✅
│  └─ revenue_beat_rate = None ❌
│
├─ STEP 5: Calculate Surprise Statistics
│  ├─ For EPS:
│  │  ├─ Surprises = [(1.52/1.50)-1, (1.45/1.45)-1, ...]
│  │  ├─ = [0.0133, 0.0, 0.0135, 0.0138]
│  │  ├─ avg = 0.0101
│  │  ├─ median = 0.0120 (more robust)
│  │  ├─ std = 0.0062
│  │  └─ max = 0.0138
│  │
│  └─ For Revenue:
│     └─ All None (insufficient data)
│
├─ STEP 6: Calculate Confidence Scores
│  ├─ Input: num_beats (3), num_misses (1), total (4)
│  ├─ Function: _compute_beat_confidence(3, 1)
│  ├─ 4 obs = <5, so: 0.2 + (4/5)*0.1 = 0.28
│  └─ eps_beat_confidence = 0.28 (LOW, small sample)
│
├─ STEP 7: Get Price History (1 year)
│  ├─ yf.Ticker("AAPL").history(period="1y")
│  ├─ Extract: Close prices for 252 trading days
│  └─ Output: [170.15, 170.50, 170.45, ..., 175.50]
│
├─ STEP 8: Calculate Post-Earnings Metrics
│  ├─ For each day:
│  │  return_1d = (close[t+1] / close[t]) - 1
│  ├─ Collect: all daily returns [0.002, 0.001, -0.003, ...]
│  ├─ Calculate:
│  │  ├─ avg_1d = 0.0012 (0.12% avg daily)
│  │  ├─ median_1d = 0.0010 (0.10%)
│  │  ├─ std_1d = 0.0145 (1.45% volatility)
│  │  ├─ positive_rate = 0.53 (53% positive days)
│  │  ├─ best_1d = 0.035 (3.5% best day)
│  │  └─ worst_1d = -0.042 (-4.2% worst day)
│  │
│  └─ ⚠️ NOTE: Uses ALL year returns, not earnings-specific
│
├─ STEP 9: Calculate Trends (4 & 8 quarters)
│  ├─ eps_surprises_4q = [0.013, 0.0, 0.014, 0.014]
│  ├─ Use linear regression: slope = _calculate_trend()
│  ├─ eps_trend_4 = 0.0003 (positive, improving)
│  ├─ eps_beat_streak_4 = 3 (3 consecutive beats)
│  └─ (Same for revenue, but mostly None)
│
├─ STEP 10: Extract Current Estimates
│  ├─ From: asset.calendar (if available)
│  ├─ Get: Earnings Average, Earnings High/Low
│  ├─ current_eps_estimate = 1.53
│  └─ current_revenue_estimate = None (rarely available)
│
├─ STEP 11: Calculate Growth Rates
│  ├─ From: asset.quarterly_financials or income_stmt
│  ├─ Compare: latest quarter vs prior quarter
│  ├─ revenue_growth = (120.5B / 118.2B) - 1 = 0.0195 (1.95%)
│  └─ eps_growth = (1.52 / 1.48) - 1 = 0.027 (2.7%)
│
├─ STEP 12: Calculate Momentum & Volatility
│  ├─ recent_returns = last 30 days of daily returns
│  ├─ momentum = mean(recent_returns) = 0.0005 (0.05%)
│  ├─ volatility = std(recent_returns) = 0.0165 (1.65%)
│  └─ risk_component = 0.0165
│
├─ STEP 13: Get SEC Filing Info (Limited)
│  ├─ sec_filing_date = recent_sec_filing_date("AAPL")
│  ├─ Result: 2026-08-15 (10-Q filing)
│  └─ sec_filing_days = 13 days ago
│
├─ STEP 14: Calculate Beat Probability (Proxy)
│  ├─ Function: _estimate_beat_probability()
│  ├─ Logic: Weighted avg of beat_rate + surprise magnitude
│  ├─ Formula: 0.6*eps_component + 0.4*revenue_component + surprise
│  └─ beat_probability = 0.58 (58% likely to beat)
│
├─ STEP 15: Calculate SCORE (0-100) ⭐
│  └─ Function: calculate_earnings_opportunity_score()
│     [See Score Calculation Diagram Below]
│
├─ STEP 16: Estimate Entry Price
│  ├─ Function: _estimate_suggested_entry_price()
│  ├─ Inputs: current_price=$175.50, volatility=0.0165, momentum=0.0005
│  ├─ Base discount: 5% = 0.05
│  ├─ + volatility × 0.5 = 0.0165 × 0.5 = 0.0083
│  ├─ + |negative_momentum| × 0.5 = 0 (positive momentum)
│  ├─ - 2% if beat_rate > 0.7 = -0.02 (applied, since 0.75 > 0.7)
│  ├─ Total discount = 0.05 + 0.0083 - 0.02 = 0.0383 (3.83%)
│  └─ Entry price = $175.50 × (1 - 0.0383) = $168.78
│
├─ STEP 17: Estimate Exit Price
│  ├─ Function: _estimate_suggested_exit_price()
│  ├─ Base multiple: 1.08
│  ├─ Tail = avg_1d (0.0012) + (0.53 × 0.1) + (0.0005 × 0.5)
│  ├─ Tail = 0.0012 + 0.053 + 0.00025 = 0.05445
│  ├─ Target multiple = 1.08 + 0.05445 = 1.13445
│  └─ Exit price = $175.50 × 1.13445 = $199.04
│
├─ STEP 18: Calculate Overall Confidence
│  ├─ num_obs score: 4 obs = +0.5
│  ├─ eps_beat_confidence: 0.28 × 0.5 = +0.14
│  ├─ revenue_beat_confidence: None = 0
│  ├─ has_eps_estimates: +0.5
│  ├─ has_revenue_estimates: 0
│  ├─ post_earnings_data: +0.5
│  ├─ Total: 0.5 + 0.14 + 0 + 0.5 + 0 + 0.5 = 1.64
│  ├─ Max possible: 5.0
│  └─ analysis_confidence = 1.64 / 5.0 = 0.328 (LOW)
│
└─ RETURN: EarningsOpportunityCandidate
   {
     ticker: "AAPL",
     score: 72.5 (would need full calculation)
     classification: "OPPORTUNITY",
     suggested_entry_price: 168.78,
     suggested_exit_price: 199.04,
     eps_beat_rate: 0.75,
     revenue_beat_rate: None,
     eps_beat_confidence: 0.28,
     revenue_beat_confidence: None,
     ... [all other fields]
   }
```

---

## 2. Score Calculation Deep Dive

```
INPUT: All metrics from Step 15 above
│
├─ COMPONENT A: Beat Rates (Highest Priority)
│  ├─ EPS Beat Confidence-Adjusted
│  │  ├─ Value: 0.75 (beat rate) × 0.28 (confidence) = 0.21
│  │  ├─ Normalize: min(1.0, 0.21) = 0.21
│  │  └─ Component A_eps: 0.21 | Weight: 0.20 | Contribution: 0.042
│  │
│  └─ Revenue Beat Confidence-Adjusted
│     └─ Value: None, skip this component
│
├─ COMPONENT B: Trend Analysis
│  ├─ EPS Trend (4 quarters)
│  │  ├─ Raw trend: 0.0003 (positive slope)
│  │  ├─ Normalize: (0.0003 + 0.02) / 0.10 = 0.203
│  │  └─ Component B_eps: 0.203 | Weight: 0.10 | Contribution: 0.0203
│  │
│  └─ Revenue Trend
│     └─ Value: None, skip
│
├─ COMPONENT C: Surprise Magnitude
│  ├─ EPS Surprise
│  │  ├─ Raw: median_eps = 0.0120 (1.2%)
│  │  ├─ Normalize: (0.0120 + 0.05) / 0.20 = 0.306
│  │  └─ Component C_eps: 0.306 | Weight: 0.10 | Contribution: 0.0306
│  │
│  └─ Revenue Surprise
│     └─ Value: None, skip
│
├─ COMPONENT D: Post-Earnings Reaction
│  ├─ Median Next Day Return
│  │  ├─ Raw: median_1d = 0.0010 (0.1%)
│  │  ├─ Volatility penalty: (std_1d - 0.03) × 5 = (0.0145 - 0.03) × 5 = -0.0825
│  │  │  └─ Cap penalty at 0.3 = 0.3 (HIGH, volatility > 3%)
│  │  ├─ Normalize return: (0.0010 + 0.08) / 0.16 = 0.50625
│  │  ├─ Adjust: 0.50625 - 0.3 = 0.20625
│  │  └─ Component D_ret: 0.206 | Weight: 0.12 | Contribution: 0.0247
│  │
│  └─ Positive Next Day Rate
│     ├─ Raw: 0.53 (53% positive)
│     └─ Component D_pos: 0.53 | Weight: 0.08 | Contribution: 0.0424
│
├─ COMPONENT E: Growth Metrics
│  ├─ Revenue Growth
│  │  ├─ Raw: 0.0195 (1.95%)
│  │  ├─ Normalize: (0.0195 + 0.10) / 0.30 = 0.398
│  │  └─ Component E_rev: 0.398 | Weight: 0.06 | Contribution: 0.0239
│  │
│  └─ EPS Growth
│     ├─ Raw: 0.027 (2.7%)
│     ├─ Normalize: (0.027 + 0.10) / 0.30 = 0.423
│     └─ Component E_eps: 0.423 | Weight: 0.05 | Contribution: 0.0212
│
├─ COMPONENT G: Momentum (Minimal Weight)
│  ├─ Raw: 0.0005 (0.05%)
│  ├─ Normalize: (0.0005 + 0.05) / 0.10 = 0.505
│  └─ Component G: 0.505 | Weight: 0.03 | Contribution: 0.0152
│
├─ COMPONENT H: Earnings Proximity
│  ├─ days_to_earnings = 7
│  ├─ If <= 30: bonus = (30 - 7) / 30 = 0.767
│  └─ Component H: 0.767 | Weight: 0.04 | Contribution: 0.0307
│
├─ AGGREGATE COMPONENTS
│  ├─ Total contributions: 0.042 + 0.0203 + 0.0306 + 0.0247 + 0.0424 
│  │                      + 0.0239 + 0.0212 + 0.0152 + 0.0307 = 0.2290
│  ├─ Total weights: 0.20 + 0.10 + 0.10 + 0.12 + 0.08 + 0.06 + 0.05 + 0.03 + 0.04
│  │              = 0.78 (not all components present)
│  └─ Base score = 0.2290 / 0.78 × 100 = 29.36
│
├─ VALIDATE MINIMUM EVIDENCE
│  ├─ Check: At least one of (eps_beat, revenue_beat, post_return, positive_rate)
│  ├─ Have: eps_beat (0.75), post_return (0.001), positive_rate (0.53)
│  └─ ✅ PASS - Continue
│
├─ APPLY RISK PENALTY
│  ├─ risk_component = volatility = 0.0165 (1.65%)
│  ├─ Penalty = -10 × 0.0165 = -0.165 (adjust to component scale)
│  ├─ Actually: penalty = -10 × min(1.0, 0.0165) ≈ -0.165
│  └─ Final score = 29.36 - 1.65 ≈ 27.71
│
└─ CLASSIFY
   ├─ Score < 45
   ├─ Classification: "LOW_OPPORTUNITY"
   └─ ⚠️ NOTE: This example shows how LOW scores are calculated
               (Real AAPL would likely score higher with all components)
```

**Nota**: Este ejemplo es ilustrativo. La puntuación real depende de todos los parámetros actuales.

---

## 3. Entry vs Exit Price Comparison

```
CURRENT PRICE: $175.50
│
├─ ENTRY PRICE LOGIC
│  │
│  └─ Question: "¿A qué precio compradora disciplinadamente?"
│     ├─ Risk indicator: Volatility + negative momentum
│     ├─ Reward indicator: High beat rate (proven performer)
│     │
│     └─ Formula:
│        base_discount = 5%
│        + volatility_adjustment (up to 15% more)
│        + negative_momentum (up to 10% more)
│        - beat_rate_bonus (2% if high performer)
│        = total_discount (2-25%)
│
│        RESULT: $168.78 (3.83% below current)
│
│        Interpretation: "Wait for pullback to $168.78 to buy"
│
├─ EXIT PRICE LOGIC
│  │
│  └─ Question: "¿A qué precio vender para tomar ganancias?"
│     ├─ Target indicator: Post-earnings upside
│     ├─ Consistency indicator: How often positive?
│     ├─ Momentum indicator: Current uptrend?
│     │
│     └─ Formula:
│        base_multiple = 1.08 (8% above current)
│        + historical_returns (if positive)
│        + consistency_bonus (positive_rate × 0.1)
│        + momentum_bonus (if positive trend)
│        = total_multiple (1.08-1.30)
│
│        RESULT: $199.04 (13.4% above current)
│
│        Interpretation: "Exit with profit at $199.04"
│
└─ TRADING STRATEGY
   │
   ├─ Setup: BUY if price drops to $168.78
   ├─ Target: SELL at $199.04
   ├─ Profit Potential: ($199.04 - $168.78) / $168.78 = 17.9%
   ├─ Risk: Current price $175.50 (vs entry $168.78)
   │        Early entry at $175.50 = 5% profit vs 17.9% potential
   └─ Timeframe: Around earnings (7 days away)
```

---

## 4. Data Flow: CLI → Orchestrator → Analysis

```
┌─────────────────────────────────────────────────────────────────┐
│                          USER COMMAND                           │
│        $ python -m investmentops earnings-screener              │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ↓
        ┌────────────────────────────────────────────┐
        │  investmentops/cli/__init__.py             │
        │  dispatch(args)                            │
        ├────────────────────────────────────────────┤
        │ if args.command == "earnings-screener":    │
        │     candidates = orchestrator.run_earnings_screener()
        └────────────────────┬───────────────────────┘
                             │
                             ↓
        ┌────────────────────────────────────────────┐
        │  investmentops/core/orchestrator.py        │
        │  run_earnings_screener()                   │
        ├────────────────────────────────────────────┤
        │  - Load tickers (watchlist or default)    │
        │  - For each ticker:                       │
        │    └─→ analyze_ticker_earnings_opportunity()
        │        └─→ Returns: EarningsOpportunityCandidates
        │  - Sort by score (DESC)                   │
        │  - Return: [Candidate1, Candidate2, ...]  │
        └────────────────────┬───────────────────────┘
                             │
                             ↓
        ┌────────────────────────────────────────────┐
        │  investmentops/earnings_screener.py        │
        │  analyze_ticker_earnings_opportunity(tkr)  │
        ├────────────────────────────────────────────┤
        │ ┌─────────────────────────────────────┐   │
        │ │ 1. Fetch data (yfinance)           │   │
        │ │ 2. Calculate beat rates            │   │
        │ │ 3. Calculate surprises stats       │   │
        │ │ 4. Calculate confidence            │   │
        │ │ 5. Calculate post-earnings returns │   │
        │ │ 6. Calculate trends                │   │
        │ │ 7. Estimate score                  │   │
        │ │ 8. Estimate entry/exit prices      │   │
        │ │ 9. Calculate overall confidence    │   │
        │ │ 10. Return: EarningsOpportunityCandidateCandidate
        │ └─────────────────────────────────────┘   │
        └────────────────────┬───────────────────────┘
                             │
                             ↓
        ┌────────────────────────────────────────────┐
        │  investmentops/cli/__init__.py             │
        │  format_earnings_screener_output()         │
        ├────────────────────────────────────────────┤
        │ Convert to:                                │
        │ ┌──────────────────────────────────────┐  │
        │ │ TICKER │ SCORE │ CLASSIFICATION     │  │
        │ ├────────┼───────┼──────────────────┤  │
        │ │ AAPL   │ 72.5  │ OPPORTUNITY      │  │
        │ │ MSFT   │ 68.2  │ OPPORTUNITY      │  │
        │ │ TSLA   │ 52.1  │ WATCH            │  │
        │ │ META   │ 35.8  │ LOW_OPPORTUNITY  │  │
        │ └──────────────────────────────────────┘  │
        │ (Plus: Entry/Exit prices, Beat rates)     │
        └────────────────────┬───────────────────────┘
                             │
                             ↓
                    ┌─────────────────┐
                    │  STDOUT (Print) │
                    └─────────────────┘
```

---

## 5. Why Revenue Beat Rate is Often None

```
DATA COLLECTION FLOW FOR REVENUE
│
├─ PRIMARY SOURCE: yfinance.Ticker("AAPL").earnings_history
│  │
│  └─ Expected structure:
│     {
│       "date": "2026-07-31",
│       "epsActual": 1.52,          ✅ Usually present
│       "epsEstimate": 1.50,        ✅ Usually present
│       "epsActual": 1.52,          ✅ Usually present
│       "revenueActual": 120500000,    ❓ Inconsistent
│       "revenueEstimate": 119200000   ❓ Inconsistent
│     }
│
│  └─ Reality check: Many tickers missing revenue data
│     └─ Result: rev_actual = [], rev_expected = []
│
├─ FALLBACK: yfinance.Ticker("AAPL").quarterly_earnings
│  │
│  └─ Expected structure:
│     {
│       "reportedEPS": 1.52,            ✅ Sometimes
│       "estimatedEPS": 1.50,           ✅ Sometimes
│       "reportedRevenue": 120500000,   ⚠️  Unreliable
│       "estimatedRevenue": 119200000   ⚠️  Unreliable
│     }
│
│  └─ Reality check: Often empty or None
│
├─ CALCULATE BEAT RATE
│  │
│  └─ If rev_actual is empty:
│     revenue_beat_rate = calculate_revenue_beat_rate([], [])
│     │
│     └─ Returns: None (no valid pairs to compare)
│
└─ RESULT: revenue_beat_rate = None ~40-50% of tickers

SOLUTION (Not yet implemented):
│
├─ SEC EDGAR Integration
│  └─ Parse 10-Q/10-K filings
│     ├─ Extract: "Results of Operations" section
│     ├─ Find: Reported revenue vs. expectations
│     ├─ Build: Complete historical dataset
│     └─ Return: Reliable revenue_beat_rate
│
└─ Current Status: ❌ Function exists, integration incomplete
```

---

## 6. Integration Points Between Components

```
                    ┌──────────────────────┐
                    │  earnings_screener.py │
                    │ analyze_ticker_opts() │
                    └──────────┬───────────┘
                               │
                  ┌────────────┼────────────┐
                  │            │            │
                  ↓            ↓            ↓
            ┌──────────┐  ┌──────────┐  ┌────────┐
            │ yfinance │  │ sec_edgar│  │ price  │
            │          │  │ (limited)│  │ stats  │
            └────┬─────┘  └────┬─────┘  └───┬────┘
                 │            │             │
                 └────────────┼─────────────┘
                              │
                  ┌───────────┘
                  │
                  ↓
        ┌──────────────────────┐
        │ orchestrator.py      │
        │ run_earnings_screener│
        └──────────┬───────────┘
                   │
      ┌────────────┼────────────┐
      │            │            │
      ↓            ↓            ↓
  ┌────────┐  ┌────────┐  ┌──────────────┐
  │ Score  │  │ Entry/ │  │ Confidence   │
  │        │  │ Exit   │  │              │
  └────┬───┘  └───┬────┘  └──────┬───────┘
       │          │              │
       └──────────┼──────────────┘
                  │
                  ↓
        ┌──────────────────────┐
        │ EarningsOpportunityCan
        │ didate (dataclass)   │
        └──────────┬───────────┘
                   │
                   ↓
    ┌──────────────────────────┐
    │ Portfolio/Review Command  │
    │ _summarize_*_with_ai()   │
    └──────────┬───────────────┘
               │
               ↓
    ┌──────────────────────────┐
    │ AI Provider (Claude, GPT)│
    │ custom_instruction for   │
    │ entry/exit prices        │
    └──────────┬───────────────┘
               │
               ↓
    ┌──────────────────────────┐
    │ Markdown Report Output   │
    │ with AI-refined prices   │
    └──────────────────────────┘
```

---

## 7. Summary Checklist

- [x] Data collection (yfinance)
- [x] Beat rate calculation
- [x] Surprise statistics (avg, median, max, std)
- [x] Confidence scoring (based on N)
- [x] Post-earnings metrics
- [x] Trend analysis (4/8 quarters)
- [x] Entry price estimation
- [x] Exit price estimation
- [x] Score calculation (20 weighted components)
- [x] CLI integration
- [x] AI payload enrichment
- [ ] SEC EDGAR complete integration
- [ ] Revenue beat rate reliability
- [ ] Earnings-specific timing fix
- [ ] Look-ahead bias audit
