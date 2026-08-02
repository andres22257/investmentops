"""Pruebas para las estadísticas agregadas de una serie de estados
financieros (investmentops.analysis_engines.trends.calculate_series_statistics).

Complementan `test_analysis_engines_trend_assembly.py` (que cubre el
ensamblado del resultado del motor) probando específicamente las
magnitudes que añaden contexto cuantitativo a la clasificación
cualitativa ya existente: tasa compuesta de crecimiento, volatilidad y
consistencia de esa variación, evolución del margen neto, peor caída
acumulada y proporción de periodos rentables.

Igual que el resto del módulo, se comprueba que ninguna estadística no
calculable produce un valor inventado: siempre es ``None`` con una
advertencia explícita.
"""

from datetime import date

from investmentops.analysis_engines.trends import (
    EMPTY_SERIES_STATISTICS_WARNING,
    NET_INCOME_CAGR_WARNING,
    NET_MARGIN_TREND_WARNING,
    REVENUE_CAGR_WARNING,
    REVENUE_VOLATILITY_WARNING,
    calculate_series_statistics,
)
from investmentops.data_layer import FinancialStatement, FinancialStatementSeries


def _statement(
    period_end: date, revenue: float, net_income: float
) -> FinancialStatement:
    return FinancialStatement(
        revenue=revenue,
        net_income=net_income,
        debt=100_000.0,
        source="fmp",
        period_end=period_end,
    )


def _series(*statements: FinancialStatement) -> FinancialStatementSeries:
    """Construye una serie ordenada del periodo más reciente al más antiguo."""
    return FinancialStatementSeries(ticker="AAPL", statements=list(statements))


# --- CAGR -----------------------------------------------------------------------


def test_cagr_is_calculated_over_the_full_series() -> None:
    # Ingresos que se duplican en 3 saltos (100 -> 200): CAGR ~ 26%.
    series = _series(
        _statement(date(2025, 12, 31), 200.0, 20.0),
        _statement(date(2024, 12, 31), 160.0, 16.0),
        _statement(date(2023, 12, 31), 130.0, 13.0),
        _statement(date(2022, 12, 31), 100.0, 10.0),
    )

    stats = calculate_series_statistics(series)

    assert stats.revenue_cagr is not None
    assert stats.revenue_cagr == (200.0 / 100.0) ** (1 / 3) - 1


def test_cagr_is_none_when_an_endpoint_is_not_positive() -> None:
    # Un periodo con pérdidas en un extremo hace la CAGR de beneficios no
    # interpretable, pero no afecta a la de ingresos.
    series = _series(
        _statement(date(2025, 12, 31), 200.0, 20.0),
        _statement(date(2024, 12, 31), 100.0, -5.0),
    )

    stats = calculate_series_statistics(series)

    assert stats.revenue_cagr is not None
    assert stats.net_income_cagr is None
    assert NET_INCOME_CAGR_WARNING in stats.warnings


# --- Volatilidad y consistencia -------------------------------------------------


def test_volatility_distinguishes_steady_growth_from_erratic_growth() -> None:
    steady = _series(
        _statement(date(2025, 12, 31), 121.0, 12.1),
        _statement(date(2024, 12, 31), 110.0, 11.0),
        _statement(date(2023, 12, 31), 100.0, 10.0),
    )
    erratic = _series(
        _statement(date(2025, 12, 31), 121.0, 12.1),
        _statement(date(2024, 12, 31), 60.0, 6.0),
        _statement(date(2023, 12, 31), 100.0, 10.0),
    )

    steady_stats = calculate_series_statistics(steady)
    erratic_stats = calculate_series_statistics(erratic)

    assert steady_stats.revenue_growth_volatility is not None
    assert erratic_stats.revenue_growth_volatility is not None
    assert (
        erratic_stats.revenue_growth_volatility
        > steady_stats.revenue_growth_volatility
    )


def test_volatility_is_none_with_a_single_calculable_variation() -> None:
    series = _series(
        _statement(date(2025, 12, 31), 110.0, 11.0),
        _statement(date(2024, 12, 31), 100.0, 10.0),
    )

    stats = calculate_series_statistics(series)

    assert stats.revenue_growth_volatility is None
    assert REVENUE_VOLATILITY_WARNING in stats.warnings


def test_consistency_is_the_share_of_positive_variations() -> None:
    series = _series(
        _statement(date(2025, 12, 31), 121.0, 12.1),
        _statement(date(2024, 12, 31), 60.0, 6.0),
        _statement(date(2023, 12, 31), 100.0, 10.0),
    )

    stats = calculate_series_statistics(series)

    # Dos saltos: uno positivo (60 -> 121) y uno negativo (100 -> 60).
    assert stats.revenue_growth_consistency == 0.5


# --- Margen neto ----------------------------------------------------------------


def test_margin_compression_is_detected_even_when_revenue_grows() -> None:
    # Ingresos crecientes pero margen que se estrecha del 20% al 10%: el
    # caso que la tendencia agregada por sí sola oculta por completo.
    series = _series(
        _statement(date(2025, 12, 31), 300.0, 30.0),
        _statement(date(2024, 12, 31), 200.0, 30.0),
        _statement(date(2023, 12, 31), 100.0, 20.0),
    )

    stats = calculate_series_statistics(series)

    assert stats.net_margin_trend == "compresion"
    assert stats.net_margin_latest == 0.1
    assert stats.net_margin_change is not None
    assert stats.net_margin_change < 0


def test_margin_expansion_is_detected() -> None:
    series = _series(
        _statement(date(2025, 12, 31), 300.0, 60.0),
        _statement(date(2024, 12, 31), 200.0, 30.0),
        _statement(date(2023, 12, 31), 100.0, 10.0),
    )

    stats = calculate_series_statistics(series)

    assert stats.net_margin_trend == "expansion"
    assert stats.net_margin_change is not None
    assert stats.net_margin_change > 0


def test_margin_by_period_is_none_for_periods_with_zero_revenue() -> None:
    series = _series(
        _statement(date(2025, 12, 31), 100.0, 10.0),
        _statement(date(2024, 12, 31), 0.0, -5.0),
    )

    stats = calculate_series_statistics(series)

    assert stats.net_margin_by_period["2024-12-31"] is None
    assert stats.net_margin_by_period["2025-12-31"] == 0.1
    assert stats.net_margin_trend is None
    assert NET_MARGIN_TREND_WARNING in stats.warnings


# --- Caída acumulada y rentabilidad ---------------------------------------------


def test_max_drawdown_measures_the_worst_fall_from_a_previous_peak() -> None:
    # Ingresos 100 -> 200 -> 120 -> 150: la peor caída es 200 -> 120 (40%).
    series = _series(
        _statement(date(2025, 12, 31), 150.0, 15.0),
        _statement(date(2024, 12, 31), 120.0, 12.0),
        _statement(date(2023, 12, 31), 200.0, 20.0),
        _statement(date(2022, 12, 31), 100.0, 10.0),
    )

    stats = calculate_series_statistics(series)

    assert stats.revenue_max_drawdown is not None
    assert abs(stats.revenue_max_drawdown - 0.4) < 1e-9


def test_max_drawdown_is_zero_for_a_never_declining_series() -> None:
    series = _series(
        _statement(date(2025, 12, 31), 200.0, 20.0),
        _statement(date(2024, 12, 31), 150.0, 15.0),
        _statement(date(2023, 12, 31), 100.0, 10.0),
    )

    stats = calculate_series_statistics(series)

    assert stats.revenue_max_drawdown == 0.0


def test_profitable_period_ratio_counts_periods_with_positive_net_income() -> None:
    series = _series(
        _statement(date(2025, 12, 31), 200.0, 20.0),
        _statement(date(2024, 12, 31), 150.0, -5.0),
        _statement(date(2023, 12, 31), 100.0, 10.0),
        _statement(date(2022, 12, 31), 90.0, -1.0),
    )

    stats = calculate_series_statistics(series)

    assert stats.profitable_period_ratio == 0.5
    assert stats.period_count == 4


# --- Casos degenerados ----------------------------------------------------------


def test_empty_series_produces_no_statistics_and_an_explicit_warning() -> None:
    stats = calculate_series_statistics(
        FinancialStatementSeries(ticker="AAPL", statements=[])
    )

    assert stats.revenue_cagr is None
    assert stats.net_margin_by_period == {}
    assert stats.period_count == 0
    assert EMPTY_SERIES_STATISTICS_WARNING in stats.warnings


def test_single_period_series_declares_what_is_not_calculable() -> None:
    stats = calculate_series_statistics(
        _series(_statement(date(2025, 12, 31), 100.0, 10.0))
    )

    assert stats.revenue_cagr is None
    assert stats.revenue_growth_volatility is None
    assert stats.revenue_max_drawdown is None
    assert stats.net_margin_latest == 0.1
    assert REVENUE_CAGR_WARNING in stats.warnings
