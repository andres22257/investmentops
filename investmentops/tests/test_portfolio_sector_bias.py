from investmentops.core.orchestrator import (
    _normalize_growth_rate,
    _slice_portfolio_shortlist,
)
from investmentops.data_providers.universe_profiles import (
    INVESTMENT_QUERIES,
    INVESTMENT_SCREENERS,
    _PORTFOLIO_SECTORS,
)


def _entry(ticker: str, sector: str, industry: str):
    return type(
        "Entry",
        (),
        {"ticker": ticker, "metrics": {"sector": sector, "industry": industry}},
    )()


def test_growth_rate_does_not_treat_20_percent_as_a_commodity_boom() -> None:
    modest = _normalize_growth_rate(0.20)
    boom = _normalize_growth_rate(0.80)

    assert 0.0 < modest < 1.0
    assert modest < boom
    assert boom < 1.0
    assert _normalize_growth_rate(0) == 0.0
    assert _normalize_growth_rate(None) == 0.0


def test_shortlist_caps_gold_miners_and_keeps_other_sectors() -> None:
    entries = [
        _entry("GOLD1", "Basic Materials", "Gold"),
        _entry("GOLD2", "Basic Materials", "Gold"),
        _entry("GOLD3", "Basic Materials", "Gold"),
        _entry("GOLD4", "Basic Materials", "Gold"),
        _entry("BANK", "Financial Services", "Banks - Regional"),
        _entry("TECH", "Technology", "Software"),
        _entry("HEALTH", "Healthcare", "Drug Manufacturers"),
        _entry("STAPLE", "Consumer Defensive", "Packaged Foods"),
        _entry("INDU", "Industrials", "Farm & Heavy Construction Machinery"),
    ]
    shortlist = _slice_portfolio_shortlist(
        entries,
        6,
        config={
            "portfolio": {
                "max_shortlist_per_sector": 4,
                "max_shortlist_per_industry": 2,
            }
        },
    )
    tickers = [entry.ticker for entry in shortlist]
    gold = [ticker for ticker in tickers if ticker.startswith("GOLD")]

    assert len(shortlist) == 6
    assert len(gold) == 2
    assert "HEALTH" in tickers
    assert "STAPLE" in tickers
    assert "INDU" in tickers


def test_shortlist_fills_from_overflow_when_universe_is_one_sector() -> None:
    entries = [_entry(f"GOLD{i}", "Basic Materials", "Gold") for i in range(8)]
    shortlist = _slice_portfolio_shortlist(
        entries,
        5,
        config={
            "portfolio": {
                "max_shortlist_per_sector": 2,
                "max_shortlist_per_industry": 2,
            }
        },
    )

    assert [entry.ticker for entry in shortlist] == [
        "GOLD0",
        "GOLD1",
        "GOLD2",
        "GOLD3",
        "GOLD4",
    ]


def test_investment_universe_covers_non_tech_sectors() -> None:
    assert "medical_devices" in INVESTMENT_SCREENERS
    assert "biotechnology" in INVESTMENT_SCREENERS
    assert "Healthcare" in _PORTFOLIO_SECTORS
    assert "Industrials" in _PORTFOLIO_SECTORS
    assert "Consumer Defensive" in _PORTFOLIO_SECTORS
    assert len(INVESTMENT_QUERIES) >= 4 + len(_PORTFOLIO_SECTORS)
