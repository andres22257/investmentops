from typing import Any
from typing import Any
from unittest.mock import patch

from investmentops.cli import build_parser, dispatch, format_portfolio_recommendation, parse_args
from investmentops.core.orchestrator import (
    PortfolioAction,
    PortfolioPosition,
    PortfolioProfile,
    PortfolioRecommendation,
    recommend_portfolio,
)


def test_parse_args_portfolio_accepts_universe_and_file() -> None:
    args = parse_args(["portfolio", "--universe", "file", "--file", "tickers.txt"])

    assert args.command == "portfolio"
    assert args.universe == "file"
    assert args.file == "tickers.txt"


def test_parse_args_portfolio_accepts_portfolio_file() -> None:
    args = parse_args(["portfolio", "--portfolio-file", "portfolio.toml"])

    assert args.command == "portfolio"
    assert args.portfolio_file == "portfolio.toml"


@patch("investmentops.cli.recommend_portfolio")
@patch("investmentops.cli.load_portfolio_profile")
def test_dispatch_portfolio_uses_default_text_files(
    mock_load_portfolio_profile: object,
    mock_recommend_portfolio: object,
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "tickers_potential.txt").write_text("AAPL\nMSFT\n", encoding="utf-8")
    mock_load_portfolio_profile.return_value = PortfolioProfile(
        cash=5000.0,
        risk_profile="balanced",
        positions=(PortfolioPosition(ticker="MSFT", shares=10.0, average_cost=100.0),),
    )

    mock_recommend_portfolio.return_value = PortfolioRecommendation(
        portfolio_tickers=("MSFT", "AAPL"),
        ranked_candidates=(("AAPL", 0.12),),
        recommendation="buy",
        rationale="test",
        cash=5000.0,
        risk_profile="balanced",
        holdings_tickers=("MSFT",),
    )

    args = parse_args(["portfolio", "--universe", "file"])

    result = dispatch(args, config={}, output_dir=tmp_path)

    mock_load_portfolio_profile.assert_called_once()
    mock_recommend_portfolio.assert_called_once()
    called_tickers = mock_recommend_portfolio.call_args.args[0]
    assert called_tickers == ["MSFT", "AAPL"]
    assert result.recommendation == "buy"


def test_recommend_portfolio_returns_ranked_result() -> None:
    with patch("investmentops.discovery.discover") as mock_discover:
        mock_discover.return_value = [
            type(
                "Entry",
                (),
                {"ticker": "AAPL", "score": 0.12, "metrics": {}}
            )(),
            type(
                "Entry",
                (),
                {"ticker": "MSFT", "score": 0.07, "metrics": {}}
            )(),
        ]

        result = recommend_portfolio(["AAPL", "MSFT"], top_n=2, backtest_days=30)

    assert isinstance(result, PortfolioRecommendation)
    assert result.recommendation == "buy"
    assert result.ranked_candidates[0][0] == "AAPL"
    assert result.ranked_candidates[0][1] == 0.12


def test_recommend_portfolio_ignores_non_finite_scores() -> None:
    with patch("investmentops.discovery.discover") as mock_discover:
        mock_discover.return_value = [
            type(
                "Entry",
                (),
                {"ticker": "BAD", "score": float("nan"), "metrics": {}}
            )(),
            type(
                "Entry",
                (),
                {"ticker": "AAPL", "score": 0.12, "metrics": {}}
            )(),
            type(
                "Entry",
                (),
                {"ticker": "MSFT", "score": 0.07, "metrics": {}}
            )(),
        ]

        result = recommend_portfolio(["BAD", "AAPL", "MSFT"], top_n=2, backtest_days=30)

    assert result.recommendation == "buy"
    assert result.ranked_candidates[0][0] == "AAPL"
    assert result.ranked_candidates[0][1] == 0.12


def test_recommend_portfolio_uses_category_ranking() -> None:
    with patch("investmentops.discovery.discover") as mock_discover:
        mock_discover.return_value = [
            type(
                "Entry",
                (),
                {
                    "ticker": "AAPL",
                    "score": 0.20,
                    "metrics": {
                        "momentum_30d": 0.10,
                        "forward_pe": 25.0,
                        "earnings_quarterly_growth": 0.05,
                        "dividend_yield": 0.00,
                        "profit_margins": 0.05,
                        "debt_to_equity": 3.0,
                        "beta": 1.5,
                    },
                },
            )(),
            type(
                "Entry",
                (),
                {
                    "ticker": "VALUE",
                    "score": 0.05,
                    "metrics": {
                        "momentum_30d": 0.10,
                        "forward_pe": 8.0,
                        "price_to_book": 0.8,
                        "earnings_quarterly_growth": 0.35,
                        "dividend_yield": 0.08,
                        "profit_margins": 0.25,
                        "debt_to_equity": 0.4,
                        "beta": 0.8,
                    },
                },
            )(),
        ]

        result = recommend_portfolio(["AAPL", "VALUE"], top_n=2, backtest_days=0)

    assert result.ranked_candidates[0][0] == "VALUE"
    assert result.ranked_candidates[1][0] == "AAPL"


def test_recommend_portfolio_uses_holdings_and_price_levels() -> None:
    with patch("investmentops.discovery.discover") as mock_discover:
        mock_discover.return_value = [
            type(
                "Entry",
                (),
                {
                    "ticker": "AAPL",
                    "score": 0.12,
                    "metrics": {
                        "current_price": 200.0,
                        "target_mean_price": 150.0,
                    },
                },
            )(),
            type(
                "Entry",
                (),
                {
                    "ticker": "MSFT",
                    "score": 0.07,
                    "metrics": {
                        "current_price": 100.0,
                        "target_mean_price": 130.0,
                    },
                },
            )(),
        ]

        result = recommend_portfolio(
            ["AAPL", "MSFT"],
            portfolio=PortfolioProfile(
                cash=5000.0,
                risk_profile="balanced",
                positions=(PortfolioPosition(ticker="AAPL", shares=10.0, average_cost=150.0),),
            ),
            top_n=2,
            backtest_days=30,
        )

    assert result.holdings_tickers == ("AAPL",)
    assert result.actions[0].ticker == "AAPL"
    assert result.actions[0].action == "sell"
    assert result.actions[0].buy_price == 142.5
    assert result.actions[0].sell_price == 157.5
    assert result.actions[1].ticker == "MSFT"
    assert result.actions[1].action == "buy"
    assert result.actions[1].suggested_shares is not None


def test_recommend_portfolio_waits_when_target_price_is_missing() -> None:
    with patch("investmentops.discovery.discover") as mock_discover:
        mock_discover.return_value = [
            type(
                "Entry",
                (),
                {
                    "ticker": "AAPL",
                    "score": 0.12,
                    "metrics": {
                        "current_price": 200.0,
                    },
                },
            )(),
        ]

        result = recommend_portfolio(
            ["AAPL"],
            portfolio=PortfolioProfile(
                cash=5000.0,
                risk_profile="balanced",
                positions=(),
            ),
            top_n=1,
            backtest_days=30,
        )

    assert result.actions[0].action == "wait"
    assert result.actions[0].buy_price is None
    assert result.actions[0].sell_price is None
    assert result.actions[0].suggested_shares is None


def test_recommend_portfolio_invokes_portfolio_ai_summary_when_requested() -> None:
    with patch("investmentops.discovery.discover") as mock_discover, patch(
        "investmentops.core.orchestrator._summarize_portfolio_with_ai",
        return_value="AI assisted summary",
    ) as mock_summary:
        mock_discover.return_value = [
            type(
                "Entry",
                (),
                {
                    "ticker": "AAPL",
                    "score": 0.12,
                    "metrics": {"current_price": 200.0, "target_mean_price": 150.0},
                },
            )(),
        ]

        result = recommend_portfolio(
            ["AAPL"],
            portfolio=PortfolioProfile(
                cash=5000.0,
                risk_profile="balanced",
                positions=(PortfolioPosition(ticker="AAPL", shares=10.0, average_cost=150.0),),
            ),
            top_n=1,
            backtest_days=30,
            use_ai_summary=True,
        )

    mock_summary.assert_called_once()
    assert result.ai_summary == "AI assisted summary"


def test_recommend_portfolio_passes_full_universe_to_ai_summary() -> None:
    with patch("investmentops.discovery.discover") as mock_discover, patch(
        "investmentops.core.orchestrator._summarize_portfolio_with_ai",
        return_value="AI assisted summary",
    ) as mock_summary:
        mock_discover.return_value = [
            type(
                "Entry",
                (),
                {"ticker": "AAPL", "score": 0.12, "metrics": {"current_price": 200.0}},
            )(),
            type(
                "Entry",
                (),
                {"ticker": "MSFT", "score": 0.07, "metrics": {"current_price": 100.0}},
            )(),
        ]

        result = recommend_portfolio(
            ["AAPL", "MSFT"],
            portfolio=PortfolioProfile(
                cash=0.0,
                risk_profile="balanced",
                positions=(),
            ),
            top_n=1,
            backtest_days=30,
            use_ai_summary=True,
        )

    mock_discover.assert_called_once_with(
        ["AAPL", "MSFT"],
        config=None,
        top_n=None,
        backtest_days=None,
    )
    mock_summary.assert_called_once()
    selected_arg = mock_summary.call_args.kwargs["selected"]
    assert len(selected_arg) == 2
    assert selected_arg[0].ticker == "AAPL"
    assert selected_arg[1].ticker == "MSFT"
    assert result.ai_summary == "AI assisted summary"


def test_portfolio_summary_payload_includes_target_prices_and_backtest_info() -> None:
    from investmentops.core.orchestrator import _summarize_portfolio_with_ai

    class DummyProvider:
        def __init__(self) -> None:
            self.calls: list[tuple[str, dict[str, Any] | None]] = []

        def complete(self, prompt: str, data: dict[str, Any] | None = None):
            self.calls.append((prompt, data))
            return type("R", (), {"content": "OK"})()

    dummy_provider = DummyProvider()
    with patch("investmentops.core.orchestrator.build_ai_provider", return_value=dummy_provider):
        _summarize_portfolio_with_ai(
            selected=(
                type(
                    "Entry",
                    (),
                    {
                        "ticker": "AAPL",
                        "score": 0.12,
                        "metrics": {"current_price": 200.0, "target_mean_price": 150.0},
                        "backtest_return": 0.1,
                    },
                )(),
            ),
            ranked_candidates=(("AAPL", 0.12),),
            actions=(
                PortfolioAction(
                    ticker="AAPL",
                    held_shares=10.0,
                    average_cost=150.0,
                    market_value=2000.0,
                    unrealized_pnl=500.0,
                    unrealized_pnl_pct=0.25,
                    action="sell",
                    current_price=200.0,
                    target_price=150.0,
                    buy_price=142.5,
                    sell_price=157.5,
                    suggested_shares=0,
                    reason="El precio supera el objetivo.",
                ),
            ),
            portfolio_cash=5000.0,
            risk_profile="balanced",
            cash_buffer=0.0,
            portfolio_value=7000.0,
            positions=(PortfolioPosition(ticker="AAPL", shares=10.0, average_cost=150.0),),
            holdings_list=("AAPL",),
            config={"agents": {"portfolio": "default"}, "ai_providers": {"default": {"provider": "deepseek"}}},
        )

    assert len(dummy_provider.calls) == 1
    _, payload = dummy_provider.calls[0]
    assert payload is not None
    candidate = payload["ranked_candidates"][0]
    assert candidate["target_price"] == 150.0
    assert candidate["backtest_return"] == 0.1
    assert "target prices" not in payload["analysis_context"]["missing_sections"]
    assert "cash_buffer" in payload["analysis_context"]["available_sections"]
    assert candidate["available_metrics"] == ["current_price", "target_price", "backtest_return"]
    assert "momentum_7d" in candidate["missing_metrics"]
    assert "volume_spike" in candidate["missing_metrics"]


def test_portfolio_summary_payload_marks_missing_metric_sections() -> None:
    from investmentops.core.orchestrator import _summarize_portfolio_with_ai

    class DummyProvider:
        def __init__(self) -> None:
            self.calls: list[tuple[str, dict[str, Any] | None]] = []

        def complete(self, prompt: str, data: dict[str, Any] | None = None):
            self.calls.append((prompt, data))
            return type("R", (), {"content": "OK"})()

    dummy_provider = DummyProvider()
    with patch("investmentops.core.orchestrator.build_ai_provider", return_value=dummy_provider):
        _summarize_portfolio_with_ai(
            selected=(
                type(
                    "Entry",
                    (),
                    {
                        "ticker": "AAPL",
                        "score": 0.12,
                        "metrics": {"current_price": 200.0},
                        "backtest_return": None,
                    },
                )(),
            ),
            ranked_candidates=(("AAPL", 0.12),),
            actions=(
                PortfolioAction(
                    ticker="AAPL",
                    held_shares=0.0,
                    average_cost=None,
                    market_value=None,
                    unrealized_pnl=None,
                    unrealized_pnl_pct=None,
                    action="wait",
                    current_price=200.0,
                    target_price=None,
                    buy_price=None,
                    sell_price=None,
                    suggested_shares=None,
                    reason="Datos incompletos.",
                ),
            ),
            portfolio_cash=5000.0,
            risk_profile="balanced",
            cash_buffer=0.0,
            portfolio_value=5000.0,
            positions=(),
            holdings_list=(),
            config={"agents": {"portfolio": "default"}, "ai_providers": {"default": {"provider": "deepseek"}}},
        )

    assert len(dummy_provider.calls) == 1
    _, payload = dummy_provider.calls[0]
    assert payload is not None
    assert "target prices" in payload["analysis_context"]["missing_sections"]
    assert "momentum data" in payload["analysis_context"]["missing_sections"]
    assert "volume spike data" in payload["analysis_context"]["missing_sections"]


def test_portfolio_summary_payload_includes_universe_fields() -> None:
    from investmentops.core.orchestrator import _summarize_portfolio_with_ai

    class DummyProvider:
        def __init__(self) -> None:
            self.calls: list[tuple[str, dict[str, Any] | None]] = []

        def complete(self, prompt: str, data: dict[str, Any] | None = None):
            self.calls.append((prompt, data))
            return type("R", (), {"content": "OK"})()

    dummy_provider = DummyProvider()
    with patch("investmentops.core.orchestrator.build_ai_provider", return_value=dummy_provider):
        _summarize_portfolio_with_ai(
            selected=(
                type(
                    "Entry",
                    (),
                    {
                        "ticker": "AAPL",
                        "score": 0.12,
                        "metrics": {"current_price": 200.0, "target_mean_price": 150.0},
                        "backtest_return": 0.1,
                    },
                )(),
            ),
            ranked_candidates=(("AAPL", 0.12),),
            actions=(),
            portfolio_cash=5000.0,
            risk_profile="balanced",
            cash_buffer=0.0,
            portfolio_value=7000.0,
            positions=(),
            holdings_list=(),
            config={"agents": {"portfolio": "default"}, "ai_providers": {"default": {"provider": "deepseek"}}},
        )

    _, payload = dummy_provider.calls[0]
    assert payload is not None
    assert payload["universe_size"] == 1
    assert isinstance(payload["universe"], list)
    assert payload["universe"][0]["ticker"] == "AAPL"
    assert payload["universe"][0]["available_metrics"] == ["current_price", "target_price", "backtest_return"]


def test_format_portfolio_recommendation_renders_summary() -> None:
    recommendation = PortfolioRecommendation(
        portfolio_tickers=("AAPL", "MSFT"),
        ranked_candidates=(("AAPL", 0.12), ("MSFT", 0.07)),
        recommendation="buy",
        rationale="Se recomienda priorizar el cuello de botella de momentum.",
        cash=2500.0,
        risk_profile="balanced",
    )

    text = format_portfolio_recommendation(recommendation)

    assert "Recomendación final: BUY" in text
    assert "AAPL" in text
