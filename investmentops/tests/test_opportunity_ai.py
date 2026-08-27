from __future__ import annotations

from unittest.mock import Mock, patch

from investmentops.opportunity_screener import (
    OpportunityCandidate,
    build_opportunity_ai_payload,
    render_opportunity_report,
    summarize_opportunities_with_ai,
)


def _candidate(ticker: str) -> OpportunityCandidate:
    return OpportunityCandidate(
        ticker=ticker,
        company_name=f"Company {ticker}",
        current_price=100.0,
        score=70.0,
        classification="OPPORTUNITY",
        horizon_days=120,
        entry_target=100.0,
        exit_target=105.0,
        extended_target=110.0,
        risk_exit=95.0,
        thesis_exit="trend break",
        expected_return=0.05,
        expected_risk=0.10,
        data_confidence=0.8,
        metrics={"momentum_60d": 0.10, "recent_news_items": [{"title": "hidden"}]},
    )


def test_ai_payload_is_capped_and_contains_portfolio_budget() -> None:
    portfolio = type(
        "Portfolio",
        (),
        {
            "cash": 779.70,
            "cash_buffer": 50.0,
            "risk_profile": "aggressive",
            "max_position_pct": 0.40,
            "positions": (),
        },
    )()

    payload = build_opportunity_ai_payload(
        [_candidate(f"TICK{i}") for i in range(35)],
        portfolio=portfolio,
    )

    assert payload["opportunity_count"] == 30
    assert payload["portfolio_context"]["deployable_cash"] == 729.70
    assert payload["portfolio_context"]["max_position_amount"] == 291.88
    assert payload["opportunities"][-1]["ticker"] == "TICK29"
    assert "recent_news_items" not in payload["opportunities"][0]["metrics"]
    assert payload["decision_rules"]["buy_only_from_payload"] is True


def test_ai_summary_receives_shortlist_and_is_rendered() -> None:
    provider = Mock()
    provider.complete.return_value = type(
        "Response",
        (),
        {"content": "## Resumen IA\nDecisión global: BUY\nABC | COMPRAR a $100 | invertir $100 | salir a $105 | motivo: tendencia."},
    )()
    portfolio = type(
        "Portfolio",
        (),
        {"cash": 500.0, "cash_buffer": 50.0, "risk_profile": "balanced", "max_position_pct": 0.4, "positions": ()},
    )()

    with patch("investmentops.opportunity_screener.load_portfolio_profile", return_value=portfolio), patch(
        "investmentops.opportunity_screener.load_prompt", return_value="Prompt"
    ), patch(
        "investmentops.opportunity_screener.resolve_agent_provider",
        return_value=type("Selection", (), {"provider": "fake"})(),
    ), patch(
        "investmentops.opportunity_screener.build_ai_provider", return_value=provider
    ):
        summary = summarize_opportunities_with_ai([_candidate("ABC")], config={})

    assert "BUY" in summary
    payload = provider.complete.call_args.kwargs["data"]
    assert payload["opportunities"][0]["ticker"] == "ABC"
    report = render_opportunity_report([_candidate("ABC")], ai_summary=summary)
    assert "## Resumen IA" in report
    assert "invertir $100" in report
