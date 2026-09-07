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


def test_outcome_from_dispatch_dict_without_review_tickers_is_no_action():
    outcome = outcome_from_dispatch(
        "news-trading",
        {"ticker": "MARKET", "tickers": ["AAPL"], "summary": "Sin señales"},
    )

    assert outcome.decision == SignalDecision.NO_ACTION
    assert outcome.tickers == []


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


def test_outcome_from_dispatch_ignores_news_trading_review_tickers():
    outcome = outcome_from_dispatch("news-trading", {"review_tickers": ["ESS"]})
    assert outcome.decision == SignalDecision.NO_ACTION
    assert outcome.tickers == []


def test_outcome_from_dispatch_news_trading_does_not_notify_review_tickers():
    outcome = outcome_from_dispatch(
        "news-trading",
        {
            "ticker": "MARKET",
            "tickers": ["AAPL", "MSFT", "TSLA"],
            "summary": "## Empresas a revisar\nAAPL subió, MSFT cayó, TSLA estable.",
            "review_tickers": ["AAPL", "MSFT"],
        },
    )

    assert outcome.decision == SignalDecision.NO_ACTION
    assert outcome.tickers == []
    assert outcome.results == []


def test_outcome_from_dispatch_news_trading_notifies_buy_action(tmp_path):
    report = tmp_path / "AAPL.md"
    report.write_text(
        "## Decisión de corto plazo\n"
        "- **Acción:** COMPRAR\n"
        "- **Motivo:** señal multifactor\n",
        encoding="utf-8",
    )

    outcome = outcome_from_dispatch(
        "news-trading",
        {"review_tickers": ["AAPL"], "investigate_report_paths": [str(report)]},
    )

    assert outcome.decision == SignalDecision.SIGNAL
    assert outcome.tickers == ["AAPL"]
    assert outcome.results[0].startswith("AAPL: corto plazo: COMPRAR")


def test_outcome_from_dispatch_derives_signal_from_strong_candidates():
    candidate = Mock()
    candidate.classification = "OPPORTUNITY"
    outcome = outcome_from_dispatch("earnings-screener", [candidate])
    assert outcome.decision == SignalDecision.SIGNAL


def test_outcome_from_dispatch_formats_candidate_with_prices():
    candidate = SimpleNamespace(
        ticker="AAPL",
        classification="OPPORTUNITY",
        score=88.0,
        current_price=210.5,
        entry_target=205.0,
        exit_target=235.0,
    )
    outcome = outcome_from_dispatch("opportunity-screener", [candidate])

    assert outcome.decision == SignalDecision.SIGNAL
    assert outcome.results == [
        "AAPL: OPPORTUNITY (score 88) ~$210.50 entrada $205.00 salida $235.00"
    ]


def test_outcome_from_dispatch_derives_signal_from_portfolio_buy():
    rec = SimpleNamespace(
        recommendation="buy",
        portfolio_tickers=("AAPL", "MSFT"),
        actions=(
            SimpleNamespace(
                ticker="AAPL",
                action="buy",
                suggested_shares=10,
                buy_price=100.0,
                reason="descuento",
            ),
            SimpleNamespace(ticker="MSFT", action="hold"),
        ),
    )
    outcome = outcome_from_dispatch("portfolio", rec)

    assert outcome.decision == SignalDecision.SIGNAL
    # Solo la acción ejecutable entra en tickers y en el cuerpo del correo.
    assert outcome.tickers == ["AAPL"]
    assert outcome.results and outcome.results[0].startswith("COMPRAR AAPL")


def test_outcome_from_dispatch_derives_signal_from_portfolio_sell():
    rec = SimpleNamespace(
        recommendation="sell",
        portfolio_tickers=("MSFT",),
        actions=(
            SimpleNamespace(
                ticker="MSFT",
                action="sell",
                suggested_shares=5,
                sell_price=120.0,
                reason="sobrevalorada",
            ),
        ),
    )
    outcome = outcome_from_dispatch("portfolio", rec)

    assert outcome.decision == SignalDecision.SIGNAL
    assert outcome.tickers == ["MSFT"]
    assert outcome.results and outcome.results[0].startswith("VENDER MSFT")


def test_outcome_from_dispatch_no_action_for_hold_only_portfolio():
    rec = SimpleNamespace(
        recommendation="hold",
        portfolio_tickers=("MSFT",),
        actions=(SimpleNamespace(ticker="MSFT", action="hold"),),
    )
    outcome = outcome_from_dispatch("portfolio", rec)

    assert outcome.decision == SignalDecision.NO_ACTION


def test_outcome_from_dispatch_reads_review_report_sell(tmp_path):
    report = tmp_path / "portfolio_review.md"
    report.write_text(
        "## Acciones Inmediatas a Tomar\n\n"
        "### 🔴 MSFT - VENDER\n\n"
        "**Acción:** Vender la posición completa.\n\n"
        "### 🟡 AAPL - REDUCIR\n\n"
        "**Acción:** Reducir exposición.\n\n"
        "### 🟢 GOOG - MANTENER\n\n"
        "**Acción:** Mantener.\n",
        encoding="utf-8",
    )
    outcome = outcome_from_dispatch("portfolio-review", report)

    assert outcome.decision == SignalDecision.SIGNAL
    assert outcome.tickers == ["MSFT", "AAPL"]
    assert outcome.results == ["MSFT: VENDER", "AAPL: REDUCIR"]


def test_parse_end_accepts_time_of_day():
    now = datetime(2026, 9, 5, 8, 30, tzinfo=timezone.utc)
    end = _parse_end("16:00", now=now)
    assert end.hour == 16
    assert end.minute == 0
    assert end > now
