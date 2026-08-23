"""Test to verify AI payload contains all enhanced metrics."""
from investmentops.earnings_screener import (
    EarningsOpportunityCandidate,
    summarize_earnings_screener_with_ai,
)
from datetime import date
from unittest.mock import patch, MagicMock


def test_ai_payload_contains_enhanced_post_earnings_metrics():
    """Test that AI payload includes enhanced post-earnings reaction distribution."""
    candidates = [
        EarningsOpportunityCandidate(
            ticker="TEST",
            company_name="Test Company",
            earnings_date=date(2026, 9, 1),
            days_to_earnings=15,
            score=75,
            classification="OPPORTUNITY",
            eps_beat_rate=0.80,
            revenue_beat_rate=0.70,
            avg_eps_surprise=0.05,
            avg_revenue_surprise=0.03,
            avg_next_day_return=0.04,
            positive_next_day_rate=0.65,
            revenue_growth=0.15,
            eps_growth=0.10,
            momentum=0.02,
            volatility=0.03,
            sector="Technology",
            market_cap=10_000_000_000,
            suggested_exit_price=120.0,
            suggested_entry_price=100.0,
            # Enhanced metrics
            median_eps_surprise=0.06,
            median_revenue_surprise=0.04,
            max_eps_surprise=0.15,
            max_revenue_surprise=0.12,
            num_eps_beats=8,
            num_eps_misses=2,
            num_revenue_beats=7,
            num_revenue_misses=3,
            median_next_day_return=0.035,
            best_next_day_return=0.10,
            worst_next_day_return=-0.05,
            next_day_return_std=0.04,
            avg_2day_return=0.06,
            avg_3day_return=0.08,
            avg_5day_return=0.12,
            avg_positive_return_magnitude=0.06,
            avg_negative_return_magnitude=-0.04,
            earnings_reaction_volatility=0.045,
            eps_beat_confidence=0.85,
            revenue_beat_confidence=0.80,
            eps_beat_streak_4=3,
            eps_beat_streak_8=5,
            eps_trend_4=0.02,
            eps_trend_8=0.015,
            revenue_trend_4=0.01,
            revenue_trend_8=0.008,
            beat_probability=0.75,
            expectation_difficulty="NORMAL",
            surprise_to_reaction_correlation=0.5,
            num_earnings_observations=10,
        )
    ]
    
    # Mock the AI provider to capture the payload
    captured_payload = {}
    
    def mock_provider_complete(prompt, data):
        nonlocal captured_payload
        captured_payload = data
        class MockResponse:
            content = "Mock AI response"
        return MockResponse()
    
    with patch('investmentops.earnings_screener.build_ai_provider') as mock_build:
        mock_provider = MagicMock()
        mock_provider.complete = mock_provider_complete
        mock_build.return_value = mock_provider
        
        with patch('investmentops.earnings_screener.resolve_agent_provider') as mock_resolve:
            mock_selection = type('obj', (object,), {'provider': 'test'})()
            mock_resolve.return_value = mock_selection
            
        with patch('investmentops.earnings_screener.load_prompt') as mock_prompt:
            mock_prompt.return_value = "Mock prompt"
            
        with patch('investmentops.earnings_screener.load_portfolio_profile') as mock_portfolio:
            mock_portfolio_obj = MagicMock()
            mock_portfolio_obj.cash = 10000.0
            mock_portfolio_obj.risk_profile = "aggressive"
            mock_portfolio_obj.positions = []
            mock_portfolio.return_value = mock_portfolio_obj
        
        try:
            summarize_earnings_screener_with_ai(candidates)
        except Exception:
            pass  # We just want to capture the payload
    
    # Verify payload contains enhanced metrics
    assert "opportunities" in captured_payload
    assert len(captured_payload["opportunities"]) == 1
    
    opp = captured_payload["opportunities"][0]
    
    # Verify enhanced post-earnings metrics are in payload
    assert "median_next_day_return" in opp
    assert opp["median_next_day_return"] == 0.035
    assert "best_next_day_return" in opp
    assert opp["best_next_day_return"] == 0.10
    assert "worst_next_day_return" in opp
    assert opp["worst_next_day_return"] == -0.05
    assert "next_day_return_std" in opp
    assert opp["next_day_return_std"] == 0.04
    assert "earnings_reaction_volatility" in opp
    assert opp["earnings_reaction_volatility"] == 0.045
    assert "avg_2day_return" in opp
    assert opp["avg_2day_return"] == 0.06
    assert "avg_3day_return" in opp
    assert opp["avg_3day_return"] == 0.08
    assert "avg_5day_return" in opp
    assert opp["avg_5day_return"] == 0.12
    assert "avg_positive_return_magnitude" in opp
    assert opp["avg_positive_return_magnitude"] == 0.06
    assert "avg_negative_return_magnitude" in opp
    assert opp["avg_negative_return_magnitude"] == -0.04
    
    # Verify trend and consistency metrics
    assert "eps_beat_streak_4" in opp
    assert opp["eps_beat_streak_4"] == 3
    assert "eps_beat_streak_8" in opp
    assert opp["eps_beat_streak_8"] == 5
    assert "eps_trend_4" in opp
    assert opp["eps_trend_4"] == 0.02
    assert "eps_trend_8" in opp
    assert opp["eps_trend_8"] == 0.015
    assert "revenue_trend_4" in opp
    assert opp["revenue_trend_4"] == 0.01
    assert "revenue_trend_8" in opp
    assert opp["revenue_trend_8"] == 0.008
    
    # Verify confidence metrics
    assert "eps_beat_confidence" in opp
    assert opp["eps_beat_confidence"] == 0.85
    assert "revenue_beat_confidence" in opp
    assert opp["revenue_beat_confidence"] == 0.80
    
    # Verify correlation and observation count
    assert "surprise_to_reaction_correlation" in opp
    assert opp["surprise_to_reaction_correlation"] == 0.5
    assert "num_earnings_observations" in opp
    assert opp["num_earnings_observations"] == 10


def test_ai_payload_includes_all_25_candidates():
    """Test that the AI payload does not truncate the screener result list."""
    candidates = [
        EarningsOpportunityCandidate(
            ticker=f"T{i:02d}",
            company_name=f"Test Company {i}",
            earnings_date=None,
            days_to_earnings=None,
            score=75 - i,
            classification="OPPORTUNITY",
            eps_beat_rate=None,
            revenue_beat_rate=None,
            avg_eps_surprise=None,
            avg_revenue_surprise=None,
            avg_next_day_return=None,
            positive_next_day_rate=None,
            revenue_growth=None,
            eps_growth=None,
            momentum=0.01,
            volatility=0.03,
        )
        for i in range(25)
    ]
    captured_payload = {}

    def mock_provider_complete(prompt, data):
        captured_payload.update(data)
        return type("MockResponse", (), {"content": "Mock AI response"})()

    with patch("investmentops.earnings_screener.build_ai_provider") as mock_build:
        mock_provider = MagicMock()
        mock_provider.complete = mock_provider_complete
        mock_build.return_value = mock_provider
        with patch("investmentops.earnings_screener.resolve_agent_provider") as mock_resolve:
            mock_resolve.return_value = type("Selection", (), {"provider": "test"})()
            with patch("investmentops.earnings_screener.load_prompt", return_value="Mock prompt"):
                with patch("investmentops.earnings_screener.load_portfolio_profile") as mock_portfolio:
                    mock_portfolio.return_value = MagicMock(
                        cash=10000.0,
                        risk_profile="aggressive",
                        positions=[],
                    )
                    summarize_earnings_screener_with_ai(candidates)

    assert [item["ticker"] for item in captured_payload["opportunities"]] == [
        f"T{i:02d}" for i in range(25)
    ]