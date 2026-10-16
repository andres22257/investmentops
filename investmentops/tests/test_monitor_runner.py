"""Pruebas del runner del monitor (conversión de resultados, sin red)."""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

from investmentops.monitor import (
    _parse_end,
    _opportunity_ai_results,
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


def test_news_trading_ignores_long_term_investment_action(tmp_path):
    report = tmp_path / "GPRK.md"
    report.write_text(
        "## Decisión de corto plazo (trading)\n"
        "- **Acción:** NO INVERTIR\n\n"
        "## Decisión de inversión a 1-2 años\n"
        "- **Acción:** INVERTIR\n",
        encoding="utf-8",
    )

    outcome = outcome_from_dispatch(
        "news-trading",
        {"review_tickers": ["GPRK"], "investigate_report_paths": [str(report)]},
    )

    assert outcome.decision == SignalDecision.NO_ACTION
    assert outcome.tickers == []


def test_news_trading_notifies_investment_action_in_trading_section(tmp_path):
    report = tmp_path / "AAPL.md"
    report.write_text(
        "## Decisión de corto plazo (trading)\n"
        "- **Acción:** INVERTIR\n"
        "- **Motivo:** señal confirmada\n\n"
        "## Decisión de inversión a 1-2 años\n"
        "- **Acción:** NO INVERTIR\n",
        encoding="utf-8",
    )

    outcome = outcome_from_dispatch(
        "news-trading",
        {"review_tickers": ["AAPL"], "investigate_report_paths": [str(report)]},
    )

    assert outcome.decision == SignalDecision.SIGNAL
    assert outcome.tickers == ["AAPL"]
    assert outcome.results == ["AAPL: trading: INVERTIR — señal confirmada"]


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
    assert outcome.results[0].startswith("AAPL: trading: COMPRAR")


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

    assert outcome.decision == SignalDecision.NO_ACTION
    assert outcome.results == []


def test_opportunity_ai_results_only_returns_validated_buy_actions():
    candidate = SimpleNamespace(ticker="AAPL")
    summary = (
        "## Decision\n\n**BUY**\n\n## Acciones concretas\n\n"
        "- **AAPL**: comprar a $205.00 | invertir $100.00 | vender a $235.00"
    )

    with patch(
        "investmentops.opportunity_screener.summarize_opportunities_with_ai",
        return_value=summary,
    ):
        tickers, results = _opportunity_ai_results([candidate], {})

    assert tickers == ["AAPL"]
    assert results[0].startswith("AAPL: BUY validado por IA")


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


def test_outcome_from_dispatch_sector_scan_buy_is_signal_and_actionable():
    result = SimpleNamespace(
        candidates=(SimpleNamespace(ticker="AAPL", classification="BUY"),),
        buy=(SimpleNamespace(
            ticker="AAPL",
            sector="Technology",
            industry="Software",
            absolute_score=0.82,
            relative_score=1.0,
            metrics_used=("pe", "net_margin"),
            ai_verified=True,
        ),),
        watch=(),
        excluded=(),
    )

    outcome = outcome_from_dispatch("sector-scan", result)

    assert outcome.decision == SignalDecision.SIGNAL
    assert outcome.tickers == ["AAPL"]
    assert "COMPRAR AAPL" in outcome.results[0]
    assert "Technology / Software" in outcome.results[0]


def test_outcome_from_dispatch_sector_scan_uses_concise_ai_decision():
    result = SimpleNamespace(
        ai_summary=(
            "Decisión global: BUY\n"
            "AAPL: BUY | Entrada: $180 | Motivo: valoración razonable | Riesgo: deuda moderada"
        ),
        buy=(SimpleNamespace(ticker="AAPL", ai_verified=True),),
    )

    outcome = outcome_from_dispatch("sector-scan", result)

    assert outcome.decision == SignalDecision.SIGNAL
    assert outcome.tickers == ["AAPL"]
    assert outcome.results == [
        "Decisión IA: BUY",
        "AAPL: Entrada: $180 | Motivo: valoración razonable | Riesgo: deuda moderada",
    ]


def test_outcome_from_dispatch_sector_scan_global_wait_is_not_a_signal():
    result = SimpleNamespace(
        ai_summary=(
            "Decisión global: WAIT\n"
            "AAPL: BUY | Entrada: $180 | Motivo: tesis | Riesgo: medio"
        ),
        buy=(SimpleNamespace(ticker="AAPL", ai_verified=True),),
    )

    outcome = outcome_from_dispatch("sector-scan", result)

    assert outcome.decision == SignalDecision.NO_ACTION
    assert outcome.tickers == ["AAPL"]
    assert outcome.results == []


def test_outcome_from_dispatch_sector_scan_watch_does_not_signal():
    result = SimpleNamespace(
        candidates=(SimpleNamespace(ticker="AAPL", classification="WATCH"),),
        buy=(),
        watch=(SimpleNamespace(ticker="AAPL"),),
        excluded=(),
    )

    outcome = outcome_from_dispatch("sector-scan", result)

    assert outcome.decision == SignalDecision.NO_ACTION
    assert outcome.tickers == []
    assert outcome.results == []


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
