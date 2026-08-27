from __future__ import annotations

from unittest.mock import patch

from investmentops.cli import dispatch, parse_args
from investmentops.opportunity_screener import OpportunityCandidate


def test_opportunity_command_dispatches_to_its_own_screener(tmp_path) -> None:
    ticker_file = tmp_path / "tickers.txt"
    ticker_file.write_text("ABC\n", encoding="utf-8")
    candidate = OpportunityCandidate(
        ticker="ABC",
        company_name="Example",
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
        expected_risk=0.20,
        data_confidence=0.5,
    )
    args = parse_args([
        "opportunity-screener",
        "--universe",
        "file",
        "--file",
        str(ticker_file),
        "--limit",
        "1",
    ])

    with patch(
        "investmentops.opportunity_screener.screen_opportunity_candidates",
        return_value=[candidate],
    ) as screen:
        result = dispatch(args, config={"opportunity_screener": {"target_pct": 0.06}})

    assert result == [candidate]
    screen.assert_called_once()
    assert screen.call_args.kwargs["config"]["opportunity_screener"]["target_pct"] == 0.06
