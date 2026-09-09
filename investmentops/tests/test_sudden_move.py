"""Tests para la detección de subidas repentinas y su explicación."""

import sys
from datetime import datetime, timezone
from types import SimpleNamespace

from investmentops.analysis_engines.sudden_move import (
    detect_sudden_surge,
    explain_surge,
)


# ---------------------------------------------------------------------------
# detect_sudden_surge (puro)
# ---------------------------------------------------------------------------

def test_detect_surge_single_day_within_window():
    closes = [10.0, 10.0, 10.0, 10.0, 10.0, 11.2]  # +12% en el último día
    result = detect_sudden_surge(closes, threshold=0.08, lookback_days=5)
    assert result["detected"] is True
    assert round(result["surge_pct"], 6) == 0.12
    assert result["spread_days"] == 1


def test_detect_surge_not_triggered_without_move():
    closes = [10.0, 9.9, 10.0, 9.8, 10.1, 10.0]
    result = detect_sudden_surge(closes, threshold=0.08, lookback_days=5)
    assert result["detected"] is False


def test_detect_surge_spread_over_three_days():
    # Ningún día individual supera 8%, pero el acumulado de 3 días sí (10.0 -> 10.85).
    closes = [10.0, 10.0, 10.0, 10.3, 10.5, 10.85]
    result = detect_sudden_surge(closes, threshold=0.08, lookback_days=5)
    assert result["detected"] is True
    assert result["spread_days"] == 3


def test_detect_surge_ignores_move_outside_window():
    closes = [10.0, 11.5, 11.5, 11.5, 11.5, 11.5, 11.5]
    result = detect_sudden_surge(closes, threshold=0.08, lookback_days=3)
    assert result["detected"] is False


def test_detect_surge_reports_change_since_surge():
    closes = [10.0, 10.0, 10.0, 11.0, 10.6]  # +10% y luego -3.6%
    result = detect_sudden_surge(closes, threshold=0.08, lookback_days=5)
    assert result["detected"] is True
    assert result["change_since_surge"] < 0


# ---------------------------------------------------------------------------
# explain_surge (puro)
# ---------------------------------------------------------------------------

def test_explain_surge_earnings_holds():
    evidence = {
        "company_news_titles": ["Company beats earnings, profit jumps"],
        "sector_news_titles": [],
        "sec_forms": [],
        "material_8k": False,
        "guidance_change": None,
        "volume_spike": 1.5,
    }
    result = explain_surge(evidence)
    assert result["explained"] is True
    assert result["recommendation"] == "MANTENER"


def test_explain_surge_without_catalyst_does_not_panic_sell():
    evidence = {
        "company_news_titles": [],
        "sector_news_titles": [],
        "sec_forms": [],
        "material_8k": False,
        "guidance_change": None,
        "volume_spike": 3.0,
    }
    result = explain_surge(evidence)
    assert result["explained"] is False
    assert result["recommendation"] == "MANTENER"
    assert result["confidence"] == "Baja"


def test_explain_surge_guidance_down_sells():
    evidence = {
        "company_news_titles": [],
        "sector_news_titles": [],
        "sec_forms": [],
        "material_8k": False,
        "guidance_change": "down",
        "volume_spike": 1.2,
    }
    result = explain_surge(evidence)
    assert result["explained"] is True
    assert result["positive"] is False
    assert result["recommendation"] == "VENDER"


def test_explain_surge_reversal_overrides_explanation():
    evidence = {
        "company_news_titles": ["Company beats earnings"],
        "sector_news_titles": [],
        "sec_forms": [],
        "material_8k": False,
        "guidance_change": None,
        "volume_spike": 1.5,
    }
    result = explain_surge(evidence, change_since_surge=-0.05)
    assert result["recommendation"] == "REVISAR"
    assert "sin forzar una venta" in result["reasoning"]


def test_explain_surge_moderate_pullback_keeps_position():
    evidence = {
        "company_news_titles": [],
        "sector_news_titles": [],
        "sec_forms": [],
        "material_8k": False,
        "guidance_change": None,
        "volume_spike": 1.2,
    }
    result = explain_surge(evidence, change_since_surge=-0.03)
    assert result["recommendation"] == "MANTENER"
    assert result["reversing"] is False


def test_explain_surge_material_8k_holds():
    evidence = {
        "company_news_titles": [],
        "sector_news_titles": [],
        "sec_forms": ["8-K (2026-08-20)"],
        "material_8k": True,
        "guidance_change": None,
        "volume_spike": 2.5,
    }
    result = explain_surge(evidence)
    assert result["explained"] is True
    assert result["recommendation"] == "MANTENER"


# ---------------------------------------------------------------------------
# Integración con review_portfolio (sin red)
# ---------------------------------------------------------------------------

class _DummyTicker:
    def __init__(self, price: float) -> None:
        self._price = price

    @property
    def info(self) -> dict[str, float]:
        return {"currentPrice": self._price}


def test_review_portfolio_renders_sudden_move_section(tmp_path, monkeypatch):
    from investmentops.core.orchestrator import review_portfolio
    from investmentops.core.research_result import ResearchResult
    from investmentops.data_layer.domain import Company
    from investmentops.data_layer.portfolio import PortfolioPosition, PortfolioProfile

    monkeypatch.setattr(
        "investmentops.core.orchestrator.investigate",
        lambda ticker, config=None: ResearchResult(
            company=Company(ticker="AAPL", name="AAPL", sector=None, market=None),
            analysis_results=[],
            failures=[],
            generated_at=datetime.now(timezone.utc),
            price_statistics=None,
        ),
    )
    monkeypatch.setattr(
        "investmentops.analysis_engines.sudden_move.analyze_sudden_move",
        lambda ticker, config=None: {
            "ticker": ticker,
            "detected": True,
            "surge_pct": 0.12,
            "spread_days": 1,
            "surge_date": "2026-08-20",
            "change_since_surge": -0.01,
            "volume_spike": 3.2,
            "recommendation": "VENDER",
            "confidence": "Alta",
            "reasoning": "Subida sin explicación lógica: probable desliz.",
            "action": "Vender la posición completa.",
            "explanation": {"reason": None},
            "evidence": {
                "company_news_titles": [],
                "sec_forms": [],
            },
        },
    )
    monkeypatch.setattr(
        "investmentops.core.orchestrator._summarize_review_with_ai",
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        "investmentops.core.orchestrator.fetch_and_normalize_news",
        lambda ticker, config=None: [],
    )
    monkeypatch.setattr(
        "investmentops.core.orchestrator._fetch_sector_news",
        lambda ticker, max_news=3: [],
    )
    monkeypatch.setitem(
        sys.modules,
        "yfinance",
        SimpleNamespace(Ticker=lambda ticker: _DummyTicker(110.0)),
    )

    report_path = review_portfolio(
        PortfolioProfile(
            cash=5000.0,
            risk_profile="balanced",
            positions=(PortfolioPosition(ticker="AAPL", shares=10.0, average_cost=100.0),),
        ),
        output_dir=tmp_path,
    )

    content = report_path.read_text(encoding="utf-8")
    assert "Subida Repentina Detectada" in content
    assert "Salto máximo reciente: +12.0%" in content
    assert "**Estado:** MANTENER" in content
