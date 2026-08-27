from __future__ import annotations

from unittest.mock import Mock, patch

from investmentops.opportunity_screener import (
    OpportunityCandidate,
    _parse_opportunity_ai_decision,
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
        metrics={
            "momentum_60d": 0.10,
            "buy_eligible": True,
            "recent_news_items": [{"title": "hidden"}],
        },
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
    assert payload["opportunities"][0]["expected_risk_definition"]
    assert payload["opportunities"][0]["news_items"][0]["title"] == "hidden"


def test_ai_summary_receives_shortlist_and_is_rendered() -> None:
    provider = Mock()
    provider.complete.return_value = type(
        "Response",
        (),
        {"content": '{"decision":"BUY","actions":[{"ticker":"ABC","entry_price":100,"exit_price":105,"risk_exit":95,"amount":100,"reason":"tendencia"}]}'},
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
    assert "## Acciones concretas" in summary
    assert "## Resumen IA" not in summary
    payload = provider.complete.call_args.kwargs["data"]
    assert payload["opportunities"][0]["ticker"] == "ABC"
    report = render_opportunity_report([_candidate("ABC")], ai_summary=summary)
    assert "## Acciones concretas" in report
    assert "invertir $100" in report


def test_invalid_ai_action_is_replaced_by_no_trade() -> None:
    provider = Mock()
    provider.complete.return_value = type(
        "Response", (), {"content": '{"decision":"BUY","actions":[{"ticker":"OUTSIDE","entry_price":1,"exit_price":2,"amount":1,"reason":"x"}]}'},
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

    assert "NO TRADE" in summary
    assert "OUTSIDE" not in summary


def test_ai_parser_accepts_fenced_json_after_internal_text() -> None:
    portfolio = type(
        "Portfolio",
        (),
        {"cash": 500.0, "cash_buffer": 50.0, "risk_profile": "balanced", "max_position_pct": 0.4, "positions": ()},
    )()
    payload = build_opportunity_ai_payload([_candidate("ABC")], portfolio=portfolio)

    decision = _parse_opportunity_ai_decision(
        "internal analysis {not json}\n```json\n"
        '{"decision":"BUY","actions":[{"ticker":"ABC","entry_price":100,"exit_price":105,"risk_exit":95,"amount":100,"reason":"trend"}]}'
        "\n```",
        payload,
    )

    assert decision is not None
    assert decision["actions"][0]["ticker"] == "ABC"


def test_ai_parser_accepts_explicit_conclusion_line() -> None:
    portfolio = type(
        "Portfolio",
        (),
        {"cash": 500.0, "cash_buffer": 50.0, "risk_profile": "balanced", "max_position_pct": 0.4, "positions": ()},
    )()
    payload = build_opportunity_ai_payload([_candidate("ABC")], portfolio=portfolio)

    decision = _parse_opportunity_ai_decision(
        "Analysis omitted. ABC: COMPRAR a $100 (entrada) | salir a $105 "
        "| riesgo a $95 | invertir $100 | motivo: tendencia positiva",
        payload,
    )

    assert decision is not None
    assert decision["actions"][0]["amount"] == 100


def test_ai_parser_rejects_pending_entry_as_immediate_buy() -> None:
    portfolio = type(
        "Portfolio",
        (),
        {"cash": 500.0, "cash_buffer": 50.0, "risk_profile": "balanced", "max_position_pct": 0.4, "positions": ()},
    )()
    payload = build_opportunity_ai_payload([_candidate("ABC")], portfolio=portfolio)
    payload["opportunities"][0]["entry_status"] = "WAIT_FOR_ENTRY_TARGET"

    decision = _parse_opportunity_ai_decision(
        '{"decision":"BUY","actions":[{"ticker":"ABC","entry_price":100,'
        '"exit_price":105,"risk_exit":95,"amount":100,"reason":"trend"}]}',
        payload,
    )

    assert decision is None
