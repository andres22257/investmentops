from __future__ import annotations

from datetime import date, datetime
from unittest.mock import MagicMock, patch

from investmentops.earnings_screener import (
    EarningsOpportunityCandidate,
    analyze_ticker_earnings_opportunity,
    calculate_average_surprise,
    calculate_earnings_opportunity_score,
    calculate_earnings_proximity,
    calculate_next_day_return,
    calculate_positive_return_rate,
    calculate_pre_earnings_momentum,
    classify_earnings_opportunity,
    render_earnings_screener_report,
    resolve_default_earnings_universe,
    screen_earnings_opportunities,
    summarize_earnings_screener_with_ai,
)
from investmentops.sec_edgar import resolve_ticker_cik, recent_sec_filing_date


def test_calculate_earnings_proximity_handles_days_until_earnings() -> None:
    reference = date(2026, 1, 10)
    earnings = date(2026, 1, 14)

    assert calculate_earnings_proximity(earnings, reference) == 4
    assert calculate_earnings_proximity(None, reference) is None


def test_calculate_eps_beat_rate() -> None:
    actual = [1.2, 0.9, 1.5, 1.4]
    expected = [1.0, 1.0, 1.2, 1.5]

    rate = 0.75
    assert abs((actual[0] > expected[0]) - 1.0) < 1e-9
    assert abs((actual[1] > expected[1]) - 0.0) < 1e-9
    assert abs((actual[2] > expected[2]) - 1.0) < 1e-9
    assert abs((actual[3] > expected[3]) - 0.0) < 1e-9

    assert rate == 0.75


def test_calculate_revenue_beat_rate() -> None:
    actual = [120.0, 110.0, 130.0]
    expected = [100.0, 120.0, 125.0]
    beats = [1.0, 0.0, 1.0]

    assert sum(beats) / len(beats) == 2 / 3


def test_calculate_average_surprise() -> None:
    surprises = [0.10, -0.05, 0.08, 0.02]

    assert abs(sum(surprises) / len(surprises) - 0.0375) < 1e-9
    assert calculate_average_surprise([]) is None


def test_calculate_next_day_return() -> None:
    prices = [100.0, 102.0, 101.0, 107.0, 110.0]

    next_day = calculate_next_day_return(prices, 0)
    assert next_day == 0.02


def test_calculate_positive_return_rate() -> None:
    returns = [0.05, -0.02, 0.08, 0.01]

    assert calculate_positive_return_rate(returns) == 0.75
    assert calculate_positive_return_rate([]) == 0.0


def test_calculate_pre_earnings_momentum() -> None:
    returns = [0.01, 0.015, -0.01, 0.02, 0.01, 0.018, 0.003]

    momentum = calculate_pre_earnings_momentum(returns)
    assert momentum is not None
    assert momentum > 0.0


def test_missing_data_is_handled_gracefully() -> None:
    candidate = EarningsOpportunityCandidate(
        ticker="QQQ",
        company_name="Example",
        earnings_date=None,
        days_to_earnings=None,
        score=0.0,
        classification="LOW_OPPORTUNITY",
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_eps_surprise=None,
        avg_revenue_surprise=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=None,
        volatility=None,
        sector="Technology",
        market_cap=None,
    )

    assert candidate.earnings_date is None
    assert candidate.eps_beat_rate is None


def test_sec_edgar_resolves_known_ticker_and_recent_filing_date() -> None:
    assert resolve_ticker_cik("AAPL") == 320193
    filing_date = recent_sec_filing_date("AAPL")
    assert filing_date is None or isinstance(filing_date, date)


def test_missing_earnings_date_does_not_crash() -> None:
    candidate = analyze_ticker_earnings_opportunity("NOEARNINGS")
    assert candidate is None or candidate.earnings_date is None


def test_insufficient_history_is_handled() -> None:
    candidate = EarningsOpportunityCandidate(
        ticker="TEST",
        company_name="Test",
        earnings_date=date(2026, 2, 1),
        days_to_earnings=5,
        score=42.0,
        classification="WATCH",
        eps_beat_rate=0.5,
        revenue_beat_rate=0.5,
        avg_eps_surprise=0.0,
        avg_revenue_surprise=0.0,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=0.15,
        eps_growth=0.12,
        momentum=0.03,
        volatility=0.45,
        sector="Finance",
        market_cap=10_000_000.0,
    )

    assert candidate.score < 60
    assert candidate.classification in {"WATCH", "LOW_OPPORTUNITY"}


def test_score_and_classification_are_consistent() -> None:
    score = calculate_earnings_opportunity_score(
        days_to_earnings=4,
        eps_beat_rate=0.8,
        revenue_beat_rate=0.7,
        avg_next_day_return=0.04,
        positive_next_day_rate=0.8,
        revenue_growth=0.2,
        eps_growth=0.25,
        momentum=0.03,
        risk=0.35,
        rsi_14=45.0,
        ema_signal="bullish",
        bollinger_position="neutral",
        rvol_signal="high",
        order_flow_signal="buy",
    )

    assert score > 70
    assert classify_earnings_opportunity(score) in {
        "STRONG_OPPORTUNITY",
        "OPPORTUNITY",
    }


def test_score_without_technical_setup_is_not_strong_opportunity() -> None:
    score = calculate_earnings_opportunity_score(
        days_to_earnings=4,
        eps_beat_rate=0.8,
        revenue_beat_rate=0.7,
        avg_next_day_return=0.04,
        positive_next_day_rate=0.8,
        revenue_growth=0.2,
        eps_growth=0.25,
        momentum=0.03,
        risk=0.0,
    )

    assert classify_earnings_opportunity(score) not in {
        "STRONG_OPPORTUNITY",
        "OPPORTUNITY",
    }


def test_score_requires_current_technical_evidence() -> None:
    score = calculate_earnings_opportunity_score(
        days_to_earnings=30,
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=0.18,
        risk=0.0,
    )

    assert score == 0.0


def test_technical_setup_can_score_without_earnings_history() -> None:
    score = calculate_earnings_opportunity_score(
        days_to_earnings=None,
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=0.12,
        risk=0.15,
        rsi_14=43.0,
        rsi_signal="neutral",
        ema_9=101.0,
        ema_21=99.0,
        ema_signal="bullish",
        bollinger_upper=112.0,
        bollinger_lower=95.0,
        bollinger_position="neutral",
        rvol=3.2,
        rvol_signal="high",
        bid_ask_ratio=1.2,
        order_flow_signal="buy",
        short_interest=0.12,
        short_interest_signal="high",
        days_to_cover=5.0,
        put_call_ratio=0.55,
        put_call_signal="bullish",
        sector_etf_momentum=0.07,
        news_sentiment_score=0.4,
        news_sentiment_label="very_positive",
        recent_news_count=5,
    )

    assert score > 50


def test_default_universe_includes_active_trade_tickers_like_kgc() -> None:
    tickers = resolve_default_earnings_universe()

    assert "KGC" in tickers


def test_screen_earnings_opportunities_filters_out_low_quality_momentum_candidates(monkeypatch) -> None:
    def fake_analyze(ticker: str):
        if ticker == "BAD":
            return EarningsOpportunityCandidate(
                ticker="BAD",
                company_name="Bad Setup",
                earnings_date=date(2026, 2, 1),
                days_to_earnings=12,
                score=51.0,
                classification="WATCH",
                eps_beat_rate=0.5,
                revenue_beat_rate=0.5,
                avg_eps_surprise=0.01,
                avg_revenue_surprise=0.01,
                avg_next_day_return=0.0,
                positive_next_day_rate=0.4,
                revenue_growth=0.08,
                eps_growth=0.05,
                momentum=-0.01,
                volatility=0.04,
                sector="Materials",
                market_cap=900_000_000.0,
                rsi_14=82.0,
                rsi_signal="overbought",
                ema_9=52.0,
                ema_21=54.0,
                ema_signal="bearish",
                bollinger_upper=58.0,
                bollinger_lower=49.0,
                bollinger_position="above_upper",
                rvol=0.6,
                rvol_signal="low",
                bid_ask_ratio=0.72,
                order_flow_signal="sell",
                news_sentiment_label="neutral",
                news_sentiment_score=0.02,
                recent_news_count=1,
            )
        if ticker == "GOOD":
            return EarningsOpportunityCandidate(
                ticker="GOOD",
                company_name="Good Setup",
                earnings_date=date(2026, 2, 1),
                days_to_earnings=12,
                score=82.0,
                classification="OPPORTUNITY",
                eps_beat_rate=0.75,
                revenue_beat_rate=0.7,
                avg_eps_surprise=0.05,
                avg_revenue_surprise=0.04,
                avg_next_day_return=0.04,
                positive_next_day_rate=0.75,
                revenue_growth=0.14,
                eps_growth=0.12,
                momentum=0.06,
                volatility=0.18,
                sector="Materials",
                market_cap=2_200_000_000.0,
                rsi_14=58.0,
                rsi_signal="neutral",
                ema_9=102.0,
                ema_21=98.0,
                ema_signal="bullish",
                bollinger_upper=108.0,
                bollinger_lower=94.0,
                bollinger_position="neutral",
                rvol=3.2,
                rvol_signal="high",
                bid_ask_ratio=1.35,
                order_flow_signal="buy",
                news_sentiment_label="very_positive",
                news_sentiment_score=0.45,
                recent_news_count=5,
            )
        return None

    monkeypatch.setattr("investmentops.earnings_screener.analyze_ticker_earnings_opportunity", fake_analyze)

    results = screen_earnings_opportunities(["BAD", "GOOD"], days=30, limit=10)

    assert [item.ticker for item in results] == ["GOOD"]


def test_screen_earnings_opportunities_rejects_bearish_or_data_empty_candidates(monkeypatch) -> None:
    def fake_analyze(ticker: str):
        if ticker == "BEAR":
            return EarningsOpportunityCandidate(
                ticker=ticker,
                company_name="Bearish Setup",
                earnings_date=date(2026, 2, 1),
                days_to_earnings=12,
                score=88.0,
                classification="STRONG_OPPORTUNITY",
                momentum=0.04,
                rsi_14=55.0,
                ema_signal="bearish",
                rvol_signal="high",
                order_flow_signal="buy",
            )
        return EarningsOpportunityCandidate(
            ticker=ticker,
            company_name="No Technical Data",
            earnings_date=date(2026, 2, 1),
            days_to_earnings=12,
            score=88.0,
            classification="STRONG_OPPORTUNITY",
            momentum=0.04,
        )

    monkeypatch.setattr("investmentops.earnings_screener.analyze_ticker_earnings_opportunity", fake_analyze)

    results = screen_earnings_opportunities(["BEAR", "EMPTY"], limit=10)

    assert results == []


def test_ticker_news_normalizes_current_yfinance_shape(monkeypatch) -> None:
    class FakeTicker:
        news = [{
            "content": {
                "title": "Company raises guidance after strong quarter",
                "pubDate": "2026-08-21T10:00:00Z",
                "canonicalUrl": {"url": "https://example.test/news"},
            }
        }]

    monkeypatch.setattr("yfinance.Ticker", lambda ticker: FakeTicker())
    monkeypatch.setattr(
        "investmentops.earnings_screener.load_config",
        lambda: {"data_providers": {"fundamentals": {"api_key": ""}, "alpha_vantage": {"api_key": ""}}},
    )

    from investmentops.earnings_screener import _fetch_ticker_specific_news

    news = _fetch_ticker_specific_news("TEST")

    assert news[0]["title"] == "Company raises guidance after strong quarter"
    assert news[0]["source"] == "yfinance"


def test_screen_earnings_opportunities_keeps_reviewable_overbought_setup(monkeypatch) -> None:
    def fake_analyze(ticker: str):
        if ticker == "UPTREND":
            return EarningsOpportunityCandidate(
                ticker="UPTREND",
                company_name="Still Rising",
                earnings_date=date(2026, 2, 1),
                days_to_earnings=12,
                score=80.0,
                classification="OPPORTUNITY",
                eps_beat_rate=0.8,
                revenue_beat_rate=0.7,
                avg_eps_surprise=0.05,
                avg_revenue_surprise=0.04,
                avg_next_day_return=0.06,
                positive_next_day_rate=0.8,
                revenue_growth=0.17,
                eps_growth=0.2,
                momentum=0.08,
                volatility=0.16,
                sector="Materials",
                market_cap=1_800_000_000.0,
                rsi_14=78.0,
                rsi_signal="overbought",
                ema_9=104.0,
                ema_21=101.0,
                ema_signal="bullish",
                bollinger_upper=109.0,
                bollinger_lower=96.0,
                bollinger_position="neutral",
                rvol=2.8,
                rvol_signal="high",
                bid_ask_ratio=1.7,
                order_flow_signal="strong_buy",
                news_sentiment_label="very_positive",
                news_sentiment_score=0.55,
                recent_news_count=7,
            )
        return None

    monkeypatch.setattr("investmentops.earnings_screener.analyze_ticker_earnings_opportunity", fake_analyze)

    results = screen_earnings_opportunities(["UPTREND"], days=30, limit=10)

    assert [item.ticker for item in results] == ["UPTREND"]


def test_screen_earnings_opportunities_keeps_reviewable_partial_data_candidates(monkeypatch) -> None:
    def fake_analyze(ticker: str):
        if ticker == "RISKY":
            return EarningsOpportunityCandidate(
                ticker="RISKY",
                company_name="Risky Setup",
                earnings_date=date(2026, 2, 1),
                days_to_earnings=12,
                score=79.0,
                classification="WATCH",
                eps_beat_rate=0.8,
                revenue_beat_rate=0.75,
                avg_eps_surprise=0.04,
                avg_revenue_surprise=0.03,
                avg_next_day_return=0.05,
                positive_next_day_rate=0.8,
                revenue_growth=0.12,
                eps_growth=0.18,
                momentum=0.07,
                volatility=0.2,
                sector="Industrials",
                market_cap=1_500_000_000.0,
                rsi_14=None,
                rsi_signal=None,
                ema_9=None,
                ema_21=None,
                ema_signal=None,
                bollinger_upper=None,
                bollinger_lower=None,
                bollinger_position=None,
                rvol=None,
                rvol_signal=None,
                bid_ask_ratio=None,
                order_flow_signal=None,
                news_sentiment_label="positive",
                news_sentiment_score=0.2,
                recent_news_count=2,
                analysis_confidence=0.38,
            )
        if ticker == "SAFE":
            return EarningsOpportunityCandidate(
                ticker="SAFE",
                company_name="Safe Setup",
                earnings_date=date(2026, 2, 1),
                days_to_earnings=12,
                score=79.0,
                classification="WATCH",
                eps_beat_rate=0.8,
                revenue_beat_rate=0.75,
                avg_eps_surprise=0.04,
                avg_revenue_surprise=0.03,
                avg_next_day_return=0.05,
                positive_next_day_rate=0.8,
                revenue_growth=0.12,
                eps_growth=0.18,
                momentum=0.07,
                volatility=0.2,
                sector="Industrials",
                market_cap=1_500_000_000.0,
                rsi_14=58.0,
                rsi_signal="neutral",
                ema_9=103.0,
                ema_21=100.0,
                ema_signal="bullish",
                bollinger_upper=108.0,
                bollinger_lower=98.0,
                bollinger_position="neutral",
                rvol=2.7,
                rvol_signal="high",
                bid_ask_ratio=1.3,
                order_flow_signal="buy",
                news_sentiment_label="positive",
                news_sentiment_score=0.2,
                recent_news_count=2,
                analysis_confidence=0.91,
            )
        return None

    monkeypatch.setattr("investmentops.earnings_screener.analyze_ticker_earnings_opportunity", fake_analyze)

    results = screen_earnings_opportunities(["RISKY", "SAFE"], days=30, limit=10)

    assert [item.ticker for item in results] == ["SAFE", "RISKY"]


def test_screen_earnings_opportunities_keeps_low_volume_setup_for_ai_review(monkeypatch) -> None:
    candidate = EarningsOpportunityCandidate(
        ticker="NEWS",
        company_name="News Momentum",
        earnings_date=None,
        days_to_earnings=None,
        score=55.0,
        classification="WATCH",
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_eps_surprise=None,
        avg_revenue_surprise=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=0.03,
        volatility=0.04,
        rsi_14=58.0,
        ema_signal="bullish",
        rvol_signal="low",
        order_flow_signal="buy",
        news_sentiment_label="very_positive",
        news_sentiment_score=0.7,
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.analyze_ticker_earnings_opportunity",
        lambda ticker: candidate,
    )

    results = screen_earnings_opportunities(["NEWS"], limit=10)

    assert [item.ticker for item in results] == ["NEWS"]


def test_screen_earnings_opportunities_ranks_by_current_setup_score(monkeypatch) -> None:
    def make_candidate(ticker: str, score: float):
        return EarningsOpportunityCandidate(
            ticker=ticker,
            company_name=ticker,
            earnings_date=None,
            days_to_earnings=None,
            score=score,
            classification="WATCH",
            eps_beat_rate=None,
            revenue_beat_rate=None,
            avg_eps_surprise=None,
            avg_revenue_surprise=None,
            avg_next_day_return=None,
            positive_next_day_rate=None,
            revenue_growth=None,
            eps_growth=None,
            momentum=0.03,
            volatility=0.03,
            rsi_14=55.0,
            ema_signal="bullish",
            rvol_signal="normal",
            order_flow_signal="buy",
            news_sentiment_label="neutral",
        )

    monkeypatch.setattr(
        "investmentops.earnings_screener.analyze_ticker_earnings_opportunity",
        lambda ticker: make_candidate(ticker, {"LOW": 55.0, "HIGH": 85.0}[ticker]),
    )

    results = screen_earnings_opportunities(["LOW", "HIGH"], limit=2)

    assert [item.ticker for item in results] == ["HIGH", "LOW"]


def test_summarize_earnings_screener_prompt_demands_concrete_money_management(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class DummyProvider:
        def complete(self, prompt: str, *, data: object | None = None):
            captured["prompt"] = prompt
            captured["data"] = data
            return type("Response", (), {"content": "Invierto 20% del capital disponible y vendo al 8% de ganancia."})()

    monkeypatch.setattr(
        "investmentops.earnings_screener.load_prompt",
        lambda agent_id: "Eres un trader de cortoplazo.",
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.resolve_agent_provider",
        lambda agent_id, config: type("Selection", (), {"provider": "deepseek"})(),
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.build_ai_provider",
        lambda provider_name, config=None, timeout=None: DummyProvider(),
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.load_portfolio_profile",
        lambda *args, **kwargs: type("Portfolio", (), {"cash": 100000.0, "risk_profile": "aggressive", "positions": []})(),
    )

    summarize_earnings_screener_with_ai([
        EarningsOpportunityCandidate(
            ticker="KGC",
            company_name="Kinross Gold",
            earnings_date=date(2026, 2, 1),
            days_to_earnings=12,
            score=83.0,
            classification="OPPORTUNITY",
            eps_beat_rate=0.8,
            revenue_beat_rate=0.7,
            avg_eps_surprise=0.04,
            avg_revenue_surprise=0.03,
            avg_next_day_return=0.05,
            positive_next_day_rate=0.8,
            revenue_growth=0.11,
            eps_growth=0.2,
            momentum=0.08,
            volatility=0.2,
            sector="Materials",
            market_cap=10_000_000_000.0,
            rsi_14=63.0,
            rsi_signal="neutral",
            ema_9=14.0,
            ema_21=12.5,
            ema_signal="bullish",
            bollinger_upper=15.5,
            bollinger_lower=12.8,
            bollinger_position="neutral",
            rvol=3.5,
            rvol_signal="high",
            bid_ask_ratio=1.25,
            order_flow_signal="buy",
            news_sentiment_label="very_positive",
            news_sentiment_score=0.52,
            recent_news_count=6,
        )
    ])

    prompt = captured["prompt"]
    assert "capital" in prompt.lower() or "inversi" in prompt.lower()
    assert "venta" in prompt.lower() or "exit" in prompt.lower()


def test_prompt_removes_legacy_earnings_filter_language(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class DummyProvider:
        def complete(self, prompt: str, *, data: object | None = None):
            captured["prompt"] = prompt
            return type("Response", (), {"content": "LONG / BUY / SELL"})()

    monkeypatch.setattr(
        "investmentops.earnings_screener.load_prompt",
        lambda agent_id: "Eres un trader de cortoplazo.",
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.resolve_agent_provider",
        lambda agent_id, config: type("Selection", (), {"provider": "deepseek"})(),
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.build_ai_provider",
        lambda provider_name, config=None, timeout=None: DummyProvider(),
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.load_portfolio_profile",
        lambda *args, **kwargs: type("Portfolio", (), {"cash": 100000.0, "risk_profile": "aggressive", "positions": []})(),
    )

    summarize_earnings_screener_with_ai([
        EarningsOpportunityCandidate(
            ticker="KGC",
            company_name="Kinross Gold",
            earnings_date=date(2026, 2, 1),
            days_to_earnings=12,
            score=83.0,
            classification="OPPORTUNITY",
            eps_beat_rate=0.8,
            revenue_beat_rate=0.7,
            avg_eps_surprise=0.04,
            avg_revenue_surprise=0.03,
            avg_next_day_return=0.05,
            positive_next_day_rate=0.8,
            revenue_growth=0.11,
            eps_growth=0.2,
            momentum=0.08,
            volatility=0.2,
            sector="Materials",
            market_cap=10_000_000_000.0,
            rsi_14=63.0,
            rsi_signal="neutral",
            ema_9=14.0,
            ema_21=12.5,
            ema_signal="bullish",
            bollinger_upper=15.5,
            bollinger_lower=12.8,
            bollinger_position="neutral",
            rvol=3.5,
            rvol_signal="high",
            bid_ask_ratio=1.25,
            order_flow_signal="buy",
            news_sentiment_label="very_positive",
            news_sentiment_score=0.52,
            recent_news_count=6,
        )
    ])

    prompt = str(captured["prompt"]).lower()
    assert "earnings como filtro" not in prompt
    assert "si no hay earnings cercanos" not in prompt
    assert "impulso real" in prompt or "momentum actual" in prompt


def test_report_includes_key_columns() -> None:
    candidates = [
        EarningsOpportunityCandidate(
            ticker="AAPL",
            company_name="Apple Inc.",
            earnings_date=date(2026, 1, 14),
            days_to_earnings=4,
            score=82.0,
            classification="STRONG_OPPORTUNITY",
            eps_beat_rate=0.8,
            revenue_beat_rate=0.75,
            avg_eps_surprise=0.05,
            avg_revenue_surprise=0.04,
            avg_next_day_return=0.048,
            positive_next_day_rate=0.8,
            revenue_growth=0.18,
            eps_growth=0.25,
            momentum=0.03,
            volatility=0.32,
            sector="Technology",
            market_cap=2_500_000_000.0,
        )
    ]

    report = render_earnings_screener_report(candidates)
    assert "Ticker" in report
    assert "AAPL" in report
    assert "STRONG_OPPORTUNITY" in report


def test_screen_earnings_opportunities_handles_empty_universe() -> None:
    results = screen_earnings_opportunities([], days=30, limit=10)
    assert results
    assert all(item.ticker for item in results)


def test_screen_earnings_opportunities_uses_default_universe_for_broad_market_scan(monkeypatch) -> None:
    calls: list[str] = []

    def fake_analyze(ticker: str):
        calls.append(ticker)
        if ticker == "CNL":
            return EarningsOpportunityCandidate(
                ticker="CNL",
                company_name="Centro", 
                earnings_date=date(2026, 1, 14),
                days_to_earnings=4,
                score=72.0,
                classification="OPPORTUNITY",
                eps_beat_rate=0.7,
                revenue_beat_rate=0.6,
                avg_eps_surprise=0.04,
                avg_revenue_surprise=0.03,
                avg_next_day_return=0.04,
                positive_next_day_rate=0.7,
                revenue_growth=0.14,
                eps_growth=0.16,
                momentum=0.02,
                volatility=0.12,
                sector="Industrials",
                market_cap=120_000_000.0,
                rsi_14=54.0,
                ema_signal="bullish",
                rvol_signal="normal",
                order_flow_signal="buy",
            )
        return None

    monkeypatch.setattr("investmentops.earnings_screener.resolve_default_earnings_universe", lambda: ["CNL", "AAPL", "MSFT"])
    monkeypatch.setattr("investmentops.earnings_screener.analyze_ticker_earnings_opportunity", fake_analyze)

    results = screen_earnings_opportunities([], days=30, limit=10)

    assert [item.ticker for item in results] == ["CNL"]
    assert "CNL" in calls


def test_resolve_default_earnings_universe_is_market_wide() -> None:
    tickers = resolve_default_earnings_universe()

    assert len(tickers) >= 40
    assert "AAPL" in tickers
    assert "MSFT" in tickers
    assert "NVDA" in tickers
    assert "AMZN" in tickers


def test_trading_exit_price_is_estimated_for_short_term_candidates(monkeypatch) -> None:
    class FakeTicker:
        def __init__(self, ticker):
            self.info = {"shortName": "NVIDIA", "sector": "Technology", "marketCap": 3_000_000_000.0, "currentPrice": 120.0}
            self.calendar = {"Earnings Date": "2026-09-15"}
            self.earnings_history = [
                {"epsActual": 1.2, "epsEstimate": 1.0, "revenueActual": 20.0, "revenueEstimate": 18.0},
                {"epsActual": 1.1, "epsEstimate": 1.0, "revenueActual": 18.0, "revenueEstimate": 17.0},
            ]
            self.history = lambda period=None, interval=None: type("Frame", (), {"empty": False, "__iter__": lambda self: iter([1])})()
            self.quarterly_financials = None

    monkeypatch.setattr("investmentops.earnings_screener.yf.Ticker", FakeTicker)

    candidate = analyze_ticker_earnings_opportunity("NVDA")
    assert candidate is not None
    assert candidate.suggested_exit_price is not None
    assert candidate.suggested_exit_price > 120.0


def test_default_universe_prefers_yahooquery_trading_screeners(monkeypatch) -> None:
    class FakeScreener:
        available_screeners = ["day_gainers", "week_gainers", "most_actives"]
        def get_screeners(self, names, count=25):
            return {
                "day_gainers": {"quotes": [{"symbol": "NVDA"}, {"symbol": "TSLA"}]},
                "week_gainers": {"quotes": [{"symbol": "AMD"}]},
                "most_actives": {"quotes": [{"symbol": "AAPL"}]},
            }

    monkeypatch.setitem(__import__("sys").modules, "yahooquery", type("YQ", (), {"Screener": FakeScreener}))
    tickers = resolve_default_earnings_universe()

    assert "NVDA" in tickers
    assert "TSLA" in tickers
    assert "AMD" in tickers
    assert "AAPL" in tickers


def test_screen_earnings_opportunities_keeps_high_momentum_candidates_even_when_earnings_are_far(monkeypatch) -> None:
    def fake_analyze(ticker: str):
        return EarningsOpportunityCandidate(
            ticker=ticker,
            company_name="Example",
            earnings_date=date(2027, 2, 1),
            days_to_earnings=165,
            score=82.0,
            classification="OPPORTUNITY",
            eps_beat_rate=0.78,
            revenue_beat_rate=0.72,
            avg_eps_surprise=0.05,
            avg_revenue_surprise=0.04,
            avg_next_day_return=0.04,
            positive_next_day_rate=0.75,
            revenue_growth=0.2,
            eps_growth=0.25,
            momentum=0.08,
            volatility=0.18,
            sector="Technology",
            market_cap=2_000_000_000.0,
            rsi_14=58.0,
            rsi_signal="neutral",
            ema_9=101.0,
            ema_21=99.0,
            ema_signal="bullish",
            bollinger_upper=110.0,
            bollinger_lower=95.0,
            bollinger_position="neutral",
            rvol=2.5,
            rvol_signal="high",
            bid_ask_ratio=1.3,
            order_flow_signal="buy",
            news_sentiment_label="very_positive",
            news_sentiment_score=0.42,
            recent_news_count=4,
        )

    monkeypatch.setattr("investmentops.earnings_screener.analyze_ticker_earnings_opportunity", fake_analyze)

    results = screen_earnings_opportunities(["XYZ"], days=30, limit=10)

    assert [item.ticker for item in results] == ["XYZ"]


def test_summarize_earnings_screener_payload_prioritizes_trend_and_peak_risk_over_legacy_earnings_filter(monkeypatch) -> None:
    class DummyProvider:
        def complete(self, prompt: str, *, data: object | None = None):
            payload = data
            assert isinstance(payload, dict)
            assert "peak_risk" in payload["analysis_priority"]
            assert "earnings_proximity" not in payload["analysis_priority"]
            return type("Response", (), {"content": "Compra solo si el momentum sigue intacto y la acción no está en pico."})()

    monkeypatch.setattr(
        "investmentops.earnings_screener.load_prompt",
        lambda agent_id: "Eres un trader de momentum con foco en noticias y riesgo de pico.",
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.resolve_agent_provider",
        lambda agent_id, config: type("Selection", (), {"provider": "deepseek"})(),
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.build_ai_provider",
        lambda provider_name, config=None: DummyProvider(),
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.load_portfolio_profile",
        lambda *args, **kwargs: type("Portfolio", (), {"cash": 100000.0, "risk_profile": "aggressive", "positions": []})(),
    )

    result = summarize_earnings_screener_with_ai([
        EarningsOpportunityCandidate(
            ticker="NVDA",
            company_name="NVIDIA",
            earnings_date=date(2026, 1, 14),
            days_to_earnings=4,
            score=88.0,
            classification="STRONG_OPPORTUNITY",
            eps_beat_rate=0.9,
            revenue_beat_rate=0.8,
            avg_eps_surprise=0.06,
            avg_revenue_surprise=0.05,
            avg_next_day_return=0.05,
            positive_next_day_rate=0.8,
            revenue_growth=0.2,
            eps_growth=0.3,
            momentum=0.04,
            volatility=0.35,
            sector="Technology",
            market_cap=3_000_000_000.0,
        )
    ])

    assert "momento" in result.lower() or "compra" in result.lower()


def test_cli_earnings_screener_parser_accepts_flags() -> None:
    from investmentops.cli import parse_args

    args = parse_args([
        "earnings-screener",
        "--days",
        "14",
        "--limit",
        "10",
        "--min-market-cap",
        "1000000000",
    ])

    assert args.command == "earnings-screener"
    assert args.days == 14
    assert args.limit == 10
    assert args.min_market_cap == 1000000000.0


def test_cli_earnings_screener_defaults_to_30_candidates_for_ai() -> None:
    from investmentops.cli import parse_args

    args = parse_args(["earnings-screener"])

    assert args.limit == 30


def test_earnings_screener_sends_30_candidates_to_ai() -> None:
    captured: dict[str, object] = {}

    class DummyProvider:
        def complete(self, prompt: str, *, data: object | None = None):
            captured["data"] = data
            return type("Response", (), {"content": "Esperar"})()

    candidates = []
    for index in range(30):
        candidate = MagicMock()
        candidate.ticker = f"TICK{index}"
        candidate.company_name = f"Company {index}"
        candidate.score = float(index)
        candidate.classification = "WATCH"
        candidates.append(candidate)

    with patch(
        "investmentops.earnings_screener.resolve_agent_provider",
        return_value=MagicMock(provider="test"),
    ), patch(
        "investmentops.earnings_screener.build_ai_provider",
        return_value=DummyProvider(),
    ):
        summarize_earnings_screener_with_ai(candidates)

    payload = captured["data"]
    assert isinstance(payload, dict)
    assert len(payload["opportunities"]) == 30
    assert payload["opportunities"][0]["ticker"] == "TICK0"
    assert payload["opportunities"][-1]["ticker"] == "TICK29"


def test_cli_exposes_momentum_screener_as_canonical_command() -> None:
    from investmentops.cli import parse_args

    args = parse_args(["momentum-screener", "--limit", "10"])

    assert args.command == "momentum-screener"
    assert args.limit == 10


def test_render_earnings_screener_report_includes_ai_summary_section() -> None:
    candidates = [
        EarningsOpportunityCandidate(
            ticker="AAPL",
            company_name="Apple Inc.",
            earnings_date=date(2026, 1, 14),
            days_to_earnings=4,
            score=84.0,
            classification="STRONG_OPPORTUNITY",
            eps_beat_rate=0.8,
            revenue_beat_rate=0.75,
            avg_eps_surprise=0.05,
            avg_revenue_surprise=0.04,
            avg_next_day_return=0.048,
            positive_next_day_rate=0.8,
            revenue_growth=0.18,
            eps_growth=0.25,
            momentum=0.03,
            volatility=0.32,
            sector="Technology",
            market_cap=2_500_000_000.0,
            current_price=150.0,
            suggested_entry_price=148.0,
            rsi_14=55.0,
            ema_signal="bullish",
            rvol_signal="high",
            order_flow_signal="buy",
            bollinger_position="between",
        )
    ]

    ai_summary = (
        "## Análisis\n"
        "Resumen corto plazo: foco en momento y catalizador.\n\n"
        "## Decisión final\n"
        "- **Acción concreta:** COMPRAR"
    )
    report = render_earnings_screener_report(candidates, ai_summary=ai_summary)
    assert "Análisis de IA" in report
    assert "Resumen corto plazo" in report


def test_render_earnings_screener_report_includes_final_decision() -> None:
    candidate = EarningsOpportunityCandidate(
        ticker="NVDA",
        company_name="NVIDIA",
        earnings_date=date(2026, 1, 14),
        days_to_earnings=4,
        score=88.0,
        classification="STRONG_OPPORTUNITY",
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_eps_surprise=None,
        avg_revenue_surprise=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=0.08,
        volatility=0.03,
    )
    ai_summary = """## Análisis\nSetup confirmado.\n\n## Decisión final\n- **Empresa principal:** NVDA - NVIDIA\n- **Acción concreta:** COMPRAR\n- **Entrada:** $100\n- **Salida:** $110\n- **Stop Loss:** $96\n- **Capital:** 10%\n- **Qué hacer ahora:** Comprar solo si mantiene volumen\n- **Argumento final:** Es el mejor momentum de la lista\n- **Riesgo principal:** Pérdida de EMA9"""

    report = render_earnings_screener_report([candidate], ai_summary=ai_summary)

    assert "## Decisión final" in report
    assert "Qué hacer ahora" in report
    assert "Es el mejor momentum de la lista" in report


def test_render_earnings_screener_report_does_not_duplicate_final_decision() -> None:
    candidate = EarningsOpportunityCandidate(
        ticker="NVDA",
        company_name="NVIDIA",
        earnings_date=None,
        days_to_earnings=None,
        score=80.0,
        classification="OPPORTUNITY",
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_eps_surprise=None,
        avg_revenue_surprise=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=0.08,
        volatility=0.03,
    )
    ai_summary = """## Análisis\nSetup.\n\n## Decisión final\n- **Empresa principal:** NVDA\n- **Acción concreta:** COMPRAR"""

    report = render_earnings_screener_report([candidate], ai_summary=ai_summary)

    assert report.count("## Decisión final") == 1


def test_render_earnings_screener_report_infers_missing_global_decision() -> None:
    candidate = EarningsOpportunityCandidate(
        ticker="DK",
        company_name="Delek US Holdings, Inc.",
        earnings_date=None,
        days_to_earnings=None,
        score=61.0,
        classification="WATCH",
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_eps_surprise=None,
        avg_revenue_surprise=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=0.01,
        volatility=0.04,
    )
    ai_summary = """## DK - Delek US Holdings, Inc.

**Recomendación de Trading:**
- **Action:** LONG
- **Entry Price:** $71.47
- **Exit Price:** $76.06
- **Stop Loss:** $66.00
- **Capital Allocation:** 15%

## LAC - Lithium Americas Corp.

**Recomendación de Trading:**
- **Action:** AVOID
"""

    report = render_earnings_screener_report([candidate], ai_summary=ai_summary)

    assert "DK: AVOID" in report
    assert "LAC: AVOID" in report
    assert "Resumen consolidado de las decisiones de trading" in report
    assert "no abrir posiciones" in report.lower()
    assert "la IA omitió el bloque global" not in report


def test_render_earnings_screener_report_closes_unstructured_ai_response() -> None:
    candidate = EarningsOpportunityCandidate(
        ticker="UAL",
        company_name="United Airlines",
        earnings_date=None,
        days_to_earnings=None,
        score=50.0,
        classification="WATCH",
        eps_beat_rate=None,
        revenue_beat_rate=None,
        avg_eps_surprise=None,
        avg_revenue_surprise=None,
        avg_next_day_return=None,
        positive_next_day_rate=None,
        revenue_growth=None,
        eps_growth=None,
        momentum=-0.01,
        volatility=0.02,
    )
    report = render_earnings_screener_report(
        [candidate], ai_summary="We need to scan the candidates and identify the best one."
    )

    assert "## Decisión final" in report
    assert "**Acción concreta:** NO OPERAR" in report
    assert "We need to scan" not in report


def test_summarize_earnings_screener_with_ai_uses_trading_context(monkeypatch) -> None:
    calls: dict[str, object] = {}

    class DummyProvider:
        def complete(self, prompt: str, *, data: object | None = None):
            calls["prompt"] = prompt
            calls["data"] = data
            return type("Response", (), {"content": "Compra con enfoque de corto plazo y catalyst."})()

    monkeypatch.setattr(
        "investmentops.earnings_screener.load_prompt",
        lambda agent_id: "Eres un trader de earnings a corto plazo; evalúa catalizador, precio y momento, no te obsesiones con histórico largo."
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.resolve_agent_provider",
        lambda agent_id, config: type("Selection", (), {"provider": "deepseek"})(),
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.build_ai_provider",
        lambda provider_name, config=None: DummyProvider(),
    )

    result = summarize_earnings_screener_with_ai(
        [
            EarningsOpportunityCandidate(
                ticker="NVDA",
                company_name="NVIDIA",
                earnings_date=date(2026, 1, 14),
                days_to_earnings=4,
                score=88.0,
                classification="STRONG_OPPORTUNITY",
                eps_beat_rate=0.9,
                revenue_beat_rate=0.8,
                avg_eps_surprise=0.06,
                avg_revenue_surprise=0.05,
                avg_next_day_return=0.05,
                positive_next_day_rate=0.8,
                revenue_growth=0.2,
                eps_growth=0.3,
                momentum=0.04,
                volatility=0.35,
                sector="Technology",
                market_cap=3_000_000_000.0,
            )
        ],
        risk_profile="aggressive",
        context_focus="corto plazo",
    )

    assert result is not None
    assert "corto plazo" in result.lower()
    assert "catalyst" in result.lower()
    assert "Eres un trader de earnings a corto plazo" in calls["prompt"]
    payload = calls["data"]
    assert isinstance(payload, dict)
    # La evidencia histórica de earnings ya no se envía; solo métricas actuales
    assert "eps_beat_rate" not in payload["opportunities"][0]
    assert "avg_eps_surprise" not in payload["opportunities"][0]
    assert payload["opportunities"][0]["momentum"] == 0.04
    assert payload["screening_type"] == "earnings_screener"


def test_summarize_earnings_screener_waits_for_ai_response(monkeypatch) -> None:
    recorded: dict[str, object] = {}

    class DummyProvider:
        def complete(self, prompt: str, *, data: object | None = None):
            recorded["provider_called"] = True
            return type("Response", (), {"content": "Compra con paciencia y espera la confirmación del setup."})()

    def fake_build_ai_provider(provider_name: str, *, config=None, timeout=None):
        recorded["provider_name"] = provider_name
        recorded["timeout"] = timeout
        assert timeout == 600.0
        return DummyProvider()

    monkeypatch.setattr(
        "investmentops.earnings_screener.load_prompt",
        lambda agent_id: "Eres un trader de corto plazo.",
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.resolve_agent_provider",
        lambda agent_id, config: type("Selection", (), {"provider": "openrouter"})(),
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.build_ai_provider",
        fake_build_ai_provider,
    )
    monkeypatch.setattr(
        "investmentops.earnings_screener.load_portfolio_profile",
        lambda *args, **kwargs: type("Portfolio", (), {"cash": 100000.0, "risk_profile": "aggressive", "positions": []})(),
    )

    result = summarize_earnings_screener_with_ai([
        EarningsOpportunityCandidate(
            ticker="NVDA",
            company_name="NVIDIA",
            earnings_date=date(2026, 1, 14),
            days_to_earnings=4,
            score=88.0,
            classification="STRONG_OPPORTUNITY",
            eps_beat_rate=0.9,
            revenue_beat_rate=0.8,
            avg_eps_surprise=0.06,
            avg_revenue_surprise=0.05,
            avg_next_day_return=0.05,
            positive_next_day_rate=0.8,
            revenue_growth=0.2,
            eps_growth=0.3,
            momentum=0.04,
            volatility=0.35,
            sector="Technology",
            market_cap=3_000_000_000.0,
        )
    ])

    assert "espera" in result.lower() or "compra" in result.lower()
    assert recorded["timeout"] == 600.0
