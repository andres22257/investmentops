"""Verifica que el payload de IA de earnings-screener no reincorpore la
estrategia antigua de beats de earnings y que conserve solo evidencia actual."""

from investmentops.data_layer.portfolio import PortfolioPosition, PortfolioProfile
from investmentops.earnings_screener import (
    EarningsOpportunityCandidate,
    build_earnings_ai_payload,
    render_earnings_screener_detail,
)

_LEGACY_KEYS = (
    "eps_beat_rate",
    "revenue_beat_rate",
    "avg_eps_surprise",
    "avg_revenue_surprise",
    "median_eps_surprise",
    "median_revenue_surprise",
    "num_eps_beats",
    "num_eps_misses",
    "num_revenue_beats",
    "num_revenue_misses",
    "avg_next_day_return",
    "median_next_day_return",
    "best_next_day_return",
    "worst_next_day_return",
    "next_day_return_std",
    "positive_next_day_rate",
    "earnings_reaction_volatility",
    "avg_2day_return",
    "avg_3day_return",
    "avg_5day_return",
    "beat_probability",
    "expectation_difficulty",
    "surprise_to_reaction_correlation",
    "num_earnings_observations",
    "eps_beat_streak_4",
    "eps_trend_4",
    "revenue_trend_8",
    "days_to_earnings",
)


def _candidate() -> EarningsOpportunityCandidate:
    return EarningsOpportunityCandidate(
        ticker="AAPL",
        company_name="Apple Inc.",
        earnings_date=None,
        days_to_earnings=5,
        score=72.0,
        classification="OPPORTUNITY",
        eps_beat_rate=80.0,
        revenue_beat_rate=75.0,
        avg_eps_surprise=0.05,
        avg_revenue_surprise=0.03,
        avg_next_day_return=0.02,
        positive_next_day_rate=60.0,
        revenue_growth=0.10,
        eps_growth=0.15,
        momentum=0.08,
        volatility=0.25,
        sector="Technology",
        market_cap=2500000000000,
        suggested_exit_price=160.0,
        suggested_entry_price=148.0,
        suggested_stop_loss=140.0,
        beat_probability=0.7,
        expectation_difficulty="MODERATE",
        num_earnings_observations=8,
        rsi_14=55.0,
        rsi_signal="neutral",
        ema_9=145.0,
        ema_21=140.0,
        ema_signal="bullish",
        bollinger_position="between",
        rvol=2.5,
        rvol_signal="high",
        bid_ask_ratio=1.2,
        order_flow_signal="buy",
        current_price=150.0,
        news_sentiment_score=0.3,
        news_sentiment_label="positive",
        recent_news_count=3,
        recent_news_items=[{"title": "Apple beats expectations"}],
    )


def _portfolio() -> PortfolioProfile:
    return PortfolioProfile(
        cash=10_000.0,
        risk_profile="aggressive",
        positions=(PortfolioPosition(ticker="MSFT", shares=2.0, average_cost=300.0),),
    )


def test_payload_excludes_legacy_earnings_metrics():
    portfolio = _portfolio()
    holdings = {pos.ticker: pos for pos in portfolio.positions}
    payload = build_earnings_ai_payload([_candidate()], portfolio, holdings)

    opportunity = payload["opportunities"][0]
    for key in _LEGACY_KEYS:
        assert key not in opportunity, f"Legacy metric {key} leaked into AI payload"

    # Evidencia actual sí debe estar presente
    assert opportunity["rsi_14"] == 55.0
    assert opportunity["momentum"] == 0.08
    assert opportunity["news_sentiment"] == "positive"


def test_payload_includes_current_trading_evidence():
    portfolio = _portfolio()
    holdings = {pos.ticker: pos for pos in portfolio.positions}
    payload = build_earnings_ai_payload([_candidate()], portfolio, holdings)

    opportunity = payload["opportunities"][0]
    for key in (
        "rsi_14",
        "ema_signal",
        "rvol_signal",
        "order_flow_signal",
        "current_price",
        "momentum",
        "news_sentiment",
        "short_interest_signal",
    ):
        assert key in opportunity, f"Missing current metric {key}"


def test_detail_does_not_show_eps_beat_rate():
    detail = render_earnings_screener_detail(_candidate())
    assert "EPS beat rate" not in detail
    assert "Average next-day return" not in detail
    assert "RSI(14)" in detail
    assert "News sentiment" in detail
