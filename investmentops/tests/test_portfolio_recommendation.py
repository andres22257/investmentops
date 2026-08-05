from unittest.mock import patch

from investmentops.cli import build_parser, dispatch, format_portfolio_recommendation, parse_args
from investmentops.core.orchestrator import PortfolioPosition, PortfolioProfile, PortfolioRecommendation, recommend_portfolio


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
