"""Pruebas del runner del monitor (conversión de resultados, sin red)."""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

from investmentops.monitor import (
    _parse_end,
    format_monitor_results,
    outcome_from_dispatch,
)
from investmentops.signals import SignalDecision


def test_outcome_from_dispatch_research_result():
    company = Mock()
    company.ticker = "AAPL"
    result = Mock()
    result.company = company
    result.failures = []

    outcome = outcome_from_dispatch("investigate", result)

    assert outcome.status == "completed"
    assert outcome.tickers == ["AAPL"]
    assert outcome.decision == SignalDecision.NO_ACTION


def test_outcome_from_dispatch_dict_extracts_tickers():
    outcome = outcome_from_dispatch(
        "news-trading", {"ticker": "AAPL, MSFT", "tickers": ["AAPL", "MSFT"]}
    )

    assert set(outcome.tickers) == {"AAPL", "MSFT"}


def test_format_monitor_results():
    text = format_monitor_results(
        [
            {
                "cycle": "c1",
                "command": "portfolio",
                "status": "completed",
                "decision": "NO_ACTION",
                "notified": False,
                "notify_reason": "umbral",
            }
        ]
    )

    assert "portfolio" in text
    assert "NO_ACTION" in text


def test_outcome_from_dispatch_derives_review_required_from_news_trading():
    outcome = outcome_from_dispatch("news-trading", {"review_tickers": ["ESS"]})
    assert outcome.decision == SignalDecision.REVIEW_REQUIRED


def test_outcome_from_dispatch_derives_signal_from_strong_candidates():
    candidate = Mock()
    candidate.classification = "OPPORTUNITY"
    outcome = outcome_from_dispatch("earnings-screener", [candidate])
    assert outcome.decision == SignalDecision.SIGNAL


def test_outcome_from_dispatch_derives_signal_from_portfolio_buy():
    rec = SimpleNamespace(
        recommendation="buy",
        portfolio_tickers=("AAPL", "MSFT"),
        actions=(
            SimpleNamespace(ticker="AAPL", action="buy"),
            SimpleNamespace(ticker="MSFT", action="hold"),
        ),
    )
    outcome = outcome_from_dispatch("portfolio", rec)

    assert outcome.decision == SignalDecision.SIGNAL
    assert set(outcome.tickers) == {"AAPL", "MSFT"}


def test_outcome_from_dispatch_no_action_for_hold_only_portfolio():
    rec = SimpleNamespace(
        recommendation="hold",
        portfolio_tickers=("MSFT",),
        actions=(SimpleNamespace(ticker="MSFT", action="hold"),),
    )
    outcome = outcome_from_dispatch("portfolio", rec)

    assert outcome.decision == SignalDecision.NO_ACTION


def test_parse_end_accepts_time_of_day():
    now = datetime(2026, 9, 5, 8, 30, tzinfo=timezone.utc)
    end = _parse_end("16:00", now=now)
    assert end.hour == 16
    assert end.minute == 0
    assert end > now
