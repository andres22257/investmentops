from datetime import datetime, timedelta, timezone

from unittest.mock import patch

import requests

from investmentops.cli import parse_args
from investmentops.data_layer.news import News
from investmentops.news_trading import (
    _collect_technical_snapshot,
    _fetch_market_news_first,
    _market_news_from_feed,
    compress_news_events,
    render_news_trading_report,
    screen_news_trading,
    summarize_news_for_trading,
    save_news_trading_report,
    _news_relevance,
)


def test_news_relevance_classifies_extended_material_patterns() -> None:
    cases = [
        ("Shares surge in pre-market trading", "stock_movement"),
        ("Director buys shares", "insider"),
        ("Company announces special dividend", "shareholder"),
        ("Company announces capacity expansion", "operations"),
        ("Tariffs pressure foreign exchange results", "macro_exposure"),
        ("Company faces covenant breach", "credit_debt"),
        ("Activist investor seeks board seat", "activist"),
        ("Company cuts forecast", "guidance_change"),
        ("Company announces turnaround plan", "restructuring"),
    ]

    for title, expected_category in cases:
        _, category, _ = _news_relevance(title, "", "Reuters", ["TEST"])
        assert category == expected_category


def test_cli_news_trading_parser_accepts_flags() -> None:
    args = parse_args([
        "news-trading",
        "--ticker",
        "NVDA",
        "--days",
        "10",
        "--limit",
        "5",
    ])

    assert args.command == "news-trading"
    assert args.ticker == "NVDA"
    assert args.days == 10
    assert args.limit == 5


def test_compress_news_events_deduplicates_and_limits() -> None:
    news_items = [
        News(
            title="NVIDIA wins new AI datacenter deal",
            summary="NVIDIA signed a large AI datacenter deal that should support demand for chips.",
            source="Reuters",
            published_at=datetime(2026, 8, 20, 9, 0, 0),
            url="https://example.com/1",
        ),
        News(
            title="NVIDIA wins new AI datacenter deal",
            summary="NVIDIA signed a large AI datacenter deal that should support demand for chips.",
            source="Reuters",
            published_at=datetime(2026, 8, 20, 9, 0, 0),
            url="https://example.com/1",
        ),
        News(
            title="NVIDIA warns on supply chain bottlenecks",
            summary="The company flagged supply constraint risks but says output should improve later in the quarter.",
            source="Bloomberg",
            published_at=datetime(2026, 8, 19, 12, 0, 0),
            url="https://example.com/2",
        ),
        News(
            title="Semiconductor index rally broadens across AI names",
            summary="Chip stocks extend gains as semiconductor demand remains strong despite margin risk.",
            source="MarketWatch",
            published_at=datetime(2026, 8, 18, 16, 0, 0),
            url="https://example.com/3",
        ),
    ]

    compressed = compress_news_events(
        news_items,
        max_items=2,
        max_chars_per_event=180,
        now=datetime(2026, 8, 20, 12, 0, 0),
    )

    assert len(compressed) <= 2
    assert all("impact" in item for item in compressed)
    assert all("summary" in item for item in compressed)
    assert any("AI" in item["summary"] or "datacenter" in item["summary"].lower() for item in compressed)


def test_render_news_trading_report_includes_only_companies_to_review() -> None:
    ai_summary = """## Empresas a revisar
- **Candidatos priorizados:**
    1. **NVDA:** acuerdo de IA; revisar el catalizador; ejecutar `python -m investmentops investigate NVDA`
"""
    report = render_news_trading_report("NVDA", ai_summary=ai_summary, events=[{
        "title": "NVIDIA agreement boosts AI demand",
        "summary": "Large datacenter deal supports demand and strengthens momentum.",
        "impact": "positive",
        "confidence": 0.82,
        "published_at": "2026-08-20T09:00:00",
    }])

    assert "## Empresas a revisar" in report
    assert "NVDA" in report
    assert "## Análisis de IA" not in report
    assert "## Resultado del radar" not in report
    assert "COMPRAR" not in report
    assert "Conclusión" not in report


def test_render_news_trading_report_distinguishes_received_but_filtered_news() -> None:
    report = render_news_trading_report(
        "MARKET",
        events=[],
        news_observed_count=4,
    )

    assert "Se recibieron 4 noticias" in report
    assert "ninguna fue positiva" in report


def test_render_news_trading_report_shows_provider_status() -> None:
    report = render_news_trading_report(
        "MARKET",
        provider_status={"fmp": "http_429", "alpha_vantage": "empty_or_unusable"},
    )

    assert "fmp=http_429" in report
    assert "alpha_vantage=empty_or_unusable" in report


def test_save_news_trading_report_writes_markdown(tmp_path) -> None:
    report_path = save_news_trading_report("# News Trading", output_dir=tmp_path)

    assert report_path.name == "news_trading_report.md"
    assert report_path.read_text(encoding="utf-8") == "# News Trading"


def test_compress_news_events_accepts_mixed_timezone_dates() -> None:
    item = News(
        title="Company wins major contract",
        summary="The new contract supports strong demand and raises outlook.",
        source="Reuters",
        published_at=datetime(2026, 8, 20, 9, 0, tzinfo=timezone.utc),
        url="https://example.com/aware",
    )

    events = compress_news_events(
        [item], now=datetime(2026, 8, 21, 12, 0), positive_only=True
    )

    assert len(events) == 1
    assert events[0]["positive_score"] >= 2


def test_screen_news_trading_discovers_universe_without_ticker() -> None:
    feed_item = News(
        title="NVDA wins major AI contract",
        summary="Strong demand supports a record revenue outlook.",
        source="fmp",
        published_at=datetime.now() - timedelta(days=2),
        url="https://example.com/nvda",
    )
    with patch(
        "investmentops.news_trading._fetch_market_news_first",
        return_value=([feed_item], {feed_item.url: "NVDA"}, {"fmp": "ok_1"}),
    ), \
         patch("investmentops.news_trading._collect_technical_snapshot", return_value={"trend": "bullish"}), \
         patch("investmentops.news_trading._collect_extended_trade_context", return_value={"technical": {"trend": "bullish"}}), \
         patch("investmentops.news_trading.summarize_news_for_trading", return_value="## Decisión final\n- **Acción:** ESPERAR"):
        result = screen_news_trading(None, days=10, limit=2, universe_limit=1)

    assert result["tickers"] == ["NVDA"]
    assert result["news"][0]["related_tickers"] == ["NVDA"]
    assert result["technical_snapshots"]["NVDA"]["trend"] == "bullish"


def test_screen_news_trading_uses_ticker_fallback_when_global_feed_empty() -> None:
    with patch(
        "investmentops.news_trading._fetch_market_news_first",
        return_value=([], {}, {"fmp": "http_429", "alpha_vantage": "empty_or_unusable"}),
    ), patch("investmentops.news_trading._resolve_news_universe") as fallback:
        result = screen_news_trading(None, universe_limit=30)

    fallback.assert_not_called()
    assert result["tickers"] == []
    assert result["provider_status"]["fmp"] == "http_429"


def test_fetch_market_news_first_falls_back_to_yfinance_tickers() -> None:
    item = News(
        title="NVDA wins AI contract",
        summary="Strong demand supports growth.",
        source="Yahoo Finance",
        published_at=datetime(2026, 8, 20, 9, 0),
        url="https://example.com/nvda",
    )
    with patch(
        "investmentops.news_trading.requests.get",
        side_effect=requests.RequestException("FMP unavailable"),
    ), patch(
        "investmentops.news_trading._resolve_news_universe",
        return_value=["NVDA"],
    ), patch(
        "investmentops.news_trading.fetch_and_normalize_news",
        return_value=[item],
    ):
        news, ticker_by_url, statuses = _fetch_market_news_first(
            config={"data_providers": {}}, limit=5
        )

    assert [entry.url for entry in news] == [item.url]
    assert ticker_by_url[item.url] == "NVDA"
    assert statuses["yfinance"] == "fallback_ok_1"


def test_technical_snapshot_excludes_current_volume_from_rvol_average() -> None:
    history = __import__("pandas").DataFrame(
        {
            "Close": list(range(100, 125)),
            "Volume": [10] * 24 + [100],
        }
    )
    ticker = type("Ticker", (), {"history": lambda self, **kwargs: history})()

    with patch("investmentops.news_trading.yf.Ticker", return_value=ticker):
        snapshot = _collect_technical_snapshot("NVDA")

    assert snapshot["relative_volume"] == 10.0
    assert snapshot["volatility_annualized_20d"] is not None


def test_ai_payload_contains_per_ticker_events_and_statistics() -> None:
    captured: dict[str, object] = {}

    class FakeProvider:
        def complete(self, prompt: str, *, data: dict[str, object]):
            captured.update(data)
            return "## Decisión final\n- **Acción:** ESPERAR"

    with patch("investmentops.news_trading.build_ai_provider", return_value=FakeProvider()):
        summarize_news_for_trading(
            "NVDA",
            compact_events=[
                {
                    "title": "AI contract approved",
                    "positive_score": 2,
                    "related_tickers": ["NVDA"],
                }
            ],
            technical_snapshots={"NVDA": {"rsi_14": 61.0, "relative_volume": 2.1}},
            config={"agents": {"portfolio": "fake"}},
        )

    assert captured["tickers"] == ["NVDA"]
    assert captured["news_events"][0]["related_tickers"] == ["NVDA"]
    assert captured["technical_snapshots"]["NVDA"]["relative_volume"] == 2.1


def test_ai_prompt_requires_all_validated_news_candidates() -> None:
    captured: dict[str, object] = {}

    class FakeProvider:
        def complete(self, prompt: str, *, data: dict[str, object]):
            captured["prompt"] = prompt
            return "## Resultado del radar\nSin candidato validado"

    with patch("investmentops.news_trading.build_ai_provider", return_value=FakeProvider()):
        summarize_news_for_trading(
            "FCX,GS",
            compact_events=[
                {"title": "Copper demand rises", "related_tickers": ["FCX", "GS"]}
            ],
            technical_snapshots={
                "FCX": {"trend": "bullish"},
                "GS": {"trend": "neutral"},
            },
            config={"agents": {"portfolio": "fake"}},
        )

    prompt = str(captured["prompt"])
    assert "todos los tickers" in prompt
    assert "lista breve de empresas a revisar" in prompt


def test_ai_payload_contains_sec_and_professional_context() -> None:
    captured: dict[str, object] = {}

    class FakeProvider:
        def complete(self, prompt: str, *, data: dict[str, object]):
            captured.update(data)
            return "## Decisión final\n- **Acción:** AVOID"

    context = {
        "NVDA": {
            "ticker": "NVDA",
            "technical": {"data_quality": {"complete_for_trade": True}},
            "professional_metrics": {
                "short_interest_signal": "low",
                "put_call_signal": "bullish",
                "implied_volatility": 0.42,
            },
            "sector": "Technology",
            "sec_filing_date": "2026-08-19",
            "sec_filing_insights": {"material_8k": True},
            "sec_source": "SEC EDGAR",
        }
    }

    with patch("investmentops.news_trading.build_ai_provider", return_value=FakeProvider()):
        summarize_news_for_trading(
            "NVDA",
            compact_events=[{"title": "Contract approved", "positive_score": 2}],
            technical_snapshots={"NVDA": context["NVDA"]["technical"]},
            trade_context=context,
            config={"agents": {"portfolio": "fake"}},
        )

    assert captured["trade_context"]["NVDA"]["sec_source"] == "SEC EDGAR"
    assert captured["trade_context"]["NVDA"]["professional_metrics"]["put_call_signal"] == "bullish"
    assert captured["instruction"].find("SEC") >= 0


def test_market_feed_extracts_all_affected_tickers() -> None:
    news_items, ticker_by_url = _market_news_from_feed(
        [
            {
                "title": "AI contract approved",
                "summary": "Strong demand supports the sector.",
                "time_published": "20260820T143000",
                "url": "https://example.com/market-news",
                "ticker_sentiment": [
                    {"ticker": "NVDA", "relevance_score": "0.8"},
                    {"ticker": "MSFT", "relevance_score": "0.6"},
                ],
            }
        ],
        source="alpha_vantage",
    )

    assert len(news_items) == 1
    assert ticker_by_url[news_items[0].url] == "NVDA,MSFT"


def test_news_relevance_is_not_keyword_only() -> None:
    score, category, reasons = _news_relevance(
        "NASDAQ:NVDA receives FDA clearance for new product",
        "The approval materially expands the commercial opportunity.",
        "Reuters",
        ["NVDA"],
    )

    assert score >= 4
    assert category == "regulation"
    assert any("ticker" in reason for reason in reasons)
    assert any("material" in reason for reason in reasons)


def test_screen_news_trading_aggregates_multiple_tickers() -> None:
    with patch("investmentops.news_trading.fetch_and_normalize_news") as mock_fetch, \
         patch("investmentops.news_trading._collect_technical_snapshot", return_value={"trend": "bullish"}), \
         patch("investmentops.news_trading._collect_extended_trade_context", return_value={"technical": {"trend": "bullish"}}), \
         patch("investmentops.news_trading.summarize_news_for_trading", return_value="## Análisis\nHecho.\n\n## Decisión final\n- **Acción:** COMPRAR\n- **Entrada:** $100\n- **Salida:** $110\n- **Stop:** $96\n- **Capital:** 15%\n- **Conclusión:** Comprar con soporte."):
        mock_fetch.side_effect = lambda ticker, config=None: [
            News(
                title=f"{ticker} secures AI demand",
                summary=f"{ticker} signs a key AI demand agreement.",
                source="fmp",
                published_at=datetime.now() - timedelta(days=2),
                url=f"https://example.com/{ticker}-1",
            )
        ]

        result = __import__("investmentops.news_trading", fromlist=["screen_news_trading"]).screen_news_trading(
            "NVDA,MSFT",
            days=10,
            limit=5,
        )

    assert result["ticker"] == "NVDA, MSFT"
    assert len(result["news"]) == 2
    assert any(event["title"].startswith("NVDA") for event in result["news"])
    assert any(event["title"].startswith("MSFT") for event in result["news"])
