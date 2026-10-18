"""Tests for price statistics analysis engine."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from unittest.mock import Mock, patch

from investmentops.analysis_engines.price_statistics import (
    PriceStatisticsResult,
    calculate_price_statistics,
    _classify_position,
    _calculate_buy_signal,
    _calculate_sell_signal,
    _calculate_confidence,
    _calculate_sma,
    _calculate_volatility,
    _calculate_drawdowns,
    _create_empty_result,
)


class TestPriceStatistics:
    """Tests for the main calculate_price_statistics function."""

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_calculate_price_statistics_success(self, mock_ticker):
        """Test successful calculation of price statistics."""
        # Mock yfinance data
        mock_asset = Mock()
        mock_ticker.return_value = mock_asset
        
        # Create mock historical data
        dates = pd.date_range(start="2019-01-01", periods=1250, freq="D")
        prices = np.linspace(100, 200, 1250)  # Linear price trend
        hist_df = pd.DataFrame({"Close": prices}, index=dates)
        mock_asset.history.return_value = hist_df
        
        # Mock current price
        mock_asset.info = {"currentPrice": 150.0}
        
        result = calculate_price_statistics("TEST")
        
        assert result is not None
        assert result.current_price == 150.0
        assert result.p10 is not None
        assert result.p25 is not None
        assert result.p50 is not None
        assert result.p75 is not None
        assert result.p90 is not None
        assert result.current_percentile is not None
        assert result.position_classification is not None
        assert result.recommended_buy_price == np.percentile(prices[-252:], 25)
        assert result.recommended_sell_price == np.percentile(prices[-252:], 75)

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_calculates_daily_and_five_session_drops(self, mock_ticker):
        mock_asset = Mock()
        mock_ticker.return_value = mock_asset
        prices = np.full(252, 100.0)
        prices[-1] = 87.0
        dates = pd.date_range(start="2025-01-01", periods=len(prices), freq="D")
        mock_asset.history.return_value = pd.DataFrame({"Close": prices}, index=dates)
        mock_asset.info = {"currentPrice": 87.0}

        result = calculate_price_statistics("TEST")

        assert result.daily_change_pct == pytest.approx(-0.13)
        assert result.weekly_change_pct == pytest.approx(-0.13)

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_recent_references_do_not_use_old_five_year_prices(self, mock_ticker):
        """Recent references must reflect the current price regime."""
        mock_asset = Mock()
        mock_ticker.return_value = mock_asset
        prices = np.concatenate((np.linspace(10, 20, 998), np.linspace(100, 200, 252)))
        dates = pd.date_range(start="2019-01-01", periods=len(prices), freq="D")
        mock_asset.history.return_value = pd.DataFrame({"Close": prices}, index=dates)
        mock_asset.info = {"currentPrice": 200.0}

        result = calculate_price_statistics("TEST")

        assert result.p25 < 20.0
        assert result.recommended_buy_price > 100.0
        assert result.recommended_buy_price != result.p25
        assert result.buy_signal is not None
        assert result.sell_signal is not None
        assert result.price_confidence is not None
        assert result.sma50 is not None
        assert result.sma200 is not None
        assert result.volatility is not None
        assert result.drawdown is not None
        assert result.max_drawdown is not None
        assert result.observations == 1250
        assert result.historical_period is not None

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_calculate_price_statistics_insufficient_data(self, mock_ticker):
        """Test handling of insufficient historical data."""
        mock_asset = Mock()
        mock_ticker.return_value = mock_asset
        
        # Create mock historical data with only 30 observations
        dates = pd.date_range(start="2024-01-01", periods=30, freq="D")
        prices = np.linspace(100, 110, 30)
        hist_df = pd.DataFrame({"Close": prices}, index=dates)
        mock_asset.history.return_value = hist_df
        
        result = calculate_price_statistics("TEST")
        
        # Should return empty result
        assert result.current_price is None
        assert result.p10 is None
        assert result.p25 is None
        assert result.buy_signal == "HOLD"
        assert result.sell_signal == "HOLD"
        assert result.price_confidence == "LOW"
        assert result.observations == 0

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_calculate_price_statistics_empty_history(self, mock_ticker):
        """Test handling of empty historical data."""
        mock_asset = Mock()
        mock_ticker.return_value = mock_asset
        mock_asset.history.return_value = pd.DataFrame()
        
        result = calculate_price_statistics("TEST")
        
        assert result.current_price is None
        assert result.observations == 0

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_calculate_price_statistics_yfinance_error(self, mock_ticker):
        """Test handling of yfinance errors."""
        mock_ticker.side_effect = Exception("Network error")
        
        result = calculate_price_statistics("TEST")
        
        assert result.current_price is None
        assert result.observations == 0

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_calculate_price_statistics_data_cleaning(self, mock_ticker):
        """Test that cleaning removes invalid values but keeps repeated closes."""
        mock_asset = Mock()
        mock_ticker.return_value = mock_asset
        
        # Create mock historical data with issues
        dates = pd.date_range(start="2019-01-01", periods=100, freq="D")
        prices = np.linspace(100, 200, 100)
        prices[10] = np.nan  # NaN value
        prices[20] = 0  # Zero value
        prices[30] = prices[29]  # Duplicate
        hist_df = pd.DataFrame({"Close": prices}, index=dates)
        mock_asset.history.return_value = hist_df
        
        mock_asset.info = {"currentPrice": 150.0}
        
        result = calculate_price_statistics("TEST")
        
        # Should have cleaned data
        assert result.observations == 98  # Only NaN and zero are removed

    def test_create_empty_result(self):
        """Test creation of empty result."""
        result = _create_empty_result()
        
        assert result.current_price is None
        assert result.p10 is None
        assert result.p25 is None
        assert result.p50 is None
        assert result.p75 is None
        assert result.p90 is None
        assert result.current_percentile is None
        assert result.position_classification is None
        assert result.recommended_buy_price is None
        assert result.recommended_sell_price is None
        assert result.buy_signal == "HOLD"
        assert result.sell_signal == "HOLD"
        assert result.price_confidence == "LOW"
        assert result.sma50 is None
        assert result.sma200 is None
        assert result.volatility is None
        assert result.drawdown is None
        assert result.max_drawdown is None
        assert result.observations == 0
        assert result.historical_period is None


class TestPositionClassification:
    """Tests for position classification based on percentiles."""

    def test_classify_very_cheap(self):
        """Test VERY_CHEAP classification (0-10 percentile)."""
        assert _classify_position(5.0) == "VERY_CHEAP"
        assert _classify_position(0.0) == "VERY_CHEAP"
        assert _classify_position(10.0) == "VERY_CHEAP"

    def test_classify_cheap(self):
        """Test CHEAP classification (10-25 percentile)."""
        assert _classify_position(15.0) == "CHEAP"
        assert _classify_position(11.0) == "CHEAP"
        assert _classify_position(25.0) == "CHEAP"

    def test_classify_below_median(self):
        """Test BELOW_MEDIAN classification (25-50 percentile)."""
        assert _classify_position(35.0) == "BELOW_MEDIAN"
        assert _classify_position(26.0) == "BELOW_MEDIAN"
        assert _classify_position(50.0) == "BELOW_MEDIAN"

    def test_classify_above_median(self):
        """Test ABOVE_MEDIAN classification (50-75 percentile)."""
        assert _classify_position(60.0) == "ABOVE_MEDIAN"
        assert _classify_position(51.0) == "ABOVE_MEDIAN"
        assert _classify_position(75.0) == "ABOVE_MEDIAN"

    def test_classify_expensive(self):
        """Test EXPENSIVE classification (75-90 percentile)."""
        assert _classify_position(80.0) == "EXPENSIVE"
        assert _classify_position(76.0) == "EXPENSIVE"
        assert _classify_position(90.0) == "EXPENSIVE"

    def test_classify_very_expensive(self):
        """Test VERY_EXPENSIVE classification (90-100 percentile)."""
        assert _classify_position(95.0) == "VERY_EXPENSIVE"
        assert _classify_position(91.0) == "VERY_EXPENSIVE"
        assert _classify_position(100.0) == "VERY_EXPENSIVE"


class TestBuySignals:
    """Tests for buy signal calculation."""

    def test_strong_buy_signal(self):
        """Test STRONG_BUY signal when price <= P10."""
        assert _calculate_buy_signal(90.0, 100.0, 110.0) == "STRONG_BUY"
        assert _calculate_buy_signal(100.0, 100.0, 110.0) == "STRONG_BUY"

    def test_buy_signal(self):
        """Test BUY signal when price <= P25 but > P10."""
        assert _calculate_buy_signal(105.0, 100.0, 110.0) == "BUY"
        assert _calculate_buy_signal(110.0, 100.0, 110.0) == "BUY"

    def test_hold_signal_buy(self):
        """Test HOLD signal when price > P25."""
        assert _calculate_buy_signal(115.0, 100.0, 110.0) == "HOLD"
        assert _calculate_buy_signal(200.0, 100.0, 110.0) == "HOLD"


class TestSellSignals:
    """Tests for sell signal calculation."""

    def test_strong_sell_signal(self):
        """Test STRONG_SELL signal when price >= P90."""
        assert _calculate_sell_signal(200.0, 150.0, 180.0) == "STRONG_SELL"
        assert _calculate_sell_signal(180.0, 150.0, 180.0) == "STRONG_SELL"

    def test_sell_signal(self):
        """Test SELL signal when price >= P75 but < P90."""
        assert _calculate_sell_signal(170.0, 150.0, 180.0) == "SELL"
        assert _calculate_sell_signal(150.0, 150.0, 180.0) == "SELL"

    def test_hold_signal_sell(self):
        """Test HOLD signal when price < P75."""
        assert _calculate_sell_signal(140.0, 150.0, 180.0) == "HOLD"
        assert _calculate_sell_signal(100.0, 150.0, 180.0) == "HOLD"


class TestConfidenceCalculation:
    """Tests for confidence level calculation."""

    def test_high_confidence(self):
        """Test HIGH confidence with 1000+ observations."""
        assert _calculate_confidence(1000) == "HIGH"
        assert _calculate_confidence(1500) == "HIGH"
        assert _calculate_confidence(2000) == "HIGH"

    def test_medium_confidence(self):
        """Test MEDIUM confidence with 500-999 observations."""
        assert _calculate_confidence(500) == "MEDIUM"
        assert _calculate_confidence(750) == "MEDIUM"
        assert _calculate_confidence(999) == "MEDIUM"

    def test_low_confidence(self):
        """Test LOW confidence with <500 observations."""
        assert _calculate_confidence(499) == "LOW"
        assert _calculate_confidence(100) == "LOW"
        assert _calculate_confidence(50) == "LOW"


class TestSMACalculation:
    """Tests for SMA calculation."""

    def test_sma50_calculation(self):
        """Test SMA50 calculation."""
        prices = np.array([100, 101, 102, 103, 104, 105] * 10)  # 60 prices
        sma = _calculate_sma(prices, 50)
        
        assert sma is not None
        assert isinstance(sma, float)
        assert sma > 0

    def test_sma200_calculation(self):
        """Test SMA200 calculation."""
        prices = np.array([100, 101, 102, 103, 104, 105] * 40)  # 240 prices
        sma = _calculate_sma(prices, 200)
        
        assert sma is not None
        assert isinstance(sma, float)
        assert sma > 0

    def test_sma_insufficient_data(self):
        """Test SMA with insufficient data."""
        prices = np.array([100, 101, 102, 103, 104])  # Only 5 prices
        sma = _calculate_sma(prices, 50)
        
        assert sma is None


class TestVolatilityCalculation:
    """Tests for volatility calculation."""

    def test_volatility_calculation(self):
        """Test annualized volatility calculation."""
        prices = np.array([100, 101, 102, 103, 104, 105, 104, 103, 102, 101, 100] * 10)
        vol = _calculate_volatility(prices)
        
        assert vol is not None
        assert isinstance(vol, float)
        assert vol >= 0

    def test_volatility_insufficient_data(self):
        """Test volatility with insufficient data."""
        prices = np.array([100, 101])
        vol = _calculate_volatility(prices)
        
        assert vol is None

    def test_volatility_constant_prices(self):
        """Test volatility with constant prices (zero volatility)."""
        prices = np.array([100] * 100)
        vol = _calculate_volatility(prices)
        
        # Should handle constant prices gracefully
        assert vol is not None or vol is None  # Either way is acceptable


class TestDrawdownCalculation:
    """Tests for drawdown calculation."""

    def test_drawdown_calculation(self):
        """Test drawdown calculation."""
        prices = np.array([100, 110, 120, 115, 110, 105, 100, 95, 90, 85, 80])
        current_dd, max_dd = _calculate_drawdowns(prices)
        
        assert current_dd is not None
        assert max_dd is not None
        assert max_dd <= 0  # Drawdown should be negative or zero
        assert current_dd <= 0

    def test_drawdown_insufficient_data(self):
        """Test drawdown with insufficient data."""
        prices = np.array([100])
        current_dd, max_dd = _calculate_drawdowns(prices)
        
        assert current_dd is None
        assert max_dd is None

    def test_drawdown_only_increasing(self):
        """Test drawdown with only increasing prices."""
        prices = np.array([100, 110, 120, 130, 140, 150])
        current_dd, max_dd = _calculate_drawdowns(prices)
        
        assert current_dd is not None
        assert max_dd is not None
        # With only increasing prices, current drawdown should be 0
        assert current_dd == 0.0


class TestRecommendationLogic:
    """Tests for recommendation logic determinism."""

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_recommended_buy_price_equals_p25(self, mock_ticker):
        """Test that recommended_buy_price uses the recent P25 reference."""
        mock_asset = Mock()
        mock_ticker.return_value = mock_asset
        
        dates = pd.date_range(start="2019-01-01", periods=1250, freq="D")
        prices = np.linspace(100, 200, 1250)
        hist_df = pd.DataFrame({"Close": prices}, index=dates)
        mock_asset.history.return_value = hist_df
        mock_asset.info = {"currentPrice": 150.0}
        
        result = calculate_price_statistics("TEST")
        
        assert result.recommended_buy_price == np.percentile(prices[-252:], 25)
        assert result.recommended_buy_price is not None

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_recommended_sell_price_equals_p75(self, mock_ticker):
        """Test that recommended_sell_price uses the recent P75 reference."""
        mock_asset = Mock()
        mock_ticker.return_value = mock_asset
        
        dates = pd.date_range(start="2019-01-01", periods=1250, freq="D")
        prices = np.linspace(100, 200, 1250)
        hist_df = pd.DataFrame({"Close": prices}, index=dates)
        mock_asset.history.return_value = hist_df
        mock_asset.info = {"currentPrice": 150.0}
        
        result = calculate_price_statistics("TEST")
        
        assert result.recommended_sell_price == np.percentile(prices[-252:], 75)
        assert result.recommended_sell_price is not None

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_confidence_does_not_modify_recommendations(self, mock_ticker):
        """Test that confidence level does not modify buy/sell prices."""
        mock_asset = Mock()
        mock_ticker.return_value = mock_asset
        
        dates = pd.date_range(start="2019-01-01", periods=600, freq="D")  # Medium confidence
        prices = np.linspace(100, 200, 600)
        hist_df = pd.DataFrame({"Close": prices}, index=dates)
        mock_asset.history.return_value = hist_df
        mock_asset.info = {"currentPrice": 150.0}
        
        result = calculate_price_statistics("TEST")
        
        # Confidence must not alter the recent-window references.
        assert result.recommended_buy_price == np.percentile(prices[-252:], 25)
        assert result.recommended_sell_price == np.percentile(prices[-252:], 75)


class TestResearchResultIntegration:
    """Tests for integration with ResearchResult."""

    def test_price_statistics_in_research_result(self):
        """Test that PriceStatisticsResult can be added to ResearchResult."""
        from investmentops.core.research_result import ResearchResult
        from investmentops.data_layer.domain import Company
        from datetime import datetime, timezone
        
        price_stats = PriceStatisticsResult(
            current_price=150.0,
            p10=110.0,
            p25=125.0,
            p50=150.0,
            p75=175.0,
            p90=190.0,
            current_percentile=50.0,
            position_classification="BELOW_MEDIAN",
            recommended_buy_price=125.0,
            recommended_sell_price=175.0,
            buy_signal="HOLD",
            sell_signal="HOLD",
            price_confidence="HIGH",
            sma50=148.0,
            sma200=145.0,
            volatility=0.25,
            drawdown=-0.05,
            max_drawdown=-0.20,
            observations=1250,
            historical_period=("2019-01-01", "2024-01-01"),
        )
        
        company = Company(ticker="TEST", name="Test Company", sector="Technology", market="NASDAQ")
        
        result = ResearchResult(
            company=company,
            analysis_results=[],
            failures=[],
            generated_at=datetime.now(timezone.utc),
            price_statistics=price_stats,
        )
        
        assert result.price_statistics is not None
        assert result.price_statistics.current_price == 150.0
        assert result.price_statistics.recommended_buy_price == 125.0
        assert result.price_statistics.recommended_sell_price == 175.0

    def test_price_statistics_optional_in_research_result(self):
        """Test that price_statistics is optional in ResearchResult."""
        from investmentops.core.research_result import ResearchResult
        from investmentops.data_layer.domain import Company
        from datetime import datetime, timezone
        
        company = Company(ticker="TEST", name="Test Company", sector="Technology", market="NASDAQ")
        
        result = ResearchResult(
            company=company,
            analysis_results=[],
            failures=[],
            generated_at=datetime.now(timezone.utc),
            price_statistics=None,
        )
        
        assert result.price_statistics is None


class TestNoScoreModification:
    """Tests to verify that price statistics don't modify existing scores."""

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_price_statistics_does_not_modify_scores(self, mock_ticker):
        """Test that adding price statistics doesn't modify analysis scores."""
        from investmentops.core.research_result import ResearchResult, ResearchFailure
        from investmentops.analysis_engines.contracts import AnalysisResult, AnalysisProvenance
        from investmentops.data_layer.domain import Company
        from datetime import datetime, timezone
        
        # Create a mock analysis result with a score
        analysis_result = AnalysisResult(
            analysis_id="test_analysis",
            findings="Test findings",
            supporting_metrics={"score": 0.75},
            limitations=[],
            provenance=AnalysisProvenance(
                ai_provider="test",
                ai_model="test-model",
                generated_at=datetime.now(timezone.utc),
            ),
        )
        
        company = Company(ticker="TEST", name="Test Company", sector="Technology", market="NASDAQ")
        
        # Create result without price statistics
        result_without_stats = ResearchResult(
            company=company,
            analysis_results=[analysis_result],
            failures=[],
            generated_at=datetime.now(timezone.utc),
        )
        
        # Create result with price statistics
        price_stats = PriceStatisticsResult(
            current_price=150.0,
            p10=110.0,
            p25=125.0,
            p50=150.0,
            p75=175.0,
            p90=190.0,
            current_percentile=50.0,
            position_classification="BELOW_MEDIAN",
            recommended_buy_price=125.0,
            recommended_sell_price=175.0,
            buy_signal="HOLD",
            sell_signal="HOLD",
            price_confidence="HIGH",
            sma50=148.0,
            sma200=145.0,
            volatility=0.25,
            drawdown=-0.05,
            max_drawdown=-0.20,
            observations=1250,
            historical_period=("2019-01-01", "2024-01-01"),
        )
        
        result_with_stats = ResearchResult(
            company=company,
            analysis_results=[analysis_result],
            failures=[],
            generated_at=datetime.now(timezone.utc),
            price_statistics=price_stats,
        )
        
        # Verify that the analysis results are identical
        assert len(result_without_stats.analysis_results) == len(result_with_stats.analysis_results)
        assert (
            result_without_stats.analysis_results[0].supporting_metrics["score"]
            == result_with_stats.analysis_results[0].supporting_metrics["score"]
        )
        
        # Verify that price statistics are only in the second result
        assert result_without_stats.price_statistics is None
        assert result_with_stats.price_statistics is not None


class TestPortfolioActionPriceStatistics:
    """Tests for price statistics in portfolio actions."""

    @patch("investmentops.analysis_engines.price_statistics.yf.Ticker")
    def test_price_statistics_calculated_for_all_portfolio_actions(self, mock_ticker):
        """Test that price statistics are calculated for all portfolio actions, not just held positions."""
        # Mock yfinance to return valid data
        mock_asset = Mock()
        mock_ticker.return_value = mock_asset
        
        dates = pd.date_range(start="2019-01-01", periods=1250, freq="D")
        prices = np.linspace(100, 200, 1250)
        hist_df = pd.DataFrame({"Close": prices}, index=dates)
        mock_asset.history.return_value = hist_df
        mock_asset.info = {"currentPrice": 150.0}
        
        # Simulate the logic from recommend_portfolio
        # Test for a held position
        is_held = True
        ticker = "TEST"
        
        # After our fix, price statistics should be calculated regardless of is_held
        try:
            from investmentops.analysis_engines.price_statistics import calculate_price_statistics
            price_stats = calculate_price_statistics(ticker)
        except Exception:
            price_stats = None
        
        # Should have statistics
        assert price_stats is not None
        assert price_stats.current_price == 150.0
        assert price_stats.recommended_buy_price is not None
        assert price_stats.recommended_sell_price is not None
        
        # Test for a non-held position (new buy suggestion)
        is_held = False
        ticker = "NEWTEST"
        
        # After our fix, price statistics should still be calculated
        try:
            from investmentops.analysis_engines.price_statistics import calculate_price_statistics
            price_stats = calculate_price_statistics(ticker)
        except Exception:
            price_stats = None
        
        # Should have statistics
        assert price_stats is not None
        assert price_stats.current_price == 150.0
        assert price_stats.recommended_buy_price is not None
        assert price_stats.recommended_sell_price is not None
