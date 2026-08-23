"""Tests para verificar que las métricas técnicas de earnings-screener se envían en el payload."""

from investmentops.earnings_screener import EarningsOpportunityCandidate


def test_earnings_candidate_has_technical_metrics():
    """Test que EarningsOpportunityCandidate tiene todas las métricas técnicas."""
    candidate = EarningsOpportunityCandidate(
        ticker="AAPL",
        company_name="Apple Inc.",
        earnings_date=None,
        days_to_earnings=None,
        score=60.0,
        classification="MODERATE",
        eps_beat_rate=70.0,
        revenue_beat_rate=65.0,
        avg_eps_surprise=0.05,
        avg_revenue_surprise=0.03,
        avg_next_day_return=0.02,
        positive_next_day_rate=60.0,
        revenue_growth=0.10,
        eps_growth=0.15,
        momentum=0.05,
        volatility=0.25,
        sector="Technology",
        market_cap=2500000000000,
        # Métricas técnicas
        rsi_14=50.0,
        rsi_signal="neutral",
        ema_9=145.0,
        ema_21=140.0,
        ema_signal="bullish",
        bollinger_upper=160.0,
        bollinger_lower=130.0,
        bollinger_position="between",
        rvol=2.5,
        rvol_signal="high",
        bid_ask_ratio=1.3,
        order_flow_signal="buy",
        current_price=150.0,
        short_interest=0.08,
        short_interest_signal="normal",
        days_to_cover=4.0,
        put_call_ratio=0.9,
        put_call_signal="neutral",
        implied_volatility=0.30,
        iv_signal="normal",
        sector_etf_correlation=0.75,
        sector_etf_ticker="XLK",
        sector_etf_momentum=0.05,
        news_sentiment_score=0.2,
        news_sentiment_label="positive",
        recent_news_count=5,
    )

    # Verificar métricas técnicas
    technical_metrics = [
        "rsi_14",
        "rsi_signal",
        "ema_9",
        "ema_21",
        "ema_signal",
        "bollinger_upper",
        "bollinger_lower",
        "bollinger_position",
        "rvol",
        "rvol_signal",
        "bid_ask_ratio",
        "order_flow_signal",
        "current_price",
        "short_interest",
        "short_interest_signal",
        "days_to_cover",
        "put_call_ratio",
        "put_call_signal",
        "implied_volatility",
        "iv_signal",
        "sector_etf_correlation",
        "sector_etf_ticker",
        "sector_etf_momentum",
        "news_sentiment_score",
        "news_sentiment_label",
        "recent_news_count",
    ]

    for metric in technical_metrics:
        assert hasattr(candidate, metric), f"Missing metric: {metric}"
        value = getattr(candidate, metric)
        assert value is not None, f"Metric {metric} is None"


def test_earnings_candidate_has_exit_price():
    """Test que EarningsOpportunityCandidate tiene precios de entrada y salida."""
    candidate = EarningsOpportunityCandidate(
        ticker="AAPL",
        company_name="Apple Inc.",
        earnings_date=None,
        days_to_earnings=None,
        score=60.0,
        classification="MODERATE",
        eps_beat_rate=70.0,
        revenue_beat_rate=65.0,
        avg_eps_surprise=0.05,
        avg_revenue_surprise=0.03,
        avg_next_day_return=0.02,
        positive_next_day_rate=60.0,
        revenue_growth=0.10,
        eps_growth=0.15,
        momentum=0.05,
        volatility=0.25,
        sector="Technology",
        market_cap=2500000000000,
        current_price=150.0,
        suggested_exit_price=165.0,  # Precio de salida
        suggested_entry_price=148.0,  # Precio de entrada
    )

    # Verificar que tiene precios de entrada y salida
    assert candidate.suggested_exit_price == 165.0
    assert candidate.suggested_entry_price == 148.0


def test_earnings_candidate_has_explicit_stop_loss():
    candidate = EarningsOpportunityCandidate(
        ticker="AAPL",
        company_name="Apple Inc.",
        earnings_date=None,
        days_to_earnings=None,
        score=60.0,
        classification="MODERATE",
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_eps_surprise=None,
        avg_revenue_surprise=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=0.05,
        volatility=0.20,
        suggested_entry_price=100.0,
        suggested_exit_price=110.0,
        suggested_stop_loss=95.0,
    )

    assert candidate.suggested_stop_loss == 95.0
    assert candidate.suggested_stop_loss < candidate.suggested_entry_price
