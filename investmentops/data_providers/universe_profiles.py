"""Perfiles de universo independientes para los comandos de mercado."""

from __future__ import annotations

from yfinance import EquityQuery


INVESTMENT_SCREENERS = [
    "undervalued_growth_stocks",
    "aggressive_small_caps",
    "growth_technology_stocks",
    "undervalued_large_caps",
    "strong_undervalued_stocks",
    "morningstar_5_star_stocks",
    "undervalued_wide_moat_stocks",
    "solid_mid_cap_growth_stocks",
    "solid_large_growth_stocks",
]

INVESTMENT_QUERIES = [
    EquityQuery("and", [
        EquityQuery("gte", ["intradaymarketcap", 300_000_000]),
        EquityQuery("gte", ["intradayprice", 3]),
        EquityQuery("gt", ["epsgrowth.lasttwelvemonths", 15]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradaymarketcap", 300_000_000]),
        EquityQuery("lt", ["intradaymarketcap", 10_000_000_000]),
        EquityQuery("gte", ["intradayprice", 3]),
        EquityQuery("gt", ["epsgrowth.lasttwelvemonths", 15]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradaymarketcap", 10_000_000_000]),
        EquityQuery("gte", ["intradayprice", 5]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradaymarketcap", 300_000_000]),
        EquityQuery("gte", ["intradayprice", 3]),
        EquityQuery("gt", ["epsgrowth.lasttwelvemonths", 20]),
        EquityQuery("lt", ["peratio.lasttwelvemonths", 30]),
    ]),
]

TRADING_SCREENERS = [
    "most_active_stocks",
    "day_gainer_stocks",
    "day_loser_stocks",
    "small_cap_gainers",
    "aggressive_small_caps",
    "most_shorted_stocks",
    "most_active_penny_stocks",
    "recent_52_week_highs",
    "recent_52_week_lows",
    "bullish_stocks_right_now",
    "bearish_stocks_right_now",
    "upside_breakout_stocks",
]

TRADING_QUERIES = [
    EquityQuery("and", [
        EquityQuery("gte", ["intradayprice", 1]),
        EquityQuery("gt", ["dayvolume", 100_000]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradayprice", 1]),
        EquityQuery("gt", ["percentchange", 3]),
        EquityQuery("gt", ["dayvolume", 100_000]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradaymarketcap", 300_000_000]),
        EquityQuery("lt", ["intradaymarketcap", 2_000_000_000]),
        EquityQuery("gte", ["intradayprice", 1]),
        EquityQuery("gt", ["percentchange", 5]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradayprice", 2]),
        EquityQuery("gt", ["percentchange", 2]),
        EquityQuery("gt", ["dayvolume", 500_000]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradayprice", 1]),
        EquityQuery("lt", ["intradayprice", 10]),
        EquityQuery("gt", ["percentchange", 3]),
        EquityQuery("gt", ["dayvolume", 500_000]),
    ]),
]

OPPORTUNITY_SCREENERS = [
    "most_active_stocks",
    "day_gainer_stocks",
    "small_cap_gainers",
    "mid_cap_gainers",
    "large_cap_gainers",
    "aggressive_small_caps",
    "recent_52_week_lows",
    "recent_52_week_highs",
    "upside_breakout_stocks",
    "most_volatile_stocks",
    "undervalued_growth_stocks",
    "strong_undervalued_stocks",
    "high_growth_stocks",
    "most_watched_tickers",
    "latest_analyst_upgraded_stocks",
    "price_target_upgrades",
    "earnings_growth",
    "earnings_gainers",
    "stocks_with_most_institutional_buyers",
    "analyst_strong_buy_stocks",
    "semiconductors",
    "software_application",
    "software_infrastructure",
    "biotechnology",
    "medical_devices",
    "aerospace_defense",
]

SECTOR_SCAN_SCREENERS = [
    "ms_basic_materials",
    "ms_communication_services",
    "ms_consumer_cyclical",
    "ms_consumer_defensive",
    "ms_energy",
    "ms_financial_services",
    "ms_healthcare",
    "ms_industrials",
    "ms_real_estate",
    "ms_technology",
    "ms_utilities",
    "aerospace_defense",
    "biotechnology",
    "medical_devices",
    "other_industrial_metals_mining",
    "reit_healthcare_facilities",
    "reit_industrial",
    "top_energy_us",
    "utilities_regulated_electric",
    "utilities_renewable",
]

SECTOR_SCAN_QUERIES = [
    EquityQuery("lt", ["intradaymarketcap", 2_000_000_000]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradaymarketcap", 2_000_000_000]),
        EquityQuery("lt", ["intradaymarketcap", 10_000_000_000]),
    ]),
    EquityQuery("gte", ["intradaymarketcap", 10_000_000_000]),
]

OPPORTUNITY_QUERIES = [
    EquityQuery("and", [
        EquityQuery("gte", ["intradayprice", 2]),
        EquityQuery("gt", ["dayvolume", 100_000]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradaymarketcap", 300_000_000]),
        EquityQuery("lt", ["intradaymarketcap", 10_000_000_000]),
        EquityQuery("gte", ["intradayprice", 2]),
        EquityQuery("gt", ["dayvolume", 100_000]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradayprice", 2]),
        EquityQuery("gt", ["percentchange", 2]),
        EquityQuery("gt", ["dayvolume", 250_000]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradaymarketcap", 300_000_000]),
        EquityQuery("lt", ["intradaymarketcap", 2_000_000_000]),
        EquityQuery("gte", ["intradayprice", 2]),
        EquityQuery("gt", ["epsgrowth.lasttwelvemonths", 10]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradaymarketcap", 2_000_000_000]),
        EquityQuery("lt", ["intradaymarketcap", 10_000_000_000]),
        EquityQuery("gte", ["intradayprice", 2]),
        EquityQuery("gt", ["epsgrowth.lasttwelvemonths", 10]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradaymarketcap", 10_000_000_000]),
        EquityQuery("gte", ["intradayprice", 5]),
        EquityQuery("gt", ["percentchange", 1]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradayprice", 3]),
        EquityQuery("lt", ["peratio.lasttwelvemonths", 35]),
        EquityQuery("gt", ["epsgrowth.lasttwelvemonths", 5]),
    ]),
    EquityQuery("and", [
        EquityQuery("gte", ["intradayprice", 3]),
        EquityQuery("gt", ["percentchange", 0]),
        EquityQuery("gt", ["dayvolume", 50_000]),
    ]),
]