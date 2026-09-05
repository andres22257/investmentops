"""Pruebas de frescura de noticias y auto-investigate (Fase 7B, sin red)."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from investmentops.data_layer.news import News
from investmentops.news_trading import (
    _auto_investigate,
    compress_news_events,
    screen_news_trading,
)


def _news(title, published_at, url):
    return News(
        title=title,
        summary="La empresa firma un acuerdo de demanda de IA.",
        source="fmp",
        published_at=published_at,
        url=url,
    )


def test_compress_news_events_filters_old_news():
    now = datetime(2026, 9, 5, 12, 0, tzinfo=timezone.utc)
    recent = _news("Empresa gana contrato récord", now - timedelta(hours=2), "https://x.com/recent")
    old = _news("Empresa gana contrato récord", now - timedelta(days=10), "https://x.com/old")

    events = compress_news_events(
        [recent, old], days=3, now=now, max_items=10, relevant_only=False
    )

    assert [event["url"] for event in events] == ["https://x.com/recent"]


def test_auto_investigate_calls_investigate_for_each_ticker():
    with patch(
        "investmentops.news_trading.investigate_and_generate_reports",
        return_value=(None, ["reports/AAPL.md"]),
    ) as mock_investigate:
        paths = _auto_investigate(["AAPL", "MSFT"], config={}, output_dir="reports")

    assert mock_investigate.call_count == 2
    assert paths == ["reports/AAPL.md", "reports/AAPL.md"]


def test_screen_news_trading_returns_review_tickers():
    with patch("investmentops.news_trading.fetch_and_normalize_news") as mock_fetch, \
         patch("investmentops.news_trading._collect_technical_snapshot", return_value={"trend": "bullish"}), \
         patch("investmentops.news_trading._collect_extended_trade_context", return_value={"technical": {"current_price": 100.0}}), \
         patch("investmentops.news_trading.summarize_news_for_trading", return_value="## Empresas a revisar\n- ESS"), \
         patch("investmentops.news_trading.passes_min_price", return_value=True):
        mock_fetch.side_effect = lambda ticker, config=None: [
            News(
                title=f"{ticker} secures AI demand",
                summary=f"{ticker} signs a key AI demand agreement.",
                source="fmp",
                published_at=datetime.now() - timedelta(days=2),
                url=f"https://example.com/{ticker}-1",
            )
        ]
        result = screen_news_trading("NVDA,MSFT", days=3, limit=5)

    assert set(result["review_tickers"]) == {"MSFT", "NVDA"}
    assert result["investigate_report_paths"] == []
