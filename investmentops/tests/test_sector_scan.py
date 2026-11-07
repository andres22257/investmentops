from datetime import date
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from investmentops.cli import dispatch, parse_args
from investmentops.sector_scan import (
    SECTOR_UNIVERSE_SEEDS,
    SectorScanCandidate,
    SectorScanMetrics,
    SectorScanResult,
    _apply_entry_timing_gate,
    _sector_ai_payload,
    analyze_sector_candidates,
    _enrich_with_sector_evidence,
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
from investmentops.analysis_engines.price_statistics import _create_empty_result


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
    args = parse_args([
        "sector-scan",
        "--universe",
        "file",
        "--file",
        str(empty_file),
        "--output-dir",
        str(tmp_path),
    ])

    result = dispatch(args, config={})

    assert result.universe_size == 0
    assert result.candidates == ()


def test_dispatch_sector_scan_market_uses_its_own_universe(monkeypatch, tmp_path) -> None:
    scanned_tickers = []
    resolved = {}

    def resolve_sector_universe(*, config):
        resolved["config"] = config
        return ["SECTOR_SCAN"]

    monkeypatch.setattr(
        "investmentops.sector_scan.resolve_sector_scan_universe",
        resolve_sector_universe,
    )
    monkeypatch.setattr(
        "investmentops.cli.resolve_portfolio_universe",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("sector-scan no debe usar el universo de portfolio")
        ),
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

    assert scanned_tickers == ["SECTOR_SCAN"]
    assert resolved == {"config": {}}
    assert result.universe_size == 1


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


def test_provider_ps_is_omitted_when_inconsistent_with_normalized_financials() -> None:
    candidate = analyze_sector_candidates([
        _record(
            "BADPS",
            revenue=100,
            marketCap=100,
            netIncomeToCommon=10,
            freeCashflow=5,
            priceToSales=27_641.36,
            totalDebt=10,
            beta=1.0,
        ),
    ])[0]

    assert candidate.metrics.ps is None
    assert candidate.metrics.ps_suspect is True
    assert any("P/S extremo o inconsistente" in warning for warning in candidate.warnings)


def test_derived_extreme_ps_is_omitted_without_provider_multiple() -> None:
    candidate = analyze_sector_candidates([_record(
        "DERIVEDPS",
        revenue=1,
        marketCap=24_008.17,
        netIncomeToCommon=0.2,
        freeCashflow=0.1,
        totalDebt=0.1,
        beta=0.8,
    )])[0]

    assert candidate.metrics.ps is None
    assert candidate.metrics.ps_suspect is True
    assert any("P/S extremo o inconsistente" in warning for warning in candidate.warnings)


def test_provider_ps_consistent_with_normalized_financials_is_kept_as_context() -> None:
    candidate = analyze_sector_candidates([
        _record(
            "GOODPS",
            revenue=100,
            marketCap=200,
            netIncomeToCommon=10,
            freeCashflow=5,
            priceToSales=2.0,
            totalDebt=10,
            beta=1.0,
        ),
    ])[0]

    assert candidate.metrics.ps == 2.0
    assert candidate.metrics.ps_suspect is False


def test_pb_is_valuation_for_financials_but_ps_is_context_for_technology() -> None:
    candidates = analyze_sector_candidates([
        {"ticker": "BANK", "info": {"sector": "Financial Services", "industry": "Banks", "currency": "USD", "revenue": 100, "marketCap": 100, "netIncome": 10, "priceToBook": 0.8, "debt": 10, "beta": 1.0}},
        _record("SALES", revenue=100, marketCap=100, netIncomeToCommon=0, priceToSales=1.2, totalDebt=10, beta=1.0),
    ])

    assert "pb" in candidates[0].metrics_used
    assert "ps" not in candidates[1].metrics_used
    assert "valuation" in candidates[1].missing_data
    assert any("P/S" in warning for warning in candidates[1].warnings)


def test_pe_does_not_score_for_energy_and_fcf_yield_is_used() -> None:
    candidate = analyze_sector_candidates([{
        "ticker": "OIL",
        "info": {
            "sector": "Energy",
            "industry": "Oil & Gas E&P",
            "currency": "USD",
            "revenue": 100,
            "marketCap": 100,
            "netIncome": 10,
            "freeCashflow": 12,
            "totalDebt": 10,
            "trailingPE": 10,
            "beta": 1.0,
        },
    }])[0]

    assert candidate.metrics.pe == 10
    assert "pe" not in candidate.metrics_used
    assert "fcf_yield" in candidate.metrics_used
    assert candidate.valuation_basis == ("FCF yield",)
    assert any("P/E no puntúa" in warning for warning in candidate.warnings)


def test_materials_pe_is_auxiliary_and_requires_positive_free_cash_flow() -> None:
    profitable_cycle = analyze_sector_candidates([{
        "ticker": "MINER",
        "info": {
            "sector": "Basic Materials",
            "industry": "Gold",
            "currency": "USD",
            "revenue": 100,
            "marketCap": 100,
            "netIncome": 10,
            "freeCashflow": 10,
            "totalDebt": 10,
            "trailingPE": 10,
        },
    }])[0]
    negative_fcf = analyze_sector_candidates([{
        "ticker": "MINER2",
        "info": {
            "sector": "Basic Materials",
            "industry": "Gold",
            "currency": "USD",
            "revenue": 100,
            "marketCap": 100,
            "netIncome": 10,
            "freeCashflow": -1,
            "totalDebt": 10,
            "trailingPE": 10,
        },
    }])[0]

    assert "pe" in profitable_cycle.metrics_used
    assert "cíclico" in " ".join(profitable_cycle.warnings)
    assert "pe" not in negative_fcf.metrics_used
    assert "valuation" in negative_fcf.missing_data


def test_elevated_risk_warns_and_extreme_risk_blocks_buy() -> None:
    candidates = analyze_sector_candidates([
        _record("HIGHBETA", revenue=100, marketCap=100, netIncomeToCommon=30, freeCashflow=20, totalDebt=5, beta=2.39),
        _record("LEVERED", sector="Energy", industry="Oil & Gas E&P", revenue=100, marketCap=100, netIncomeToCommon=30, freeCashflow=20, totalDebt=210, beta=1.0),
        _record("STABLE", revenue=100, marketCap=100, netIncomeToCommon=30, freeCashflow=20, totalDebt=5, beta=1.0),
    ], minimum_comparable_group_size=1)

    high_beta = next(candidate for candidate in candidates if candidate.ticker == "HIGHBETA")
    assert high_beta.classification == "WATCH"
    assert any("beta elevada" in warning for warning in high_beta.warnings)
    assert next(candidate for candidate in candidates if candidate.ticker == "LEVERED").classification == "EXCLUDED"
    assert next(candidate for candidate in candidates if candidate.ticker == "STABLE").classification != "EXCLUDED"


def test_real_estate_requires_sector_specific_valuation() -> None:
    candidate = analyze_sector_candidates([{
        "ticker": "REIT",
        "info": {
            "sector": "Real Estate",
            "industry": "REIT - Industrial",
            "currency": "USD",
            "revenue": 100,
            "marketCap": 100,
            "netIncome": 10,
            "freeCashflow": 20,
            "totalDebt": 10,
            "trailingPE": 10,
            "priceToSales": 1.0,
            "beta": 1.0,
        },
    }])[0]

    assert candidate.classification == "EXCLUDED"
    assert "sector_specific_valuation" in candidate.missing_data
    assert "pe" not in candidate.metrics_used


def test_non_finite_values_are_missing_not_scores() -> None:
    candidate = analyze_sector_candidates([
        _record("NAN", revenue=float("nan"), marketCap=float("inf"), netIncomeToCommon=10, priceToSales=float("nan")),
    ])[0]

    assert candidate.absolute_score == 0.0
    assert "revenue" in candidate.missing_data
    assert "market_cap" in candidate.missing_data
    assert candidate.classification == "EXCLUDED"


def test_relative_score_is_computed_within_industry_after_usd_normalization(monkeypatch) -> None:
    monkeypatch.setattr(
        "investmentops.data_layer.normalization._convert_amount_to_usd",
        lambda value, currency: value * 1.1,
    )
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
    assert candidates[3].relative_score is not None
    assert candidates[3].metrics.currency == "USD"

    insufficient = analyze_sector_candidates([records[0]])[0]
    assert insufficient.relative_score is None
    assert any("comparables insuficientes" in warning for warning in insufficient.warnings)


def test_sector_level_relative_comparison_is_marked_weak() -> None:
    records = [
        {"ticker": ticker, "info": {
            "sector": "Healthcare", "currency": "USD", "revenue": 100,
            "marketCap": cap, "netIncome": 20, "freeCashflow": 15,
            "totalDebt": 10, "beta": 1.0,
        }}
        for ticker, cap in (("S1", 1000), ("S2", 800), ("S3", 600))
    ]

    candidates = analyze_sector_candidates(records)

    assert all(candidate.relative_score is not None for candidate in candidates)
    assert all(any("fallback por sector" in warning for warning in candidate.warnings) for candidate in candidates)


def test_sparse_industries_fall_back_to_sector_percentile() -> None:
    records = [
        {"ticker": ticker, "info": {
            "sector": "Technology", "industry": industry, "currency": "USD",
            "revenue": 100, "marketCap": cap, "netIncome": 20,
            "freeCashflow": 15, "totalDebt": 10, "beta": 1.0,
        }}
        for ticker, industry, cap in (
            ("CHIP", "Semiconductors", 1000),
            ("CLOUD", "Software - Infrastructure", 800),
            ("HARD", "Computer Hardware", 600),
        )
    ]

    candidates = analyze_sector_candidates(records, minimum_comparable_group_size=3)

    assert all(candidate.relative_score is not None for candidate in candidates)
    assert all(any("fallback por sector" in warning for warning in candidate.warnings) for candidate in candidates)


def test_sector_fallback_warning_blocks_buy_despite_high_relative_score() -> None:
    records = [
        {"ticker": ticker, "info": {
            "sector": "Technology", "industry": industry, "currency": "USD",
            "revenue": 100, "marketCap": 200, "netIncome": 20,
            "freeCashflow": 40, "totalDebt": 10, "beta": 0.5,
            "revenueGrowth": 0.1,
        }}
        for ticker, industry in (
            ("A", "Software"),
            ("B", "Hardware"),
            ("C", "Semiconductors"),
        )
    ]

    candidates = analyze_sector_candidates(records)
    best_relative = max(candidates, key=lambda candidate: candidate.relative_score or 0.0)

    assert best_relative.relative_score == 1.0
    assert any("fallback por sector" in warning for warning in best_relative.warnings)
    assert best_relative.deterministic_classification == "WATCH"
    assert best_relative.classification == "WATCH"


def test_high_relative_score_with_low_absolute_score_is_not_buy() -> None:
    records = [
        _record("WEAK", revenue=100, marketCap=100, netIncomeToCommon=1, totalDebt=100, beta=2.0),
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


def test_good_candidate_can_buy_with_optional_market_cap_and_growth_missing() -> None:
    candidates = analyze_sector_candidates([
        _record("COMP1", revenue=100, marketCap=500, netIncomeToCommon=10, trailingPE=20, totalDebt=10, beta=1.2, revenueGrowth=.05),
        _record("COMP2", revenue=100, marketCap=600, netIncomeToCommon=8, trailingPE=25, totalDebt=10, beta=1.3, revenueGrowth=.04),
        _record("GOOD", revenue=100, netIncomeToCommon=20, trailingPE=10, totalDebt=5, beta=.8),
    ])
    good = next(candidate for candidate in candidates if candidate.ticker == "GOOD")

    assert "market_cap" in good.missing_data
    assert "revenue_growth" not in good.metrics_used
    assert good.absolute_score is not None and good.absolute_score >= 0.60
    assert good.relative_score is not None and good.relative_score >= 0.60
    assert good.classification == "BUY"


def test_liquid_popular_candidate_without_fundamentals_is_excluded() -> None:
    candidate = analyze_sector_candidates([
        _record("POPULAR", marketCap=10_000_000_000, averageVolume=50_000_000),
    ])[0]

    assert candidate.classification == "EXCLUDED"
    assert "net_income_or_free_cash_flow" in candidate.missing_data


def test_report_states_when_no_candidate_is_eligible() -> None:
    report = render_sector_scan_report(SectorScanResult(universe_size=1, candidates=()))

    assert "NO HAY CANDIDATOS ELEGIBLES" in report


def test_report_separates_sector_watch_exploration_from_buy_decisions() -> None:
    timing_watch = SectorScanCandidate(
        ticker="PHARMA",
        company_name="Example Pharma",
        sector="Healthcare",
        industry="Drug Manufacturers",
        absolute_score=0.90,
        relative_score=0.90,
        classification="WATCH",
        deterministic_classification="BUY",
        warnings=("fuera de zona de entrada: esperar un retroceso",),
        evidence={"entry_timing": {
            "eligible": False,
            "reasons": ("fuera de zona de entrada: esperar un retroceso",),
        }},
    )
    lower_ranked_watch = replace(
        timing_watch,
        ticker="PHARMA2",
        absolute_score=0.80,
    )
    low_absolute_watch = replace(
        timing_watch,
        ticker="LOWABS",
        sector="Industrials",
        absolute_score=0.60,
        relative_score=0.90,
        classification="WATCH",
        deterministic_classification="WATCH",
        warnings=(),
        evidence={},
    )
    low_relative_watch = replace(
        low_absolute_watch,
        ticker="LOWREL",
        sector="Utilities",
        absolute_score=0.85,
        relative_score=0.60,
    )
    technology_buy = replace(
        timing_watch,
        ticker="CRM",
        sector="Technology",
        industry="Software",
        classification="BUY",
        deterministic_classification="BUY",
        warnings=(),
        evidence={},
    )
    excluded_reit = replace(
        timing_watch,
        ticker="REIT",
        sector="Real Estate",
        industry="REIT - Industrial",
        classification="EXCLUDED",
        deterministic_classification="EXCLUDED",
        missing_data=("sector_specific_valuation",),
        warnings=(),
        exclusion_reasons=("FFO/AFFO no disponible",),
        evidence={},
    )
    result = SectorScanResult(
        universe_size=6,
        candidates=(
            timing_watch,
            lower_ranked_watch,
            low_absolute_watch,
            low_relative_watch,
            technology_buy,
            excluded_reit,
        ),
        buy=(technology_buy,),
        watch=(timing_watch, lower_ranked_watch, low_absolute_watch, low_relative_watch),
        excluded=(excluded_reit,),
        sector_counts={
            "Healthcare": 2,
            "Industrials": 1,
            "Real Estate": 1,
            "Technology": 1,
            "Utilities": 1,
        },
    )

    report = render_sector_scan_report(result)
    exploration = report.split("Exploración sectorial (WATCH; no son BUY):", 1)[1].split(
        "| Rank global |", 1,
    )[0]

    assert "PHARMA" in exploration
    assert "PHARMA2" not in exploration
    assert "CRM" not in exploration
    assert "fuera de zona de entrada" in exploration
    assert "Healthcare | 0 | 2 | 0" in exploration
    assert "score absoluto inferior al mínimo (0.78)" in exploration
    assert "score relativo inferior al mínimo (0.75)" in exploration
    assert "Real Estate | 0 | 0 | 1" in exploration
    assert "FFO/AFFO no disponible" in exploration
    assert timing_watch.classification == "WATCH"
    assert technology_buy.classification == "BUY"


def test_ai_verification_confirms_only_deterministic_buy(monkeypatch) -> None:
    candidates = analyze_sector_candidates([
        _record("BUYME", revenue=100, marketCap=100, netIncomeToCommon=20, totalDebt=5, freeCashflow=15, revenueGrowth=.2, beta=.8),
        _record("OTHER", revenue=100, marketCap=120, netIncomeToCommon=15, totalDebt=5, freeCashflow=10, revenueGrowth=.1, beta=.9),
        _record("LOSS", revenue=100, marketCap=80, netIncomeToCommon=-10, freeCashflow=-5, totalDebt=5, beta=1.0),
    ], minimum_comparable_group_size=1)
    candidates = tuple(
        replace(candidate, evidence={
            "price_statistics": {"recommended_buy_price": 110.0},
            "entry_timing": {
                "eligible": True,
                "path": "trend_pullback",
                "approved_entry_price": 95.0,
                "quote_difference_pct": 0.0,
            },
            "data_availability": {"company_news": "no_results"},
        })
        if candidate.ticker == "BUYME" else candidate
        for candidate in candidates
    )
    monkeypatch.setattr("investmentops.analysis_engines.prompts.load_prompt", lambda name: "prompt")
    monkeypatch.setattr("investmentops.ai_providers.resolve_agent_provider", lambda name, cfg: type("S", (), {"provider": "fake"})())

    captured = {}

    class FakeProvider:
        def complete(self, prompt, data):
            captured["candidate"] = data["candidates"][0]
            return SimpleNamespace(content=(
                "Decisión global: BUY\n"
                "BUYME: BUY | Entrada: 95 | P/E 5.00 | FCF yield 15% | "
                "margen neto 20% | deuda/ingresos 0.05 | beta 0.8 | "
                "Motivo: tesis | Riesgo: medio"
            ))

    monkeypatch.setattr(
        "investmentops.ai_providers.build_ai_provider",
        lambda provider, config: FakeProvider(),
    )

    verified, summary, available = verify_sector_scan_with_ai(candidates, config={})

    assert available is True
    assert summary and "BUYME" in summary
    assert captured["candidate"]["entry_timing"]["path"] == "trend_pullback"
    assert captured["candidate"]["entry_timing"]["approved_entry_price"] == 95.0
    assert "sector_scan_evidence" in captured["candidate"]
    assert "portfolio_evidence" not in captured["candidate"]
    assert captured["candidate"]["sector_scan_evidence"]["data_availability"]["company_news"] == "no_results"
    assert next(candidate for candidate in verified if candidate.ticker == "BUYME").ai_verified is True
    assert all(candidate.classification != "BUY" for candidate in verified if candidate.ticker != "BUYME")


def test_entry_timing_gate_allows_value_or_trend_pullback_paths() -> None:
    good = SectorScanCandidate(
        ticker="ENTRY", company_name="Entry Co", sector="Technology", industry="Software",
        metrics=SectorScanMetrics(current_price=95.0),
        classification="BUY",
        deterministic_classification="BUY",
        evidence={"price_statistics": {
            "current_price": 95.0,
            "recommended_buy_price": 100.0,
            "current_percentile": 20.0,
            "daily_change_pct": 0.0,
            "weekly_change_pct": 0.0,
            "sma50": 105.0,
            "sma200": 90.0,
            "observations": 600,
            "price_confidence": "MEDIUM",
        }},
    )
    extended = replace(good, ticker="EXTENDED", metrics=SectorScanMetrics(current_price=146.11), evidence={"price_statistics": {
        "current_price": 146.11,
        "recommended_buy_price": 100.0,
        "current_percentile": 84.0,
        "daily_change_pct": 0.0,
        "weekly_change_pct": 0.0,
        "sma50": 105.0,
        "sma200": 90.0,
        "observations": 600,
        "price_confidence": "MEDIUM",
    }})
    weak_history = replace(good, ticker="SHORT", evidence={"price_statistics": {
        "current_price": 95.0,
        "recommended_buy_price": 100.0,
        "current_percentile": 20.0,
        "daily_change_pct": 0.0,
        "weekly_change_pct": 0.0,
        "sma50": 105.0,
        "sma200": 90.0,
        "observations": 250,
        "price_confidence": "LOW",
    }})

    # Un precio P25 durante tendencia bajista sigue siendo WATCH.
    deep_value_bearish_trend = replace(good, ticker="DEEPVALUE", metrics=SectorScanMetrics(current_price=80.0), evidence={"price_statistics": {
        "current_price": 80.0,
        "recommended_buy_price": 100.0,
        "current_percentile": 10.0,
        "daily_change_pct": 0.0,
        "weekly_change_pct": 0.0,
        "sma50": 90.0,
        "sma200": 100.0,
        "observations": 600,
        "price_confidence": "MEDIUM",
    }})
    # Retroceso dentro de una tendencia alcista confirmada (P50), sin estar en
    # descuento profundo respecto al histórico de 2 años.
    trend_pullback_only = replace(good, ticker="PULLBACK", metrics=SectorScanMetrics(current_price=130.0), evidence={"price_statistics": {
        "current_price": 130.0,
        "recommended_buy_price": 100.0,
        "current_percentile": 45.0,
        "daily_change_pct": 0.0,
        "weekly_change_pct": 0.0,
        "sma50": 120.0,
        "sma200": 100.0,
        "observations": 600,
        "price_confidence": "MEDIUM",
    }})
    # Ni descuento ni retroceso en tendencia alcista, y sin datos de SMA.
    no_entry_signal = replace(good, ticker="NO_SIGNAL", evidence={"price_statistics": {
        "current_price": 95.0,
        "recommended_buy_price": 100.0,
        "current_percentile": 60.0,
        "daily_change_pct": 0.0,
        "weekly_change_pct": 0.0,
        "observations": 600,
        "price_confidence": "MEDIUM",
    }})
    # El percentil >= 90 descalifica siempre, aunque el resto de señales sean
    # favorables (igual que el techo de ``portfolio`` en ``_is_price_entry_ok``).
    overvalued_ceiling = replace(good, ticker="CEILING", evidence={"price_statistics": {
        "current_price": 100.0,
        "recommended_buy_price": 100.0,
        "current_percentile": 92.0,
        "daily_change_pct": 0.0,
        "weekly_change_pct": 0.0,
        "sma50": 105.0,
        "sma200": 90.0,
        "observations": 600,
        "price_confidence": "MEDIUM",
    }})

    results = _apply_entry_timing_gate([
        good, extended, weak_history, deep_value_bearish_trend,
        trend_pullback_only, no_entry_signal, overvalued_ceiling,
    ])
    by_ticker = {candidate.ticker: candidate for candidate in results}

    assert by_ticker["ENTRY"].classification == "BUY"
    assert by_ticker["ENTRY"].deterministic_classification == "BUY"

    assert by_ticker["EXTENDED"].classification == "WATCH"
    assert by_ticker["EXTENDED"].deterministic_classification == "BUY"
    assert any("fuera de zona de entrada" in warning for warning in by_ticker["EXTENDED"].warnings)

    assert by_ticker["SHORT"].classification == "WATCH"
    assert any("histórico de precio insuficiente" in warning for warning in by_ticker["SHORT"].warnings)

    assert by_ticker["DEEPVALUE"].classification == "WATCH"
    assert any("P25 no habilita BUY" in warning for warning in by_ticker["DEEPVALUE"].warnings)

    falling_knife = replace(deep_value_bearish_trend, ticker="FALLING_KNIFE", evidence={"price_statistics": {
        "current_price": 80.0,
        "recommended_buy_price": 100.0,
        "current_percentile": 10.0,
        "daily_change_pct": -0.13,
        "weekly_change_pct": -0.18,
        "sma50": 90.0,
        "sma200": 100.0,
        "observations": 600,
        "price_confidence": "MEDIUM",
    }})
    falling_result = _apply_entry_timing_gate([falling_knife])[0]
    assert falling_result.classification == "WATCH"
    assert any("caída diaria fuerte" in warning for warning in falling_result.warnings)
    assert any("caída semanal fuerte" in warning for warning in falling_result.warnings)

    mismatched_quote = replace(
        good,
        ticker="QUOTE_MISMATCH",
        metrics=SectorScanMetrics(current_price=110.0),
    )
    mismatch_result = _apply_entry_timing_gate([mismatched_quote])[0]
    assert mismatch_result.classification == "WATCH"
    assert any("cotizaciones desalineadas" in warning for warning in mismatch_result.warnings)

    assert by_ticker["PULLBACK"].classification == "BUY"
    assert by_ticker["PULLBACK"].evidence["entry_timing"]["approved_entry_price"] == 130.0
    assert by_ticker["PULLBACK"].evidence["entry_timing"]["path"] == "trend_pullback"

    assert by_ticker["NO_SIGNAL"].classification == "WATCH"
    assert any("fuera de zona de entrada" in warning for warning in by_ticker["NO_SIGNAL"].warnings)

    assert by_ticker["CEILING"].classification == "WATCH"
    assert any("sobrevaloración histórica" in warning for warning in by_ticker["CEILING"].warnings)



def test_extreme_fcf_yield_is_excluded_as_suspect() -> None:
    candidate = analyze_sector_candidates([_record(
        "YIELD", revenue=100, marketCap=100, netIncomeToCommon=20,
        totalDebt=5, freeCashflow=40, beta=1.0,
    )])[0]

    assert candidate.metrics.fcf_yield is None
    assert candidate.metrics.fcf_yield_suspect is True
    assert candidate.classification == "EXCLUDED"
    assert any("FCF yield > 30%" in reason for reason in candidate.exclusion_reasons)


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


def test_ai_rejects_fabricated_multiple_or_entry_price(monkeypatch) -> None:
    candidates = analyze_sector_candidates([_record(
        "BUYME", revenue=100, marketCap=100, netIncomeToCommon=20,
        totalDebt=5, freeCashflow=15, revenueGrowth=.2, beta=.8,
    )], minimum_comparable_group_size=1)
    candidates = tuple(replace(
        candidate,
        evidence={"price_statistics": {"recommended_buy_price": 100.0}},
    ) for candidate in candidates)
    monkeypatch.setattr("investmentops.analysis_engines.prompts.load_prompt", lambda name: "prompt")
    monkeypatch.setattr("investmentops.ai_providers.resolve_agent_provider", lambda name, cfg: SimpleNamespace(provider="fake"))

    class FakeProvider:
        def complete(self, prompt, data):
            return SimpleNamespace(content=(
                "Decisión global: BUY\n"
                "BUYME: BUY | Entrada: 120 | P/E 99 | Motivo: barato | Riesgo: bajo"
            ))

    monkeypatch.setattr("investmentops.ai_providers.build_ai_provider", lambda provider, config, timeout: FakeProvider())
    verified, summary, available = verify_sector_scan_with_ai(candidates, config={})

    assert available is True
    assert verified[0].classification == "WATCH"
    assert verified[0].ai_verified is False
    assert "Decisión global: WAIT" in summary


def test_ai_rejects_unquantified_fundamental_claims(monkeypatch) -> None:
    candidates = analyze_sector_candidates([_record(
        "BUYME", revenue=100, marketCap=100, netIncomeToCommon=20,
        totalDebt=5, freeCashflow=15, revenueGrowth=.2, beta=.8,
    )], minimum_comparable_group_size=1)
    candidates = tuple(replace(
        candidate,
        evidence={"price_statistics": {"recommended_buy_price": 100.0}},
    ) for candidate in candidates)
    monkeypatch.setattr("investmentops.analysis_engines.prompts.load_prompt", lambda name: "prompt")
    monkeypatch.setattr(
        "investmentops.ai_providers.resolve_agent_provider",
        lambda name, cfg: SimpleNamespace(provider="fake"),
    )

    class FakeProvider:
        def complete(self, prompt, data):
            return SimpleNamespace(content=(
                "Decisión global: BUY\n"
                "BUYME: BUY | Entrada: 100 | FCF yield atractivo y margen neto sólido | "
                "deuda moderada y beta baja"
            ))

    monkeypatch.setattr(
        "investmentops.ai_providers.build_ai_provider",
        lambda provider, config, timeout: FakeProvider(),
    )

    verified, summary, available = verify_sector_scan_with_ai(candidates, config={})

    assert available is True
    assert verified[0].classification == "WATCH"
    assert verified[0].ai_verified is False
    assert "Decisión global: WAIT" in summary


def test_report_orders_eligible_candidates_first_and_shows_price_and_counts() -> None:
    eligible = SectorScanCandidate(
        ticker="GOOD", company_name="Good Co", sector="Technology", industry="Software",
        metrics=SectorScanMetrics(
            current_price=12.5, pe=10.0, fcf_yield=0.08,
        ),
        absolute_score=0.8, relative_score=1.0, classification="BUY",
        metrics_used=("pe", "fcf_yield"), valuation_basis=("FCF yield", "P/E"),
        global_rank=1, ai_verified=True,
        deterministic_classification="BUY",
        evidence={"price_statistics": {
            "current_price": 12.5,
            "recommended_buy_price": 11.5,
            "current_percentile": 22.0,
            "daily_change_pct": 0.0,
            "weekly_change_pct": 0.0,
            "sma50": 12.0,
            "sma200": 11.0,
        }, "entry_timing": {"approved_entry_price": 12.5}},
    )
    excluded = SectorScanCandidate(
        ticker="BAD", company_name="Bad Co", sector="Technology", industry="Software",
        absolute_score=0.99, classification="EXCLUDED", exclusion_reasons=("precio inferior a $5.00",),
    )
    report = render_sector_scan_report(SectorScanResult(
        universe_size=3,
        candidates=(excluded, eligible),
        buy=(eligible,),
        excluded=(excluded,),
        sector_counts={"Technology": 2},
        received_count=4,
        unique_ticker_count=3,
        duplicate_count=1,
        analyzed_count=2,
        ai_verified=True,
    ))

    assert report.index("| 1 | GOOD |") < report.index("| — | BAD |")
    assert "Tickers recibidos: 4" in report
    assert "Duplicados económicos eliminados: 1" in report
    assert "$12.50" in report and "$11.50" in report and "22%" in report
    assert "FCF yield 8.0%" in report and "P/E 10.00" in report
    assert "BUY validado" in report
    assert "SMA50 USD" in report and "ALCISTA" in report
    assert "Precio timing USD" in report and "Cambio 1d" in report and "Cambio 5d" in report
    assert "Entrada BUY USD" in report
    assert "$12.50" in report


def test_excluded_candidates_have_no_global_rank() -> None:
    candidates = analyze_sector_candidates([
        _record("GOOD", revenue=100, marketCap=100, netIncomeToCommon=10, freeCashflow=10, totalDebt=5, beta=1),
        _record("BAD", revenue=-1, marketCap=100, netIncomeToCommon=10, freeCashflow=10, totalDebt=5, beta=1),
    ])

    excluded = next(candidate for candidate in candidates if candidate.ticker == "BAD")
    assert excluded.classification == "EXCLUDED"
    assert excluded.global_rank is None


def test_deduplicates_cross_listings_and_share_classes() -> None:
    records = deduplicate_sector_records([
        {"ticker": "ZTO", "info": {"longName": "ZTO Express (Cayman) Inc."}},
        {"ticker": "ZTOB.F", "info": {"longName": "ZTO Express (Cayman) Inc."}},
        {"ticker": "GOOG", "info": {"longName": "Alphabet Inc."}},
        {"ticker": "GOOGL", "info": {"longName": "Alphabet Inc."}},
    ])

    assert [record["ticker"] for record in records] == ["ZTO", "GOOGL"]


def test_cross_listing_deduplication_is_independent_of_input_order() -> None:
    first_listing = {"ticker": "ZTOB.F", "info": {"longName": "ZTO Express (Cayman) Inc."}}
    preferred_listing = {"ticker": "ZTO", "info": {"longName": "ZTO Express (Cayman) Inc."}}
    other_company = {"ticker": "AAA", "info": {"longName": "Other Company Inc."}}

    forward = deduplicate_sector_records([first_listing, preferred_listing, other_company])
    reverse = deduplicate_sector_records([other_company, preferred_listing, first_listing])

    assert {record["ticker"] for record in forward} == {record["ticker"] for record in reverse}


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


def test_global_scan_limit_is_independent_of_input_order(monkeypatch) -> None:
    infos = {
        ticker: {
            "sector": "Technology",
            "industry": "Software",
            "shortName": ticker,
        }
        for ticker in ("A", "B", "C")
    }
    monkeypatch.setattr("investmentops.sector_scan._fetch_info", lambda ticker: infos[ticker])

    forward = scan_sector_universe(["B", "A", "C"], limit=2)
    reverse = scan_sector_universe(["C", "A", "B"], limit=2)

    assert {candidate.ticker for candidate in forward.candidates} == {
        candidate.ticker for candidate in reverse.candidates
    }


def test_sector_market_universe_uses_dedicated_profile_and_adds_sector_seeds(monkeypatch) -> None:
    captured = {}

    def provider_universe(**kwargs):
        captured.update(kwargs)
        return ["MSFT", "CUSTOM", "MSFT"]

    monkeypatch.setattr(
        "investmentops.data_providers.yfinance_screener.get_combined_universe",
        provider_universe,
    )

    universe = resolve_sector_scan_universe(limit_per_sector=1)

    seed_tickers = {ticker for tickers in SECTOR_UNIVERSE_SEEDS.values() for ticker in tickers[:1]}
    assert seed_tickers.issubset(set(universe))
    assert "CUSTOM" in universe
    assert universe.count("MSFT") == 1
    assert len(universe) == len(seed_tickers) + 1
    assert captured["profile"] == "sector_scan"
    assert captured["limit_per_screener"] == 20


def test_combined_sector_scan_profile_merges_and_deduplicates_providers(monkeypatch) -> None:
    from investmentops.data_providers.yfinance_screener import get_combined_universe

    calls = []

    def provider_result(source, tickers, **kwargs):
        calls.append((source, kwargs["profile"], kwargs["limit_per_screener"]))
        return tickers

    monkeypatch.setattr(
        "investmentops.data_providers.fmp_screener.get_comprehensive_universe",
        lambda **kwargs: provider_result("fmp", ["FMP", "SHARED"], **kwargs),
    )
    monkeypatch.setattr(
        "investmentops.data_providers.yfinance_screener.get_yfinance_universe",
        lambda **kwargs: provider_result("yfinance", ["YF", "SHARED"], **kwargs),
    )
    monkeypatch.setattr(
        "investmentops.data_providers.yfinance_screener.get_yahooquery_universe",
        lambda **kwargs: provider_result("yahooquery", ["YQ", "FMP"], **kwargs),
    )

    tickers = get_combined_universe(config={}, limit_per_screener=15, profile="sector_scan")

    assert tickers == ["FMP", "SHARED", "YF", "YQ"]
    assert calls == [
        ("fmp", "sector_scan", 15),
        ("yfinance", "sector_scan", 15),
        ("yahooquery", "sector_scan", 15),
    ]


def test_sector_market_universe_order_is_independent_of_provider_order(monkeypatch) -> None:
    provider_tickers = ["ZZZ", "AAA"]
    monkeypatch.setattr(
        "investmentops.data_providers.yfinance_screener.get_combined_universe",
        lambda **kwargs: provider_tickers,
    )

    first = resolve_sector_scan_universe(limit_per_sector=1)
    provider_tickers.reverse()
    second = resolve_sector_scan_universe(limit_per_sector=1)

    assert first == second


def test_sector_scan_profile_uses_fmp_discovery_screeners() -> None:
    from investmentops.data_providers.fmp_screener import FMPScreener

    screener = FMPScreener.__new__(FMPScreener)
    called = []
    expected = {
        "value_stocks",
        "growth_stocks",
        "small_cap_gainers",
        "mid_cap_gainers",
        "large_cap_gainers",
        "momentum",
    }
    all_discovery_methods = {*expected, "growth_tech"}

    def fake_screener(name):
        def run(limit):
            called.append(name)
            return [{"symbol": name.upper()}]

        return run

    for name in all_discovery_methods:
        setattr(screener, name, fake_screener(name))

    result = screener.all_screeners(limit_per_screener=12, profile="sector_scan")

    assert set(called) == expected
    assert result == sorted(name.upper() for name in expected)


def test_sector_scan_profile_uses_verified_yahooquery_sector_screeners(monkeypatch) -> None:
    import sys

    from investmentops.data_providers.universe_profiles import SECTOR_SCAN_SCREENERS
    from investmentops.data_providers.yfinance_screener import get_yahooquery_universe

    called = []
    available = set(SECTOR_SCAN_SCREENERS) | {"growth_technology_stocks"}

    class FakeScreener:
        available_screeners = available

        def get_screeners(self, names, count):
            called.extend(names)
            return {name: {"quotes": [{"symbol": name.upper()}]} for name in names}

    monkeypatch.setitem(sys.modules, "yahooquery", SimpleNamespace(Screener=FakeScreener))

    result = get_yahooquery_universe(profile="sector_scan", limit_per_screener=7)

    assert called == SECTOR_SCAN_SCREENERS
    assert "MS_UTILITIES" in result
    assert "UTILITIES_REGULATED_ELECTRIC" in result
    assert "BIOTECHNOLOGY" in result
    assert "GROWTH_TECHNOLOGY_STOCKS" not in result


def test_sector_scan_profile_uses_broad_yfinance_queries(monkeypatch) -> None:
    from investmentops.data_providers.universe_profiles import SECTOR_SCAN_QUERIES
    from investmentops.data_providers.yfinance_screener import get_yfinance_universe

    called = []

    def fake_screen(query, count):
        called.append(query)
        return {"quotes": []}

    monkeypatch.setattr("investmentops.data_providers.yfinance_screener.yf.screen", fake_screen)
    monkeypatch.setattr(
        "investmentops.data_providers.yfinance_screener.yf.Ticker",
        lambda index: SimpleNamespace(info={}),
    )

    get_yfinance_universe(limit_per_screener=9, profile="sector_scan")

    assert called == SECTOR_SCAN_QUERIES


def test_sector_limit_is_independent_of_provider_order(monkeypatch) -> None:
    infos = {
        "A": {"sector": "Energy", "industry": "Oil", "shortName": "A"},
        "B": {"sector": "Energy", "industry": "Oil", "shortName": "B"},
        "C": {"sector": "Technology", "industry": "Software", "shortName": "C"},
    }
    monkeypatch.setattr("investmentops.sector_scan._fetch_info", lambda ticker: infos[ticker])

    forward = scan_sector_universe(["A", "B", "C"], limit_per_sector=1)
    reverse = scan_sector_universe(["C", "B", "A"], limit_per_sector=1)

    assert {candidate.ticker for candidate in forward.candidates} == {
        candidate.ticker for candidate in reverse.candidates
    }


def test_sec_edgar_filings_are_attached_as_buy_review_evidence(monkeypatch) -> None:
    candidate = SectorScanCandidate(
        ticker="SECX", company_name="Example", sector="Technology", industry="Software",
        absolute_score=0.9, relative_score=1.0, classification="BUY", global_rank=1,
    )
    monkeypatch.setattr(
        "investmentops.analysis_engines.price_statistics.calculate_price_statistics",
        lambda ticker, years: _create_empty_result(),
    )
    monkeypatch.setattr("investmentops.core.orchestrator.fetch_and_normalize_news", lambda *args, **kwargs: [])
    monkeypatch.setattr("investmentops.core.orchestrator._fetch_sector_news", lambda *args, **kwargs: [])
    monkeypatch.setattr("investmentops.core.orchestrator._fetch_analyst_ratings", lambda *args, **kwargs: {})
    monkeypatch.setattr("investmentops.sec_edgar.fetch_filings_metadata", lambda ticker, limit: [{"form": "10-K", "filing_date": "2026-03-01", "filing_href": "https://sec.example/filing"}])
    monkeypatch.setattr("investmentops.sec_edgar.analyze_filings_for_insights", lambda ticker, limit: [{"material_8k": False, "guidance_change": None}])

    enriched = _enrich_with_sector_evidence([candidate], config={})[0]

    assert enriched.evidence["sec_filings"][0]["form"] == "10-K"
    assert enriched.evidence["sec_insights"][0]["material_8k"] is False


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
            evidence={"price_statistics": {"recommended_buy_price": 100.0}},
        )
        for rank in range(31, 0, -1)
    )
    captured = {}

    class FakeProvider:
        def complete(self, prompt, data):
            captured["tickers"] = [item["ticker"] for item in data["candidates"]]
            return SimpleNamespace(content="Decisión global: BUY\nRANK01: BUY | Entrada: 100")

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
    assert result.excluded[0].absolute_score is None
    assert result.excluded[0].global_rank is None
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


def test_scan_applies_entry_gate_when_ai_is_disabled(monkeypatch) -> None:
    candidate = SectorScanCandidate(
        ticker="ENTRY", company_name="Entry Co", sector="Technology", industry="Software",
        metrics=SectorScanMetrics(current_price=120.0),
        classification="BUY",
    )
    monkeypatch.setattr("investmentops.sector_scan._fetch_info", lambda ticker: {})
    monkeypatch.setattr("investmentops.sector_scan.analyze_sector_candidates", lambda records, **kwargs: (candidate,))
    monkeypatch.setattr(
        "investmentops.sector_scan._enrich_with_sector_evidence",
        lambda candidates, **kwargs: tuple(replace(item, evidence={"price_statistics": {
            "current_price": 120.0,
            "recommended_buy_price": 100.0,
            "current_percentile": 80.0,
            "daily_change_pct": 0.0,
            "weekly_change_pct": 0.0,
            "sma50": 120.0,
            "sma200": 110.0,
            "observations": 600,
            "price_confidence": "HIGH",
        }}) for item in candidates),
    )

    result = scan_sector_universe(["ENTRY"], verify_with_ai=False)

    assert result.buy == ()
    assert result.watch[0].classification == "WATCH"
    assert any("fuera de zona de entrada" in warning for warning in result.watch[0].warnings)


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
    candidate = analyze_sector_candidates([{"ticker": "FALLBACK", "info": info}])[0]
    assert candidate.metrics.current_price == 12.0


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
    assert "Métricas" in report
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
    assert comparison.portfolio_top == ("A", "B")
    assert comparison.sector_scan_top == ("A",)
    assert "Top sector-scan elegible: A" in rendered
