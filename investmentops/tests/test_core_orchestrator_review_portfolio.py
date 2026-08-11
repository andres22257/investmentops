from datetime import datetime, timezone
from types import SimpleNamespace
from pathlib import Path
import sys

from investmentops.analysis_engines.contracts import AnalysisProvenance, AnalysisResult
from investmentops.core.orchestrator import review_portfolio
from investmentops.core.research_result import ResearchResult
from investmentops.data_layer.domain import Company
from investmentops.data_layer.portfolio import PortfolioPosition, PortfolioProfile


class _DummyTicker:
    def __init__(self, price: float) -> None:
        self._price = price

    @property
    def info(self) -> dict[str, float]:
        return {"currentPrice": self._price}


def _news_analysis_result(sentiment_summary: str) -> AnalysisResult:
    return AnalysisResult(
        analysis_id="news_relevance",
        findings=["Se encontraron 1 noticia reciente relevante en los últimos 7 día(s)."],
        supporting_metrics={
            "relevant_news": [
                {
                    "title": "Apple publica resultados sólidos",
                    "summary": sentiment_summary,
                    "source": "Reuters",
                    "published_at": "2026-07-18T09:00:00",
                    "url": "https://example.test/news/1",
                }
            ]
        },
        limitations=[],
        provenance=AnalysisProvenance(
            ai_provider="none",
            ai_model="deterministic",
            generated_at=datetime.now(timezone.utc),
        ),
    )


def _research_result_with_news(summary: str) -> ResearchResult:
    return ResearchResult(
        company=Company(ticker="AAPL", name="AAPL", sector=None, market=None),
        analysis_results=[_news_analysis_result(summary)],
        failures=[],
        generated_at=datetime.now(timezone.utc),
        price_statistics=None,
    )


def test_review_portfolio_includes_news_sentiment_in_report(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "investmentops.core.orchestrator.investigate",
        lambda ticker, config=None: _research_result_with_news("Un informe muy fuerte sobre crecimiento y confianza en el mercado."),
    )

    report_path = review_portfolio(
        PortfolioProfile(
            cash=0.0,
            risk_profile="balanced",
            positions=(PortfolioPosition(ticker="AAPL", shares=10.0, average_cost=100.0),),
        ),
        output_dir=tmp_path,
    )

    content = report_path.read_text(encoding="utf-8")
    assert "Sentimiento estimado del mercado: Positivo." in content
    assert "Noticias recientes muestran sentimiento positivo." in content


def test_review_portfolio_uses_news_sentiment_to_adjust_decision(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "investmentops.core.orchestrator.investigate",
        lambda ticker, config=None: _research_result_with_news("El mercado está pesimista debido a incertidumbre y riesgo."),
    )

    fake_yfinance = SimpleNamespace(
        Ticker=lambda ticker: _DummyTicker(110.0)
    )
    monkeypatch.setitem(sys.modules, "yfinance", fake_yfinance)

    report_path = review_portfolio(
        PortfolioProfile(
            cash=0.0,
            risk_profile="balanced",
            positions=(PortfolioPosition(ticker="AAPL", shares=10.0, average_cost=100.0),),
        ),
        output_dir=tmp_path,
    )

    content = report_path.read_text(encoding="utf-8")
    assert "Noticias recientes muestran sentimiento negativo." in content
    assert "Sentimiento estimado del mercado: Negativo." in content
