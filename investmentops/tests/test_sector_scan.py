from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from investmentops.cli import dispatch, parse_args
from investmentops.sector_scan import (
    SECTOR_UNIVERSE_SEEDS,
    SectorScanCandidate,
    SectorScanResult,
    analyze_sector_candidates,
    verify_sector_scan_with_ai,
    compare_with_portfolio,
    deduplicate_sector_records,
    render_sector_scan_report,
    render_sector_scan_comparison,
    resolve_sector_scan_universe,
    scan_sector_universe,
)
from investmentops.data_layer.financial_statements import FinancialStatement
from investmentops.data_layer.market_data import MarketData


def test_sector_scan_imports_and_parser_recognizes_command() -> None:
    default_args = parse_args(["sector-scan"])
    assert default_args.universe == "market"

    args = parse_args(["sector-scan", "--universe", "file", "--file", "tickers.txt"])

    assert args.command == "sector-scan"
    assert args.universe == "file"
    assert args.file == "tickers.txt"

    compare_args = parse_args(["sector-scan", "--compare-portfolio"])
    assert compare_args.compare_portfolio is True


def test_sector_scan_empty_universe_returns_empty_result() -> None:
    result = scan_sector_universe([])

    assert result.universe_size == 0
    assert result.candidates == ()


def test_sector_scan_represents_known_sector_and_industry() -> None:
    ticker = type("Ticker", (), {"info": {
        "shortName": "Example Health",
        "sector": "Healthcare",
        "industry": "Medical Care Facilities",
    }})

    with patch("yfinance.Ticker", return_value=ticker()):
        result = scan_sector_universe(["exm"])

    assert result.candidates[0].ticker == "EXM"
    assert result.candidates[0].company_name == "Example Health"
    assert result.candidates[0].sector == "Healthcare"
    assert result.candidates[0].industry == "Medical Care Facilities"


def test_dispatch_sector_scan_empty_file_universe(tmp_path) -> None:
    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("", encoding="utf-8")
    args = parse_args(["sector-scan", "--universe", "file", "--file", str(empty_file)])

    result = dispatch(args, config={})

    assert result.universe_size == 0
    assert result.candidates == ()


def test_dispatch_sector_scan_market_uses_portfolio_universe(monkeypatch, tmp_path) -> None:
    scanned_tickers = []
    monkeypatch.setattr(
        "investmentops.cli.resolve_portfolio_universe",
        lambda market, config: (["DYNAMIC"], {}),
    )

    def fake_scan(tickers, **kwargs):
        scanned_tickers.extend(tickers)
        return SectorScanResult(universe_size=len(tickers), candidates=())

    monkeypatch.setattr("investmentops.sector_scan.scan_sector_universe", fake_scan)
    monkeypatch.setattr(
        "investmentops.sector_scan.save_sector_scan_report",
        lambda result, output_dir: tmp_path / "report.md",
    )

    result = dispatch(parse_args(["sector-scan"]), config={})

    expected_seeds = {
        ticker for sector_tickers in SECTOR_UNIVERSE_SEEDS.values() for ticker in sector_tickers
    }
    assert scanned_tickers[0] == "DYNAMIC"
    assert expected_seeds.issubset(set(scanned_tickers))
    assert result.universe_size == len(scanned_tickers)


def _record(ticker: str, **info):
    return {"ticker": ticker, "info": {"sector": "Technology", "industry": "Software", "currency": "USD", **info}}


def test_negative_profit_does_not_use_pe_and_is_excluded() -> None:
    candidate = analyze_sector_candidates([
        _record("LOSS", revenue=100, marketCap=100, netIncomeToCommon=-10, trailingPE=2, freeCashflow=-5, totalDebt=10, beta=1.0),
    ])[0]

    assert candidate.metrics.pe is None
    assert "pérdidas" in candidate.exclusion_reasons
    assert candidate.classification == "EXCLUDED"


def test_missing_pe_does_not_create_a_fake_valuation() -> None:
    candidate = analyze_sector_candidates([
        _record("NOPE", revenue=100, netIncomeToCommon=10, totalDebt=10, beta=1.0),
    ])[0]

    assert candidate.metrics.pe is None
    assert "valuation" in candidate.missing_data


def test_pb_is_used_for_financial_services_but_ps_for_general_sector() -> None:
    candidates = analyze_sector_candidates([
        {"ticker": "BANK", "info": {"sector": "Financial Services", "industry": "Banks", "currency": "USD", "revenue": 100, "marketCap": 100, "netIncome": 10, "priceToBook": 0.8, "debt": 10, "beta": 1.0}},
        _record("SALES", revenue=100, marketCap=100, netIncomeToCommon=10, priceToSales=1.2, totalDebt=10, beta=1.0),
    ])

    assert "pb" in candidates[0].metrics_used
    assert "ps" in candidates[1].metrics_used


def test_non_finite_values_are_missing_not_scores() -> None:
    candidate = analyze_sector_candidates([
        _record("NAN", revenue=float("nan"), marketCap=float("inf"), netIncomeToCommon=10, priceToSales=float("nan")),
    ])[0]

    assert candidate.absolute_score == 0.0
    assert "revenue" in candidate.missing_data
    assert "market_cap" in candidate.missing_data
    assert candidate.classification == "EXCLUDED"


def test_relative_score_is_computed_only_within_same_industry_and_currency() -> None:
    records = [
        _record("A", revenue=100, marketCap=1000, netIncomeToCommon=20, totalDebt=10, freeCashflow=15, revenueGrowth=.1, beta=1.0),
        _record("B", revenue=100, marketCap=800, netIncomeToCommon=20, totalDebt=10, freeCashflow=15, revenueGrowth=.1, beta=1.0),
        _record("C", revenue=100, marketCap=600, netIncomeToCommon=20, totalDebt=10, freeCashflow=15, revenueGrowth=.1, beta=1.0),
        {"ticker": "EUR", "info": {"sector": "Technology", "industry": "Software", "currency": "EUR", "revenue": 100, "marketCap": 500, "netIncome": 20, "totalDebt": 10, "freeCashflow": 15, "revenueGrowth": .1, "beta": 1.0}},
    ]
    candidates = analyze_sector_candidates(records)

    assert candidates[0].relative_score is not None
    assert candidates[1].relative_score is not None
    assert candidates[2].relative_score is not None
    assert candidates[3].relative_score is None


def test_high_relative_score_with_low_absolute_score_is_not_buy() -> None:
    records = [
        _record("WEAK", revenue=100, marketCap=100, netIncomeToCommon=1, totalDebt=190, beta=2.4),
        _record("MID", revenue=100, marketCap=200, netIncomeToCommon=10, totalDebt=20, freeCashflow=5, beta=1.0),
        _record("GOOD", revenue=100, marketCap=300, netIncomeToCommon=30, totalDebt=10, freeCashflow=20, revenueGrowth=.2, beta=.8),
    ]
    candidates = analyze_sector_candidates(records)
    weak = next(candidate for candidate in candidates if candidate.ticker == "WEAK")

    assert weak.relative_score == 0.0
    assert weak.classification != "BUY"


def test_partial_data_is_watch_not_buy() -> None:
    candidate = analyze_sector_candidates([
        _record("PARTIAL", revenue=100, marketCap=100, netIncomeToCommon=10, priceToSales=1.0),
    ])[0]

    assert candidate.classification == "WATCH"


def test_liquid_popular_candidate_without_fundamentals_is_excluded() -> None:
    candidate = analyze_sector_candidates([
        _record("POPULAR", marketCap=10_000_000_000, averageVolume=50_000_000),
    ])[0]

    assert candidate.classification == "EXCLUDED"
    assert "net_income_or_free_cash_flow" in candidate.missing_data


def test_report_states_when_no_candidate_is_eligible() -> None:
    report = render_sector_scan_report(SectorScanResult(universe_size=1, candidates=()))

    assert "NO HAY CANDIDATOS ELEGIBLES" in report


def test_ai_verification_confirms_only_deterministic_buy(monkeypatch) -> None:
    candidates = analyze_sector_candidates([
        _record("BUYME", revenue=100, marketCap=100, netIncomeToCommon=20, totalDebt=5, freeCashflow=15, revenueGrowth=.2, beta=.8),
        _record("OTHER", revenue=100, marketCap=120, netIncomeToCommon=15, totalDebt=5, freeCashflow=10, revenueGrowth=.1, beta=.9),
        _record("LOSS", revenue=100, marketCap=80, netIncomeToCommon=-10, freeCashflow=-5, totalDebt=5, beta=1.0),
    ], minimum_comparable_group_size=1)
    candidates = tuple(
        candidate if candidate.ticker == "BUYME" else candidate
        for candidate in candidates
    )
    monkeypatch.setattr("investmentops.analysis_engines.prompts.load_prompt", lambda name: "prompt")
    monkeypatch.setattr("investmentops.ai_providers.resolve_agent_provider", lambda name, cfg: type("S", (), {"provider": "fake"})())
    monkeypatch.setattr("investmentops.ai_providers.build_ai_provider", lambda provider, config: type("P", (), {"complete": lambda self, prompt, data: type("R", (), {"content": "Decisión global: BUY\nBUYME: BUY | Entrada: 100 | Motivo: tesis | Riesgo: medio"})()})())

    verified, summary, available = verify_sector_scan_with_ai(candidates, config={})

    assert available is True
    assert summary and "BUYME" in summary
    assert next(candidate for candidate in verified if candidate.ticker == "BUYME").ai_verified is True
    assert all(candidate.classification != "BUY" for candidate in verified if candidate.ticker != "BUYME")


def test_ai_global_wait_rejects_candidate_buy_line(monkeypatch) -> None:
    candidates = analyze_sector_candidates([_record(
        "BUYME", revenue=100, marketCap=100, netIncomeToCommon=20,
        totalDebt=5, freeCashflow=15, revenueGrowth=.2, beta=.8,
    )], minimum_comparable_group_size=1)
    monkeypatch.setattr("investmentops.analysis_engines.prompts.load_prompt", lambda name: "prompt")
    monkeypatch.setattr(
        "investmentops.ai_providers.resolve_agent_provider",
        lambda name, cfg: SimpleNamespace(provider="fake"),
    )

    class FakeProvider:
        def complete(self, prompt, data):
            return SimpleNamespace(content=(
                "Decisión global: WAIT\n"
                "BUYME: BUY | Entrada: $10 | Motivo: tesis | Riesgo: medio"
            ))

    monkeypatch.setattr(
        "investmentops.ai_providers.build_ai_provider",
        lambda provider, config, timeout: FakeProvider(),
    )

    verified, _, available = verify_sector_scan_with_ai(candidates, config={})

    assert available is True
    assert verified[0].classification == "WATCH"
    assert verified[0].ai_verified is False


def test_ai_failure_does_not_create_a_buy_signal(monkeypatch) -> None:
    candidates = analyze_sector_candidates([_record(
        "BUYME", revenue=100, marketCap=100, netIncomeToCommon=20,
        totalDebt=5, freeCashflow=15, revenueGrowth=.2, beta=.8,
    )], minimum_comparable_group_size=1)
    monkeypatch.setattr("investmentops.analysis_engines.prompts.load_prompt", lambda name: "prompt")
    monkeypatch.setattr("investmentops.ai_providers.resolve_agent_provider", lambda name, cfg: (_ for _ in ()).throw(RuntimeError("no provider")))

    verified, summary, available = verify_sector_scan_with_ai(candidates, config={})

    assert available is False
    assert "IA no disponible" in summary
    assert verified[0].classification == "WATCH"
    assert verified[0].ai_verified is False


def test_deduplicates_cross_listings_and_share_classes() -> None:
    records = deduplicate_sector_records([
        {"ticker": "ZTO", "info": {"longName": "ZTO Express (Cayman) Inc."}},
        {"ticker": "ZTOB.F", "info": {"longName": "ZTO Express (Cayman) Inc."}},
        {"ticker": "GOOG", "info": {"longName": "Alphabet Inc."}},
        {"ticker": "GOOGL", "info": {"longName": "Alphabet Inc."}},
    ])

    assert [record["ticker"] for record in records] == ["ZTO", "GOOGL"]


def test_scan_limits_candidates_per_sector_and_counts_unknown(monkeypatch) -> None:
    infos = {
        "A": {"sector": "Energy", "industry": "Oil", "shortName": "A"},
        "B": {"sector": "Energy", "industry": "Oil", "shortName": "B"},
        "C": {"sector": "Technology", "industry": "Software", "shortName": "C"},
        "D": {"industry": "Unknown Industry", "shortName": "D"},
    }
    monkeypatch.setattr("investmentops.sector_scan._fetch_info", lambda ticker: infos[ticker])

    result = scan_sector_universe(["A", "B", "C", "D"], limit_per_sector=1)

    assert result.sector_counts == {"Energy": 1, "Technology": 1, "Unknown": 1}
    assert len(result.candidates) == 3


def test_sector_market_universe_declares_all_required_sector_seeds(monkeypatch) -> None:
    captured = {}

    def empty_universe(**kwargs):
        captured.update(kwargs)
        return []

    monkeypatch.setattr(
        "investmentops.data_providers.yfinance_screener.get_combined_universe",
        empty_universe,
    )

    universe = resolve_sector_scan_universe(limit_per_sector=1)

    seed_tickers = {ticker for tickers in SECTOR_UNIVERSE_SEEDS.values() for ticker in tickers[:1]}
    assert seed_tickers.issubset(set(universe))
    assert len(universe) == len(SECTOR_UNIVERSE_SEEDS)
    assert captured["profile"] == "portfolio"


def test_ai_verifies_only_top_ranked_buy_candidates(monkeypatch) -> None:
    candidates = tuple(
        SectorScanCandidate(
            ticker=f"RANK{rank:02}",
            company_name=None,
            sector="Technology",
            industry="Software",
            absolute_score=1.0 - rank / 100,
            relative_score=0.8,
            classification="BUY",
            global_rank=rank,
        )
        for rank in range(31, 0, -1)
    )
    captured = {}

    class FakeProvider:
        def complete(self, prompt, data):
            captured["tickers"] = [item["ticker"] for item in data["candidates"]]
            return SimpleNamespace(content="RANK01: BUY")

    monkeypatch.setattr("investmentops.analysis_engines.prompts.load_prompt", lambda name: "prompt")
    monkeypatch.setattr(
        "investmentops.ai_providers.resolve_agent_provider",
        lambda name, cfg: SimpleNamespace(provider="fake"),
    )
    monkeypatch.setattr(
        "investmentops.ai_providers.build_ai_provider",
        lambda provider, config, timeout: FakeProvider(),
    )

    verified, _, available = verify_sector_scan_with_ai(candidates, config={})

    assert available is True
    assert len(captured["tickers"]) == 30
    assert captured["tickers"][0] == "RANK01"
    assert "RANK31" not in captured["tickers"]
    rank_one = next(candidate for candidate in verified if candidate.ticker == "RANK01")
    rank_31 = next(candidate for candidate in verified if candidate.ticker == "RANK31")
    assert rank_one.ai_verified is True
    assert rank_31.classification == "WATCH"
    assert "Fuera del límite de verificación IA" in rank_31.warnings


def test_currency_mismatch_uses_shared_conversion(monkeypatch) -> None:
    monkeypatch.setattr(
        "investmentops.data_layer.normalization._convert_amount_to_usd",
        lambda value, currency: value * 2,
    )

    candidate = analyze_sector_candidates([{
        "ticker": "FX",
        "info": {
            "sector": "Energy",
            "industry": "Oil",
            "currency": "USD",
            "financialCurrency": "BRL",
            "revenue": 100,
            "netIncome": 10,
            "marketCap": 200,
            "totalDebt": 20,
            "freeCashflow": 5,
        },
    }])[0]

    assert candidate.metrics.currency == "USD"
    assert candidate.metrics.currency_consistent is True
    assert candidate.metrics.revenue == 200


def test_scan_excludes_prices_below_five_dollars(monkeypatch) -> None:
    monkeypatch.setattr(
        "investmentops.sector_scan._fetch_info",
        lambda ticker: {
            "shortName": ticker,
            "sector": "Energy",
            "industry": "Oil",
            "currency": "USD",
            "currentPrice": 4.99,
            "revenue": 100,
            "marketCap": 100,
            "netIncome": 10,
            "freeCashflow": 5,
        },
    )

    result = scan_sector_universe(["PENNY"], minimum_price=5.0)

    assert result.buy == ()
    assert result.watch == ()
    assert result.excluded[0].classification == "EXCLUDED"
    assert "precio inferior a $5.00" in result.excluded[0].exclusion_reasons


def test_scan_excludes_unknown_price_from_recommendations(monkeypatch) -> None:
    monkeypatch.setattr(
        "investmentops.sector_scan._fetch_info",
        lambda ticker: {
            "shortName": ticker,
            "sector": "Energy",
            "industry": "Oil",
            "currency": "USD",
            "revenue": 100,
            "marketCap": 100,
            "netIncome": 10,
            "freeCashflow": 5,
        },
    )

    result = scan_sector_universe(["NOPRICE"], minimum_price=5.0)

    assert result.buy == ()
    assert result.watch == ()
    assert "precio no disponible" in result.excluded[0].exclusion_reasons


def test_scan_converts_foreign_price_before_minimum_filter(monkeypatch) -> None:
    monkeypatch.setattr(
        "investmentops.data_layer.normalization._convert_amount_to_usd",
        lambda value, currency: value * 0.01,
    )
    monkeypatch.setattr(
        "investmentops.sector_scan._fetch_info",
        lambda ticker: {
            "shortName": ticker,
            "sector": "Energy",
            "industry": "Oil",
            "currency": "BRL",
            "financialCurrency": "BRL",
            "currentPrice": 600,
            "revenue": 100,
            "marketCap": 100,
            "netIncome": 10,
            "freeCashflow": 5,
        },
    )

    result = scan_sector_universe(["FOREIGN"], minimum_price=5.0)

    assert result.excluded == ()
    assert result.candidates[0].metrics.current_price == 6.0


def test_fetch_info_uses_normalized_fallback_data_and_yfinance_identity(monkeypatch) -> None:
    normalized = SimpleNamespace(
        financial_statement=FinancialStatement(
            revenue=1_000.0,
            net_income=100.0,
            debt=200.0,
            free_cash_flow=80.0,
            source="fmp",
            period_end=date(2025, 12, 31),
        ),
        market_data=MarketData(
            price=12.0,
            market_cap=10_000.0,
            multiples={"pe": 10.0, "pb": 1.5},
            source="fmp",
            as_of=date(2026, 1, 1),
        ),
    )
    monkeypatch.setattr(
        "investmentops.core.orchestrator.fetch_and_normalize_partial",
        lambda ticker, config=None: (normalized, []),
    )
    ticker = type("Ticker", (), {"info": {
        "shortName": "Fallback Co",
        "sector": "Energy",
        "industry": "Oil",
        "currency": "USD",
    }})

    with patch("yfinance.Ticker", return_value=ticker()):
        from investmentops.sector_scan import _fetch_info

        info = _fetch_info("FALLBACK", config={})

    assert info["revenue"] == 1_000.0
    assert info["net_income"] == 100.0
    assert info["marketCap"] == 10_000.0
    assert info["currentPrice"] == 12.0
    assert info["sector"] == "Energy"


def test_report_exposes_ranking_metrics_missing_data_and_reasons() -> None:
    candidates = analyze_sector_candidates([_record("RPT", revenue=100, marketCap=100, netIncomeToCommon=-10, freeCashflow=-5)])
    result = SectorScanResult(
        universe_size=1,
        candidates=candidates,
        excluded=candidates,
        sector_counts={"Technology": 1},
    )

    report = render_sector_scan_report(result)

    assert "Rank" in report
    assert "Metricas" in report
    assert "Faltantes" in report
    assert "beneficio negativo" in report
    assert "pérdidas" in report
    assert "Technology: 1" in report


def test_compare_with_portfolio_reports_overlap_sectors_and_decisions() -> None:
    candidates = analyze_sector_candidates([
        _record("A", revenue=100, marketCap=100, netIncomeToCommon=10, totalDebt=10, freeCashflow=5, beta=1.0),
    ])
    result = SectorScanResult(
        universe_size=1,
        candidates=candidates,
        watch=candidates,
        sector_counts={"Technology": 1},
    )
    portfolio_result = type("Portfolio", (), {
        "ranked_candidates": (("A", 0.8), ("B", 0.7)),
        "shortlist_evidence": ({"ticker": "A", "sector": "Technology"},),
        "recommendation": "wait",
    })()

    comparison = compare_with_portfolio(result, portfolio_result)
    rendered = render_sector_scan_comparison(comparison)

    assert comparison.repeated_tickers == ("A",)
    assert comparison.portfolio_sectors == ("Technology",)
    assert comparison.sector_scan_decisions["WATCH"] == 1
    assert "Candidatos repetidos: A" in rendered
