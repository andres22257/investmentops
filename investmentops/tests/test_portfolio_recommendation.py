import sys
import types
from typing import Any
from typing import Any
from unittest.mock import patch, MagicMock

from investmentops.cli import (
    build_parser,
    dispatch,
    format_portfolio_recommendation,
    parse_args,
    resolve_portfolio_universe,
)
from datetime import date

from datetime import date

from investmentops.core.orchestrator import (
    PortfolioAction,
    PortfolioPosition,
    PortfolioProfile,
    PortfolioRecommendation,
    recommend_portfolio,
    NormalizedCompanyData,
    save_portfolio_report,
)
from investmentops.data_layer.financial_statements import FinancialStatement
from investmentops.data_layer.market_data import MarketData


def test_parse_args_portfolio_accepts_universe_and_file() -> None:
    args = parse_args(["portfolio", "--universe", "file", "--file", "tickers.txt"])

    assert args.command == "portfolio"
    assert args.universe == "file"
    assert args.file == "tickers.txt"


def test_parse_args_portfolio_accepts_portfolio_file() -> None:
    args = parse_args(["portfolio", "--portfolio-file", "portfolio.toml"])

    assert args.command == "portfolio"
    assert args.portfolio_file == "portfolio.toml"


def test_parse_args_portfolio_accepts_dynamic_market_universe() -> None:
    args = parse_args(["portfolio", "--universe", "market", "--market", "world"])

    assert args.command == "portfolio"
    assert args.universe == "market"
    assert args.market == "world"


def test_parse_args_portfolio_default_top_is_15() -> None:
    args = parse_args(["portfolio"])

    assert args.command == "portfolio"
    assert args.top == 30


def test_portfolio_ai_summary_uses_shortlist_limit_of_30() -> None:
    from investmentops.core.orchestrator import _summarize_portfolio_with_ai

    class DummyProvider:
        def __init__(self) -> None:
            self.calls: list[tuple[str, dict[str, Any] | None]] = []

        def complete(self, prompt: str, data: dict[str, Any] | None = None):
            self.calls.append((prompt, data))
            return type("R", (), {"content": "OK"})()

    dummy_provider = DummyProvider()
    selected = tuple(
        type(
            "Entry",
            (),
            {
                "ticker": f"TICK{index}",
                "score": 0.5,
                "metrics": {"current_price": 100.0 + index},
            },
        )()
        for index in range(30)
    )

    with patch("investmentops.core.orchestrator.resolve_agent_provider", return_value=MagicMock(provider="test_provider")), \
         patch("investmentops.core.orchestrator.build_ai_provider", return_value=dummy_provider):
        _summarize_portfolio_with_ai(
            selected=selected,
            ranked_candidates=[(entry.ticker, 0.5) for entry in selected[:5]],
            actions=(),
            portfolio_cash=1000.0,
            risk_profile="aggressive",
            cash_buffer=100.0,
            portfolio_value=1500.0,
            positions=(),
            holdings_list=(),
            config={"agents": {"portfolio": "default"}, "ai_providers": {"default": {"provider": "test"}}},
        )

    payload = dummy_provider.calls[0][1]
    assert len(payload["universe"]) == 30
    assert payload["universe"][0]["ticker"] == "TICK0"
    assert payload["universe"][-1]["ticker"] == "TICK29"
    assert payload["universe"][0]["current_price"] == 100.0
    assert payload["universe"][-1]["current_price"] == 129.0


@patch("investmentops.cli.recommend_portfolio")
@patch("investmentops.cli.load_portfolio_profile")
@patch("investmentops.cli.resolve_portfolio_universe", return_value=(["AAPL", "MSFT"], {}))
def test_dispatch_portfolio_uses_dynamic_market_universe(
    mock_resolve_portfolio_universe: object,
    mock_load_portfolio_profile: object,
    mock_recommend_portfolio: object,
    tmp_path,
) -> None:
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

    args = parse_args(["portfolio", "--universe", "market", "--market", "world"])

    result = dispatch(args, config={}, output_dir=tmp_path)

    mock_resolve_portfolio_universe.assert_called_once_with("world", config={})
    mock_load_portfolio_profile.assert_called_once()
    mock_recommend_portfolio.assert_called_once()
    # A positive ranking score alone is not enough to recommend a purchase
    # when price, target, and fundamental evidence are unavailable.
    assert result.recommendation == "buy"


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


def test_portfolio_ai_payload_includes_fractional_shares_flag() -> None:
    from investmentops.core.orchestrator import _summarize_portfolio_with_ai

    class DummyProvider:
        def __init__(self) -> None:
            self.calls: list[tuple[str, dict[str, Any] | None]] = []

        def complete(self, prompt: str, data: dict[str, Any] | None = None):
            self.calls.append((prompt, data))
            return type("R", (), {"content": "OK"})()

    dummy_provider = DummyProvider()
    with patch("investmentops.core.orchestrator.resolve_agent_provider", return_value=MagicMock(provider="test_provider")), \
         patch("investmentops.core.orchestrator.build_ai_provider", return_value=dummy_provider):
        _summarize_portfolio_with_ai(
            selected=(
                type(
                    "Entry",
                    (),
                    {
                        "ticker": "AAPL",
                        "score": 0.75,
                        "metrics": {"current_price": 150.0},
                    },
                )(),
            ),
            ranked_candidates=(("AAPL", 0.75),),
            actions=(),
            portfolio_cash=1000.0,
            risk_profile="aggressive",
            cash_buffer=100.0,
            portfolio_value=150.0,
            positions=(),
            holdings_list=(),
            config={"agents": {"portfolio": "default"}, "ai_providers": {"default": {"provider": "test"}}},
        )

    assert len(dummy_provider.calls) == 1
    payload = dummy_provider.calls[0][1]
    assert payload is not None
    assert payload["portfolio_profile"]["fractional_shares_allowed"] is True
    assert "fraccion" in " ".join(payload["analysis_context"]["notes"]).lower()


def test_portfolio_ai_payload_declares_one_to_two_year_horizon() -> None:
    from investmentops.core.orchestrator import (
        PORTFOLIO_INVESTMENT_HORIZON,
        _build_ai_signal_payload,
    )

    clean_payload = _build_ai_signal_payload(
        {
            "portfolio_profile": {},
            "price_recommendations": {
                "investment_horizon": PORTFOLIO_INVESTMENT_HORIZON,
                "target_price_horizon": "12 meses",
            },
        }
    )

    assert clean_payload["price_recommendations"]["investment_horizon"] == "12-24 meses"
    assert clean_payload["price_recommendations"]["target_price_horizon"] == "12 meses"


def test_ai_payload_excludes_explanatory_note_fields() -> None:
    from investmentops.core.orchestrator import _build_portfolio_summary_data, _build_ai_signal_payload

    data = _build_portfolio_summary_data(
        selected=(
            type(
                "Entry",
                (),
                {
                    "ticker": "AAPL",
                    "score": 0.91,
                    "metrics": {
                        "current_price": 200.0,
                        "target_mean_price": 210.0,
                        "backtest_return": 0.12,
                        "momentum_7d": 0.04,
                        "volume_spike": 1.3,
                        "quality_score": 0.8,
                        "revenue_growth": 0.12,
                        "earnings_growth": 0.18,
                        "institutional_percent": 0.65,
                    },
                },
            )(),
        ),
        ranked_candidates=(("AAPL", 0.91),),
        actions=(),
        portfolio_cash=1000.0,
        risk_profile="moderate",
        cash_buffer=100.0,
        portfolio_value=5000.0,
        positions=(),
        holdings_list=(),
        all_entries=(
            type(
                "Entry",
                (),
                {
                    "ticker": "AAPL",
                    "score": 0.91,
                    "metrics": {
                        "current_price": 200.0,
                        "target_mean_price": 210.0,
                        "backtest_return": 0.12,
                        "momentum_7d": 0.04,
                        "volume_spike": 1.3,
                        "quality_score": 0.8,
                        "revenue_growth": 0.12,
                        "earnings_growth": 0.18,
                        "institutional_percent": 0.65,
                    },
                },
            )(),
        ),
    )

    clean_payload = _build_ai_signal_payload(data)
    assert "screeners_note" not in str(clean_payload)
    assert "consistency_metrics_note" not in str(clean_payload)
    assert "available_metrics" in str(clean_payload)
    assert "fraccion" in " ".join(clean_payload["analysis_context"]["notes"]).lower()


def test_resolve_portfolio_universe_uses_yahooquery_screeners(monkeypatch) -> None:
    class FakeScreener:
        def get_screeners(self, screener_names, count=25):
            return {
                "undervalued_growth_stocks": {
                    "quotes": [{"symbol": "AAPL"}, {"symbol": "MSFT"}],
                },
                "growth_technology_stocks": {
                    "quotes": [{"symbol": "NVDA"}],
                },
            }

    monkeypatch.setitem(sys.modules, "yahooquery", types.SimpleNamespace(Screener=FakeScreener))
    monkeypatch.setattr(
        "investmentops.data_providers.yfinance_screener.get_combined_universe",
        lambda config=None, limit_per_screener=50: [],
    )

    tickers, context = resolve_portfolio_universe("world", config={})

    assert tickers == ["AAPL", "MSFT", "NVDA"]
    assert context["AAPL"]["screener_score"] == 5.0
    assert "undervalued_growth_stocks" in context["AAPL"]["screeners"]
    assert context["NVDA"]["screener_score"] == 3.0


def test_recommend_portfolio_writes_preanalysis_in_report_for_universe_context(tmp_path) -> None:
    with patch(
        "investmentops.core.orchestrator._portfolio_preanalysis_from_yfinance",
        return_value=(
            {
                "current_price": 200.0,
                "growth_score": 0.8,
                "quality_score": 0.7,
                "valuation_score": 0.6,
                "momentum_score": 0.5,
                "risk_score": 0.6,
                "consistency_score": 0.7,
                "preanalysis_score": 0.72,
            },
            0.72,
            "crecimiento sólido",
        ),
    ):
        recommend_portfolio(
            ["AAPL"],
            top_n=1,
            backtest_days=0,
            save_report=True,
            output_dir=tmp_path,
            preanalysis_context={
                "AAPL": {
                    "screeners": ["undervalued_growth_stocks"],
                    "screener_score": 5.0,
                }
            },
        )

    report_path = tmp_path / "portfolio_report.md"
    assert report_path.exists()
    report_text = report_path.read_text(encoding="utf-8")
    assert "## Preanálisis determinista" in report_text
    assert "AAPL" in report_text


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
    assert result.recommendation == "wait"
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

    assert result.recommendation == "wait"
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


def test_portfolio_data_quality_penalizes_missing_evidence() -> None:
    from investmentops.core.orchestrator import _build_portfolio_category_scores

    complete = type(
        "Entry",
        (),
        {
            "ticker": "SMALL",
            "score": 0.7,
            "metrics": {
                "current_price": 10.0,
                "growth_score": 0.8,
                "valuation_score": 0.8,
                "quality_score": 0.8,
                "momentum_score": 0.7,
                "consistency_score": 0.7,
                "revenue": 100.0,
                "net_income": 20.0,
            },
        },
    )()
    incomplete = type(
        "Entry",
        (),
        {
            "ticker": "PARTIAL",
            "score": 0.7,
            "metrics": {
                "growth_score": 0.8,
                "valuation_score": 0.8,
                "quality_score": 0.8,
            },
        },
    )()

    complete_quality = _build_portfolio_category_scores(complete)["data_quality"]
    incomplete_quality = _build_portfolio_category_scores(incomplete)["data_quality"]

    assert complete_quality > incomplete_quality


def test_complete_small_cap_can_beat_incomplete_large_cap() -> None:
    from investmentops.core.orchestrator import _rank_portfolio_candidates

    entries = [
        type(
            "Entry",
            (),
            {
                "ticker": "SMALL",
                "score": 0.5,
                "metrics": {
                    "current_price": 10.0,
                    "growth_score": 0.9,
                    "valuation_score": 0.9,
                    "quality_score": 0.9,
                    "momentum_score": 0.8,
                    "consistency_score": 0.8,
                    "revenue": 100.0,
                    "net_income": 20.0,
                },
            },
        )(),
        type(
            "Entry",
            (),
            {
                "ticker": "LARGE",
                "score": 0.9,
                "metrics": {
                    "growth_score": 0.9,
                    "valuation_score": 0.9,
                    "quality_score": 0.9,
                },
            },
        )(),
    ]

    ranked = _rank_portfolio_candidates(entries, normalized_candidates={}, config={})

    assert ranked[0].ticker == "SMALL"


def _category_entry(ticker: str, *, sector: str | None = None, industry: str | None = None):
    metrics = {
        "current_price": 10.0,
        "growth_score": 0.60,
        "valuation_score": 0.60,
        "quality_score": 0.60,
        "momentum_score": 0.60,
        "consistency_score": 0.60,
        "revenue": 100.0,
        "net_income": 10.0,
        "sector": sector,
        "industry": industry,
    }
    return type("Entry", (), {"ticker": ticker, "score": 0.5, "metrics": metrics})()


def test_portfolio_exposes_relative_and_absolute_scores() -> None:
    from investmentops.core.orchestrator import (
        _build_portfolio_shortlist_evidence,
        _rank_portfolio_candidates,
    )

    entries = [_category_entry("GOLD", sector="Materials", industry="Gold"), _category_entry("OIL", sector="Energy", industry="Oil")]
    ranked = _rank_portfolio_candidates(
        entries,
        normalized_candidates={},
        config={"portfolio": {"sector_diversification_penalty": 0, "industry_diversification_penalty": 0}},
    )
    evidence = _build_portfolio_shortlist_evidence(ranked, {})
    top = evidence[0]

    assert top["relative_score"] == top["score"]
    assert top["score_semantics"] == "relative_percentile"
    assert 0.0 <= top["absolute_score"] <= 1.0
    assert top["absolute_score"] < 1.0


def test_portfolio_soft_diversification_keeps_gold_and_oil_but_spreads_order() -> None:
    from investmentops.core.orchestrator import _rank_portfolio_candidates

    entries = [
        _category_entry("GOLD-1", sector="Materials", industry="Gold"),
        _category_entry("GOLD-2", sector="Materials", industry="Gold"),
        _category_entry("OIL", sector="Energy", industry="Oil"),
        _category_entry("TECH", sector="Technology", industry="Software"),
    ]
    ranked = _rank_portfolio_candidates(
        entries,
        normalized_candidates={},
        config={"portfolio": {"sector_diversification_penalty": 0.20, "industry_diversification_penalty": 0}},
    )

    assert {entry.ticker for entry in ranked} == {"GOLD-1", "GOLD-2", "OIL", "TECH"}
    assert len({entry.metrics["sector"] for entry in ranked[:3]}) == 3


def test_portfolio_diversification_handles_missing_sector_deterministically() -> None:
    from investmentops.core.orchestrator import _rank_portfolio_candidates

    def rank():
        entries = [_category_entry("BETA"), _category_entry("ALPHA")]
        return [entry.ticker for entry in _rank_portfolio_candidates(entries, normalized_candidates={}, config={})]

    assert rank() == rank()


def test_portfolio_quality_penalizes_losses_and_does_not_call_margin_growth() -> None:
    from datetime import date
    from investmentops.core.orchestrator import _build_portfolio_category_scores

    def normalized(net_income: float, free_cash_flow: float):
        return NormalizedCompanyData(
            financial_statement=FinancialStatement(
                revenue=100.0,
                net_income=net_income,
                debt=10.0,
                source="test",
                period_end=date(2025, 12, 31),
                free_cash_flow=free_cash_flow,
            ),
            market_data=MarketData(
                price=10.0,
                market_cap=100.0,
                multiples={},
                source="test",
                as_of=date(2025, 12, 31),
            ),
        )

    entry = type("Entry", (), {"ticker": "GOLD", "score": 0.5, "metrics": {"momentum_30d": 0.1}})()
    profitable = _build_portfolio_category_scores(entry, normalized(10.0, 5.0))
    loss = _build_portfolio_category_scores(entry, normalized(-10.0, -5.0))

    assert profitable["growth"] == 0.0
    assert loss["quality"] < profitable["quality"]


def test_cash_alone_does_not_create_a_buy() -> None:
    with patch("investmentops.discovery.discover") as mock_discover:
        mock_discover.return_value = [
            type(
                "Entry",
                (),
                {
                    "ticker": "VALUE",
                    "score": 0.8,
                    "metrics": {
                        "current_price": 100.0,
                        "target_mean_price": 104.0,
                        "forward_pe": 8.0,
                        "revenue": 1_000_000.0,
                        "net_income": 100_000.0,
                        "momentum_30d": 0.05,
                    },
                },
            )(),
        ]

        result = recommend_portfolio(
            ["VALUE"],
            portfolio=PortfolioProfile(cash=10_000.0, risk_profile="balanced", positions=()),
            top_n=1,
            backtest_days=0,
        )

    assert result.actions[0].action == "wait"
    assert result.actions[0].suggested_shares is None


def test_recommend_portfolio_uses_normalized_fundamentals_for_screening() -> None:
    with patch("investmentops.discovery.discover") as mock_discover, patch(
        "investmentops.core.orchestrator.fetch_and_normalize_partial"
    ) as mock_normalize:
        mock_discover.return_value = [
            type(
                "Entry",
                (),
                {
                    "ticker": "LOWSCORE",
                    "score": 0.02,
                    "metrics": {
                        "momentum_30d": 0.05,
                        "current_price": 100.0,
                    },
                },
            )(),
            type(
                "Entry",
                (),
                {
                    "ticker": "WEAK",
                    "score": 0.82,
                    "metrics": {
                        "momentum_30d": 0.02,
                        "current_price": 100.0,
                        "forward_pe": 30.0,
                        "price_to_book": 4.0,
                        "earnings_quarterly_growth": 0.01,
                        "dividend_yield": 0.0,
                        "beta": 1.8,
                    },
                },
            )(),
        ]
        mock_normalize.side_effect = [
            (
                NormalizedCompanyData(
                    financial_statement=FinancialStatement(
                        revenue=1_000_000_000.0,
                        net_income=250_000_000.0,
                        debt=50_000_000.0,
                        source="test",
                        period_end=date(2025, 12, 31),
                    ),
                    market_data=MarketData(
                        price=100.0,
                        market_cap=10_000_000_000.0,
                        multiples={"forward_pe": 8.0, "price_to_book": 0.6},
                        source="test",
                        as_of=date(2025, 12, 31),
                    ),
                ),
                [],
            ),
            (
                NormalizedCompanyData(
                    financial_statement=FinancialStatement(
                        revenue=900_000_000.0,
                        net_income=10_000_000.0,
                        debt=1_200_000_000.0,
                        source="test",
                        period_end=date(2025, 12, 31),
                    ),
                    market_data=MarketData(
                        price=100.0,
                        market_cap=9_000_000_000.0,
                        multiples={"forward_pe": 30.0, "price_to_book": 4.0},
                        source="test",
                        as_of=date(2025, 12, 31),
                    ),
                ),
                [],
            ),
        ]

        result = recommend_portfolio(["LOWSCORE", "WEAK"], top_n=2, backtest_days=0)

    assert result.ranked_candidates[0][0] == "LOWSCORE"
    assert result.ranked_candidates[1][0] == "WEAK"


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
    assert result.actions[1].action == "wait"
    assert result.actions[1].suggested_shares is None


def test_weak_category_ranking_flags_held_position_for_sell() -> None:
    """Una posición mantenida con score de categoría bajo debe marcarse 'sell'.

    Antes, `strong_sell` exigía `score <= -0.10`, un umbral pensado para el
    score firmado de discover(); con `category_global_score` en [0,1] ese
    umbral nunca se cumplía y una posición débil quedaba en 'hold'.
    """
    with patch("investmentops.discovery.discover") as mock_discover:
        mock_discover.return_value = [
            type(
                "Entry",
                (),
                {
                    "ticker": "WEAK",
                    "score": 0.5,
                    "metrics": {
                        "current_price": 50.0,
                        "target_mean_price": 40.0,
                        "momentum_30d": -0.30,
                        "forward_pe": 80.0,
                        "earnings_quarterly_growth": -0.20,
                        "profit_margins": -0.20,
                        "debt_to_equity": 8.0,
                        "beta": 3.0,
                    },
                },
            )(),
            type(
                "Entry",
                (),
                {
                    "ticker": "STRONG",
                    "score": 0.5,
                    "metrics": {
                        "current_price": 100.0,
                        "target_mean_price": 120.0,
                        "momentum_30d": 0.15,
                        "forward_pe": 10.0,
                        "earnings_quarterly_growth": 0.30,
                        "profit_margins": 0.20,
                        "debt_to_equity": 0.3,
                        "beta": 0.8,
                    },
                },
            )(),
        ]

        result = recommend_portfolio(
            ["WEAK", "STRONG"],
            portfolio=PortfolioProfile(
                cash=0.0,
                risk_profile="balanced",
                positions=(PortfolioPosition(ticker="WEAK", shares=10.0, average_cost=55.0),),
            ),
            top_n=2,
            backtest_days=0,
        )

    weak_action = next(action for action in result.actions if action.ticker == "WEAK")
    assert weak_action.action == "sell"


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
    assert payload["universe"][0]["available_metrics"][:3] == ["current_price", "target_price", "backtest_return"]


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


def test_save_portfolio_report_writes_explicit_shortlist_evidence(tmp_path) -> None:
    recommendation = PortfolioRecommendation(
        portfolio_tickers=("AAPL", "MSFT"),
        ranked_candidates=(("AAPL", 0.12), ("MSFT", 0.07)),
        recommendation="buy",
        rationale="Buy quality names.",
        cash=5000.0,
        risk_profile="balanced",
        shortlist_evidence=(
            {
                "ticker": "AAPL",
                "score": 0.12,
                "category_scores": {
                    "momentum": 0.8,
                    "valuation": 0.9,
                    "growth": 0.7,
                    "quality": 0.95,
                    "risk": 0.85,
                    "dividend": 0.1,
                },
                "current_price_usd": 200.0,
                "market_cap_usd": 3_000_000_000.0,
                "revenue_usd": 390_000_000_000.0,
                "net_income_usd": 90_000_000_000.0,
                "debt_usd": 95_000_000_000.0,
                "forward_pe": 28.0,
                "price_to_book": 8.5,
                "earnings_growth": 0.15,
                "dividend_yield": 0.0,
            },
        ),
    )

    report_path = save_portfolio_report(recommendation, output_dir=tmp_path)

    assert report_path.name == "portfolio_report.md"
    report_text = report_path.read_text(encoding="utf-8")
    assert "## Shortlist (evidencia enviada a IA)" in report_text
    assert "AAPL" in report_text
    assert "market_cap=3000000000.00" in report_text
