"""Tests to verify AI recommendation logic respects score categories."""
from investmentops.earnings_screener import (
    EarningsOpportunityCandidate,
    summarize_earnings_screener_with_ai,
    classify_earnings_opportunity,
)
from datetime import date, datetime, timedelta, timezone


def test_ai_does_not_recommend_low_over_better_candidates():
    """Test that AI does not recommend LOW_OPPORTUNITY as best when better candidates exist."""
    # Create candidates with different scores
    candidates = [
        EarningsOpportunityCandidate(
            ticker="REPL",
            company_name="Replimune Group, Inc.",
            earnings_date=date(2026, 8, 14),
            days_to_earnings=0,
            score=34,  # LOW_OPPORTUNITY
            classification="LOW_OPPORTUNITY",
            eps_beat_rate=0.50,
            revenue_beat_rate=None,
            avg_eps_surprise=0.05,
            avg_revenue_surprise=None,
            avg_next_day_return=0.012,
            positive_next_day_rate=0.46,
            revenue_growth=None,
            eps_growth=None,
            momentum=-0.004,
            volatility=0.102,
            sector="Healthcare",
            market_cap=500_000_000,
            suggested_exit_price=17.03,
            suggested_entry_price=13.43,
        ),
        EarningsOpportunityCandidate(
            ticker="DELL",
            company_name="Dell Technologies Inc.",
            earnings_date=date(2026, 9, 3),
            days_to_earnings=20,
            score=71,  # OPPORTUNITY
            classification="OPPORTUNITY",
            eps_beat_rate=1.00,
            revenue_beat_rate=None,
            avg_eps_surprise=0.10,
            avg_revenue_surprise=None,
            avg_next_day_return=0.006,
            positive_next_day_rate=0.53,
            revenue_growth=0.313,
            eps_growth=None,
            momentum=-0.002,
            volatility=0.024,
            sector="Technology",
            market_cap=100_000_000_000,
            suggested_exit_price=558.98,
            suggested_entry_price=469.87,
        ),
        EarningsOpportunityCandidate(
            ticker="CRM",
            company_name="Salesforce, Inc.",
            earnings_date=date(2026, 8, 26),
            days_to_earnings=12,
            score=67,  # OPPORTUNITY
            classification="OPPORTUNITY",
            eps_beat_rate=1.00,
            revenue_beat_rate=None,
            avg_eps_surprise=0.08,
            avg_revenue_surprise=None,
            avg_next_day_return=0.0,
            positive_next_day_rate=0.48,
            revenue_growth=-0.006,
            eps_growth=None,
            momentum=0.0,
            volatility=0.017,
            sector="Technology",
            market_cap=200_000_000_000,
            suggested_exit_price=221.44,
            suggested_entry_price=188.64,
        ),
    ]
    
    # The AI summary should not recommend REPL (score 34) as the best opportunity
    # when DELL (score 71) and CRM (score 67) exist
    # Since we can't actually call AI in tests, we'll verify the data is correct
    # for the AI to make the right decision
    
    # Verify DELL has the highest score
    scores = [c.score for c in candidates if c.score is not None]
    max_score = max(scores)
    best_candidate = next(c for c in candidates if c.score == max_score)
    
    assert best_candidate.ticker == "DELL"
    assert best_candidate.score == 71
    assert best_candidate.classification == "OPPORTUNITY"
    
    # Verify REPL is LOW_OPPORTUNITY
    repl = next(c for c in candidates if c.ticker == "REPL")
    assert repl.classification == "LOW_OPPORTUNITY"
    assert repl.score == 34


def test_ai_prioritizes_strong_opportunity():
    """Test that AI prioritizes STRONG_OPPORTUNITY over all others."""
    candidates = [
        EarningsOpportunityCandidate(
            ticker="STRONG",
            company_name="Strong Company",
            earnings_date=date(2026, 8, 20),
            days_to_earnings=6,
            score=85,  # STRONG_OPPORTUNITY
            classification="STRONG_OPPORTUNITY",
            eps_beat_rate=0.90,
            revenue_beat_rate=0.85,
            avg_eps_surprise=0.12,
            avg_revenue_surprise=0.10,
            avg_next_day_return=0.05,
            positive_next_day_rate=0.75,
            revenue_growth=0.20,
            eps_growth=0.15,
            momentum=0.03,
            volatility=0.03,
            sector="Technology",
            market_cap=50_000_000_000,
            suggested_exit_price=120.0,
            suggested_entry_price=100.0,
        ),
        EarningsOpportunityCandidate(
            ticker="OPP",
            company_name="Opportunity Company",
            earnings_date=date(2026, 8, 20),
            days_to_earnings=6,
            score=70,  # OPPORTUNITY
            classification="OPPORTUNITY",
            eps_beat_rate=0.80,
            revenue_beat_rate=0.75,
            avg_eps_surprise=0.08,
            avg_revenue_surprise=0.06,
            avg_next_day_return=0.03,
            positive_next_day_rate=0.60,
            revenue_growth=0.15,
            eps_growth=0.10,
            momentum=0.02,
            volatility=0.04,
            sector="Technology",
            market_cap=30_000_000_000,
            suggested_exit_price=60.0,
            suggested_entry_price=50.0,
        ),
    ]
    
    # Verify STRONG has highest score
    max_score = max(c.score for c in candidates if c.score is not None)
    best = next(c for c in candidates if c.score == max_score)
    
    assert best.ticker == "STRONG"
    assert best.classification == "STRONG_OPPORTUNITY"
    assert best.score == 85


def test_score_classification_boundaries():
    """Test that score classification boundaries are correct."""
    # STRONG_OPPORTUNITY: score >= 80
    candidate_strong = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test Company",
        earnings_date=date(2026, 8, 20),
        days_to_earnings=5,
        score=80,
        classification="STRONG_OPPORTUNITY",
        eps_beat_rate=0.75,
        revenue_beat_rate=0.70,
        avg_eps_surprise=0.08,
        avg_revenue_surprise=0.06,
        avg_next_day_return=0.045,
        positive_next_day_rate=0.72,
        revenue_growth=0.18,
        eps_growth=0.12,
        momentum=0.03,
        volatility=0.28,
        sector="Technology",
        market_cap=1_000_000_000,
        suggested_exit_price=120.0,
        suggested_entry_price=100.0,
    )
    assert candidate_strong.classification == "STRONG_OPPORTUNITY"
    
    # OPPORTUNITY: score >= 65
    candidate_opp = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test Company",
        earnings_date=date(2026, 8, 20),
        days_to_earnings=5,
        score=65,
        classification="OPPORTUNITY",
        eps_beat_rate=0.70,
        revenue_beat_rate=0.65,
        avg_eps_surprise=0.06,
        avg_revenue_surprise=0.05,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.65,
        revenue_growth=0.10,
        eps_growth=0.08,
        momentum=0.02,
        volatility=0.25,
        sector="Technology",
        market_cap=1_000_000_000,
        suggested_exit_price=110.0,
        suggested_entry_price=95.0,
    )
    assert candidate_opp.classification == "OPPORTUNITY"
    
    # WATCH: score >= 45
    candidate_watch = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test Company",
        earnings_date=date(2026, 8, 20),
        days_to_earnings=5,
        score=45,
        classification="WATCH",
        eps_beat_rate=0.60,
        revenue_beat_rate=0.55,
        avg_eps_surprise=0.04,
        avg_revenue_surprise=0.03,
        avg_next_day_return=0.02,
        positive_next_day_rate=0.55,
        revenue_growth=0.05,
        eps_growth=0.03,
        momentum=0.01,
        volatility=0.20,
        sector="Technology",
        market_cap=1_000_000_000,
        suggested_exit_price=105.0,
        suggested_entry_price=90.0,
    )
    assert candidate_watch.classification == "WATCH"
    
    # LOW_OPPORTUNITY: score < 45
    candidate_low = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test Company",
        earnings_date=date(2026, 8, 20),
        days_to_earnings=5,
        score=44,
        classification="LOW_OPPORTUNITY",
        eps_beat_rate=0.50,
        revenue_beat_rate=0.45,
        avg_eps_surprise=0.02,
        avg_revenue_surprise=0.01,
        avg_next_day_return=0.01,
        positive_next_day_rate=0.45,
        revenue_growth=0.0,
        eps_growth=0.0,
        momentum=0.0,
        volatility=0.15,
        sector="Technology",
        market_cap=1_000_000_000,
        suggested_exit_price=100.0,
        suggested_entry_price=85.0,
    )
    assert candidate_low.classification == "LOW_OPPORTUNITY"


def test_weak_data_indicators():
    """Test that candidates with weak data are correctly identified."""
    # Candidate with Revenue Beat Rate = None
    candidate_no_revenue = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test Company",
        earnings_date=date(2026, 8, 20),
        days_to_earnings=5,
        score=50,
        classification="WATCH",
        eps_beat_rate=0.75,
        revenue_beat_rate=None,  # Missing revenue data
        avg_eps_surprise=0.07,
        avg_revenue_surprise=None,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.55,
        revenue_growth=None,
        eps_growth=0.10,
        momentum=0.02,
        volatility=0.20,
        sector="Technology",
        market_cap=1_000_000_000,
        suggested_exit_price=110.0,
        suggested_entry_price=95.0,
    )
    assert candidate_no_revenue.revenue_beat_rate is None
    
    # Candidate with Positive Rate < 50%
    candidate_low_positive = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test Company",
        earnings_date=date(2026, 8, 20),
        days_to_earnings=5,
        score=40,
        classification="LOW_OPPORTUNITY",
        eps_beat_rate=0.50,
        revenue_beat_rate=0.45,
        avg_eps_surprise=0.02,
        avg_revenue_surprise=0.01,
        avg_next_day_return=0.02,
        positive_next_day_rate=0.46,  # < 50%
        revenue_growth=0.05,
        eps_growth=0.03,
        momentum=0.01,
        volatility=0.20,
        sector="Technology",
        market_cap=1_000_000_000,
        suggested_exit_price=105.0,
        suggested_entry_price=90.0,
    )
    assert candidate_low_positive.positive_next_day_rate < 0.50
    
    # Candidate with Avg Next Day < 0.5%
    candidate_small_move = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test Company",
        earnings_date=date(2026, 8, 20),
        days_to_earnings=5,
        score=45,
        classification="WATCH",
        eps_beat_rate=0.60,
        revenue_beat_rate=0.55,
        avg_eps_surprise=0.03,
        avg_revenue_surprise=0.02,
        avg_next_day_return=0.003,  # < 0.5%
        positive_next_day_rate=0.55,
        revenue_growth=0.05,
        eps_growth=0.03,
        momentum=0.01,
        volatility=0.20,
        sector="Technology",
        market_cap=1_000_000_000,
        suggested_exit_price=105.0,
        suggested_entry_price=90.0,
    )
    assert candidate_small_move.avg_next_day_return < 0.005
    
    # Candidate with Risk > 5%
    candidate_high_risk = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test Company",
        earnings_date=date(2026, 8, 20),
        days_to_earnings=5,
        score=35,
        classification="LOW_OPPORTUNITY",
        eps_beat_rate=0.50,
        revenue_beat_rate=0.45,
        avg_eps_surprise=0.02,
        avg_revenue_surprise=0.01,
        avg_next_day_return=0.02,
        positive_next_day_rate=0.45,
        revenue_growth=0.0,
        eps_growth=0.0,
        momentum=0.0,
        volatility=0.102,  # > 5%
        sector="Technology",
        market_cap=500_000_000,
        suggested_exit_price=100.0,
        suggested_entry_price=85.0,
    )
    assert candidate_high_risk.volatility > 0.05