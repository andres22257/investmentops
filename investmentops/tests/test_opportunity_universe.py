from __future__ import annotations

from unittest.mock import Mock

from investmentops.data_providers.fmp_screener import FMPScreener
from investmentops.data_providers.universe_profiles import (
    OPPORTUNITY_QUERIES,
    OPPORTUNITY_SCREENERS,
)


def test_opportunity_profile_is_broad_and_segmented() -> None:
    assert len(OPPORTUNITY_SCREENERS) >= 20
    assert len(OPPORTUNITY_QUERIES) >= 8
    assert "aggressive_small_caps" in OPPORTUNITY_SCREENERS
    assert "large_cap_gainers" in OPPORTUNITY_SCREENERS
    assert "undervalued_growth_stocks" in OPPORTUNITY_SCREENERS


def test_fmp_opportunity_profile_executes_all_market_sources() -> None:
    screener = FMPScreener.__new__(FMPScreener)
    methods = (
        "most_active", "day_gainers", "day_losers", "unusual_volume",
        "most_volatile", "momentum", "small_cap_gainers", "mid_cap_gainers",
        "large_cap_gainers", "growth_tech", "growth_stocks", "value_stocks",
        "recent_ipo",
    )
    mocks = {name: Mock(return_value=[{"symbol": name}]) for name in methods}
    for name, mocked in mocks.items():
        setattr(screener, name, mocked)

    result = screener.all_screeners(limit_per_screener=200, profile="opportunity")

    assert set(result) == {name.upper() for name in methods}
    for mocked in mocks.values():
        mocked.assert_called_once_with(limit=200)
