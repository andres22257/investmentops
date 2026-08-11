from types import SimpleNamespace
from pathlib import Path
import sys

from investmentops.core.orchestrator import _is_price_entry_ok, review_portfolio
from investmentops.core.research_result import ResearchResult
from investmentops.data_layer.domain import Company
from investmentops.data_layer.portfolio import PortfolioPosition, PortfolioProfile


def test_is_price_entry_ok_by_percentile():
    metrics = {"current_percentile": 96}
    assert not _is_price_entry_ok(metrics)


def test_is_price_entry_ok_by_position_classification():
    metrics = {"position_classification": "VERY_EXPENSIVE"}
    assert not _is_price_entry_ok(metrics)


def test_review_portfolio_marks_unfavourable_entry_and_suggests_wait(tmp_path, monkeypatch):
    # Build a ResearchResult with price_statistics indicating a very high percentile
    ps = SimpleNamespace(
        current_percentile=97,
        position_classification="VERY_EXPENSIVE",
        recommended_buy_price=50.0,
        recommended_sell_price=None,
        price_confidence=None,
        current_price=100.0,
    )
    rr = ResearchResult(
        company=Company(ticker="FAKE", name="FAKE", sector=None, market=None),
        analysis_results=[],
        failures=[],
        generated_at=__import__('datetime').datetime.now(),
        price_statistics=ps,
    )

    # Monkeypatch investigate to return our ResearchResult
    monkeypatch.setattr("investmentops.core.orchestrator.investigate", lambda ticker, config=None: rr)

    # Provide yfinance Ticker replacement to supply a current price
    class _DummyTicker:
        def __init__(self, price: float) -> None:
            self._price = price

        @property
        def info(self) -> dict:
            return {"currentPrice": self._price}

    fake_yfinance = SimpleNamespace(Ticker=lambda ticker: _DummyTicker(100.0))
    monkeypatch.setitem(sys.modules, "yfinance", fake_yfinance)

    report_path = review_portfolio(
        PortfolioProfile(
            cash=0.0,
            risk_profile="balanced",
            positions=(PortfolioPosition(ticker="FAKE", shares=10.0, average_cost=90.0),),
        ),
        output_dir=tmp_path,
    )

    content = report_path.read_text(encoding="utf-8")
    assert "Precio de entrada no favorable" in content or "esperar" in content
