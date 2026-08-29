"""Tests del filtro de precio mínimo compartido (`investmentops.screening`)."""

from datetime import date

from investmentops.screening import (
    DEFAULT_MIN_PRICE_USD,
    passes_min_price,
    resolve_min_price,
)


# --- Helper compartido -----------------------------------------------------

def test_resolve_min_price_defaults_to_penny_stock_threshold() -> None:
    assert resolve_min_price(None) == DEFAULT_MIN_PRICE_USD == 5.0


def test_resolve_min_price_reads_screening_section() -> None:
    assert resolve_min_price({"screening": {"min_price": 10.0}}) == 10.0


def test_resolve_min_price_zero_disables_filter() -> None:
    assert resolve_min_price({"screening": {"min_price": 0}}) == 0.0


def test_resolve_min_price_invalid_value_falls_back_to_default() -> None:
    assert resolve_min_price({"screening": {"min_price": "abc"}}) == DEFAULT_MIN_PRICE_USD


def test_passes_min_price_unknown_price_is_kept() -> None:
    assert passes_min_price(None) is True


def test_passes_min_price_below_threshold_is_rejected() -> None:
    assert passes_min_price(2.0) is False


def test_passes_min_price_at_or_above_threshold_is_kept() -> None:
    assert passes_min_price(5.0) is True
    assert passes_min_price(12.5) is True


def test_passes_min_price_disabled_keeps_everything() -> None:
    assert passes_min_price(0.01, {"screening": {"min_price": 0}}) is True


# --- Portfolio -------------------------------------------------------------

def test_portfolio_preanalysis_filters_penny_stocks_but_keeps_holdings(monkeypatch) -> None:
    from investmentops.core import orchestrator

    def fake_preanalysis(ticker, *, screener_score=0.0, screener_names=(), config=None):
        prices = {"PENNY": 2.0, "NORMAL": 50.0, "HELD_PENNY": 3.5}
        price = prices[ticker]
        metrics = {"current_price": price}
        return metrics, 0.5, "ok"

    monkeypatch.setattr(
        "investmentops.core.orchestrator._portfolio_preanalysis_from_yfinance",
        fake_preanalysis,
    )

    rows = orchestrator._build_portfolio_preanalysis_rows(
        ["PENNY", "NORMAL", "HELD_PENNY"],
        preanalysis_context={"PENNY": {}, "NORMAL": {}, "HELD_PENNY": {}},
        config={"screening": {"min_price": 5.0}},
        holdings_tickers={"HELD_PENNY"},
    )

    tickers = [row["ticker"] for row in rows]
    assert "PENNY" not in tickers
    assert "NORMAL" in tickers
    assert "HELD_PENNY" in tickers  # posición existente: no se filtra


# --- Opportunity screener --------------------------------------------------

def test_opportunity_screener_filters_penny_stocks(monkeypatch) -> None:
    from investmentops.opportunity_screener import (
        OpportunityCandidate,
        screen_opportunity_candidates,
    )

    def fake_analyze(ticker, config=None):
        return OpportunityCandidate(
            ticker=ticker,
            company_name=ticker,
            current_price=2.0 if ticker == "PENNY" else 20.0,
            score=90.0,
            classification="STRONG_OPPORTUNITY",
            horizon_days=120,
            entry_target=20.0,
            exit_target=21.0,
            extended_target=22.0,
            risk_exit=19.0,
            thesis_exit="x",
            expected_return=0.05,
            expected_risk=0.2,
            data_confidence=1.0,
            missing_metrics=(),
            metrics={},
        )

    monkeypatch.setattr(
        "investmentops.opportunity_screener.analyze_opportunity_ticker", fake_analyze
    )
    result = screen_opportunity_candidates(
        ["PENNY", "GOOD"], limit=10, config={"screening": {"min_price": 5.0}}
    )
    assert [candidate.ticker for candidate in result] == ["GOOD"]


# --- Earnings / momentum screener ------------------------------------------

def _earnings_candidate(ticker: str, price: float):
    from investmentops.earnings_screener import EarningsOpportunityCandidate

    return EarningsOpportunityCandidate(
        ticker=ticker,
        company_name=ticker,
        earnings_date=date(2026, 2, 1),
        days_to_earnings=10,
        score=80.0,
        classification="OPPORTUNITY",
        eps_beat_rate=0.7,
        revenue_beat_rate=0.7,
        avg_eps_surprise=0.05,
        avg_revenue_surprise=0.04,
        avg_next_day_return=0.03,
        positive_next_day_rate=0.7,
        revenue_growth=0.12,
        eps_growth=0.10,
        momentum=0.05,
        volatility=0.15,
        sector="Materials",
        market_cap=2_000_000_000.0,
        current_price=price,
        rsi_14=55.0,
        rsi_signal="neutral",
        ema_signal="bullish",
        rvol_signal="high",
        news_sentiment_label="positive",
        news_sentiment_score=0.3,
        recent_news_count=3,
    )


def test_earnings_screener_min_price_filters_penny_stocks(monkeypatch) -> None:
    from investmentops.earnings_screener import screen_earnings_opportunities

    monkeypatch.setattr(
        "investmentops.earnings_screener.analyze_ticker_earnings_opportunity",
        lambda ticker: _earnings_candidate(ticker, 2.0 if ticker == "PENNY" else 25.0),
    )
    results = screen_earnings_opportunities(
        ["PENNY", "GOOD"], days=30, limit=10, min_price=5.0
    )
    assert [item.ticker for item in results] == ["GOOD"]


def test_momentum_screener_min_price_filters_penny_stocks(monkeypatch) -> None:
    from investmentops.earnings_screener import screen_momentum_opportunities

    monkeypatch.setattr(
        "investmentops.earnings_screener.analyze_ticker_earnings_opportunity",
        lambda ticker: _earnings_candidate(ticker, 2.0 if ticker == "PENNY" else 25.0),
    )
    results = screen_momentum_opportunities(
        ["PENNY", "GOOD"], limit=10, min_price=5.0
    )
    assert [item.ticker for item in results] == ["GOOD"]


# --- Discover --------------------------------------------------------------

def test_discover_filters_penny_stocks(monkeypatch) -> None:
    from investmentops import discovery

    def fake_score(ticker, *, config=None):
        price = 2.0 if ticker == "PENNY" else 20.0
        return discovery.DiscoveryEntry(
            ticker=ticker,
            score=0.8,
            metrics={"current_price": price},
        )

    monkeypatch.setattr("investmentops.discovery.score_ticker", fake_score)
    results = discovery.discover(
        ["PENNY", "GOOD"], top_n=10, config={"screening": {"min_price": 5.0}}
    )
    assert [entry.ticker for entry in results] == ["GOOD"]
