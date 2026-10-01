from datetime import datetime, timezone
from types import SimpleNamespace
from pathlib import Path
import sys

from investmentops.analysis_engines.contracts import AnalysisProvenance, AnalysisResult
from investmentops.core.orchestrator import review_portfolio
from investmentops.core import orchestrator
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


def _review_with_pnl(tmp_path, monkeypatch, pnl_pct, *, quality_score=None, current_price=True):
    metrics = {"quality_score": quality_score} if quality_score is not None else {}
    result = ResearchResult(
        company=Company(ticker="TEST", name="TEST", sector="Technology", market=None),
        analysis_results=[SimpleNamespace(analysis_id="quality", supporting_metrics=metrics, findings=[])],
        failures=[],
        generated_at=datetime.now(),
        price_statistics=None,
    )
    monkeypatch.setattr(orchestrator, "investigate", lambda ticker, config=None: result)
    monkeypatch.setattr(orchestrator, "fetch_and_normalize_news", lambda ticker, config=None: [])
    monkeypatch.setattr(orchestrator, "_fetch_sector_news", lambda ticker, max_news=3: [])
    monkeypatch.setattr(orchestrator, "_summarize_review_with_ai", lambda *args, **kwargs: None)
    monkeypatch.setattr("investmentops.analysis_engines.sudden_move.analyze_sudden_move", lambda ticker, config=None: {})

    class DummyTicker:
        @property
        def info(self):
            return {"currentPrice": 100.0} if current_price else {}

    monkeypatch.setitem(sys.modules, "yfinance", SimpleNamespace(Ticker=lambda ticker: DummyTicker()))
    average_cost = 100.0 / (1.0 + pnl_pct / 100.0) if current_price else 100.0
    return review_portfolio(
        PortfolioProfile(cash=1000.0, risk_profile="balanced", positions=(PortfolioPosition("TEST", 1.0, average_cost),)),
        output_dir=tmp_path,
    ).read_text(encoding="utf-8")


def test_review_loss_threshold_does_not_trigger_at_minus_9_99(tmp_path, monkeypatch):
    content = _review_with_pnl(tmp_path, monkeypatch, -9.99, quality_score=0.8)
    assert "**Estado:** MANTENER" in content
    assert "Umbral de revisión activado" not in content
    assert "No hay noticias recientes disponibles" in content


def test_review_loss_threshold_triggers_at_minus_10_without_sale(tmp_path, monkeypatch):
    content = _review_with_pnl(tmp_path, monkeypatch, -10.0, quality_score=0.8)
    assert "**Estado:** REVISAR" in content
    assert "Umbral de revisión activado" in content
    assert "no implica vender automáticamente" in content
    assert "**Cantidad a vender:**" not in content


def test_severe_loss_precedes_positive_fundamentals(tmp_path, monkeypatch):
    content = _review_with_pnl(tmp_path, monkeypatch, -30.0, quality_score=0.8)
    assert "**Estado:** VENDER PARCIALMENTE" in content


def test_missing_price_reviews_with_low_confidence_and_limitation(tmp_path, monkeypatch):
    content = _review_with_pnl(tmp_path, monkeypatch, -10.0, quality_score=0.8, current_price=False)
    assert "**Estado:** REVISAR" in content
    assert "**Confianza (cualitativa):** Baja" in content
    assert "el cálculo de P&L no está disponible" in content


def test_english_news_and_ai_disagreement_remain_contextual(tmp_path, monkeypatch):
    result = _research_result_with_news("Strong growth but market concern about a weak outlook")
    monkeypatch.setattr(orchestrator, "investigate", lambda ticker, config=None: result)
    monkeypatch.setattr(orchestrator, "fetch_and_normalize_news", lambda ticker, config=None: [
        SimpleNamespace(title="Company reports strong growth", published_at="2026-09-30", source="Reuters")
    ])
    monkeypatch.setattr(orchestrator, "_fetch_sector_news", lambda ticker, max_news=3: [
        {"title": "Technology stocks rally", "published_date": "2026-09-30", "source": "Sector News"},
        {"title": "Interest rates pressure technology stocks", "published_date": "2026-09-29", "source": "Macro News"},
    ])
    monkeypatch.setattr(orchestrator, "_summarize_review_with_ai", lambda *args, **kwargs: "TEST IA: VENDER")
    monkeypatch.setattr("investmentops.analysis_engines.sudden_move.analyze_sudden_move", lambda ticker, config=None: {})

    class DummyTicker:
        @property
        def info(self):
            return {"currentPrice": 90.0}

    monkeypatch.setitem(sys.modules, "yfinance", SimpleNamespace(Ticker=lambda ticker: DummyTicker()))
    content = review_portfolio(
        PortfolioProfile(cash=1000.0, risk_profile="balanced", positions=(PortfolioPosition("TEST", 1.0, 100.0),)),
        output_dir=tmp_path,
    ).read_text(encoding="utf-8")

    assert "**Estado:** REVISAR" in content
    assert "Noticias recientes muestran sentimiento positivo." in content
    assert "TEST IA: VENDER" in content
    assert "estado estructurado anterior se calcula con reglas deterministas" in content
    assert "Noticias del Sector" in content
    assert "Noticias Macroeconómicas Relacionadas" in content
