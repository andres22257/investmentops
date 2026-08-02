"""Pruebas para las estadísticas de grupo del motor de comparables
(investmentops.analysis_engines.comparables.calculate_peer_statistics).

Complementan `test_analysis_engines_comparables.py` (que cubre las
comparaciones uno-a-uno de `MetricComparison`) probando la posición de la
empresa dentro de la **distribución** del grupo: mediana, extremos,
percentil y prima/descuento. Es lo que convierte un dato suelto ("el P/E
es 25") en contexto accionable ("un 37% por debajo de la mediana del
sector").

Se comprueba en particular que los pares sin valor calculable de una
métrica se ignoran (no se tratan como cero, que arrastraría la mediana) y
que ninguna estadística no calculable produce un valor inventado.
"""

from datetime import date

from investmentops.analysis_engines.comparables import (
    EntityMetrics,
    calculate_peer_statistics,
)


def _metrics(
    ticker: str,
    *,
    net_margin: float | None = 0.1,
    debt_to_revenue: float | None = 0.5,
    price_to_earnings: float | None = 20.0,
    price_to_sales: float | None = 2.0,
) -> EntityMetrics:
    return EntityMetrics(
        ticker=ticker,
        net_margin=net_margin,
        debt_to_revenue=debt_to_revenue,
        price_to_earnings=price_to_earnings,
        price_to_sales=price_to_sales,
        warnings=[],
    )


# --- Estadísticas del grupo -----------------------------------------------------


def test_median_and_range_summarise_the_peer_group() -> None:
    company = _metrics("AAPL", price_to_earnings=25.0)
    peers = [
        _metrics("MSFT", price_to_earnings=30.0),
        _metrics("GOOG", price_to_earnings=40.0),
        _metrics("AMZN", price_to_earnings=50.0),
    ]

    stats = calculate_peer_statistics(company, peers, "price_to_earnings")

    assert stats.peer_count == 3
    assert stats.median == 40.0
    assert stats.minimum == 30.0
    assert stats.maximum == 50.0
    assert stats.mean == 40.0


def test_median_is_not_distorted_by_a_single_extreme_peer() -> None:
    company = _metrics("AAPL", price_to_earnings=25.0)
    peers = [
        _metrics("MSFT", price_to_earnings=20.0),
        _metrics("GOOG", price_to_earnings=22.0),
        _metrics("EXTREME", price_to_earnings=900.0),
    ]

    stats = calculate_peer_statistics(company, peers, "price_to_earnings")

    assert stats.median == 22.0
    assert stats.mean is not None
    assert stats.mean > 300.0


def test_percentile_places_the_company_within_the_group() -> None:
    company = _metrics("AAPL", price_to_earnings=35.0)
    peers = [
        _metrics("A", price_to_earnings=10.0),
        _metrics("B", price_to_earnings=20.0),
        _metrics("C", price_to_earnings=40.0),
        _metrics("D", price_to_earnings=50.0),
    ]

    stats = calculate_peer_statistics(company, peers, "price_to_earnings")

    # Dos de los cuatro pares tienen un P/E menor que el de la empresa.
    assert stats.percentile == 0.5


def test_vs_median_expresses_the_discount_against_the_group() -> None:
    company = _metrics("AAPL", price_to_earnings=25.0)
    peers = [
        _metrics("A", price_to_earnings=40.0),
        _metrics("B", price_to_earnings=40.0),
    ]

    stats = calculate_peer_statistics(company, peers, "price_to_earnings")

    assert stats.vs_median is not None
    assert abs(stats.vs_median - (-0.375)) < 1e-9


def test_vs_median_expresses_the_premium_against_the_group() -> None:
    company = _metrics("AAPL", net_margin=0.30)
    peers = [_metrics("A", net_margin=0.10), _metrics("B", net_margin=0.10)]

    stats = calculate_peer_statistics(company, peers, "net_margin")

    assert stats.vs_median is not None
    assert abs(stats.vs_median - 2.0) < 1e-9


# --- Casos degenerados ----------------------------------------------------------


def test_peers_without_a_calculable_value_are_ignored_not_treated_as_zero() -> None:
    company = _metrics("AAPL", price_to_earnings=25.0)
    peers = [
        _metrics("A", price_to_earnings=30.0),
        _metrics("LOSSMAKER", price_to_earnings=None),
        _metrics("B", price_to_earnings=50.0),
    ]

    stats = calculate_peer_statistics(company, peers, "price_to_earnings")

    assert stats.peer_count == 2
    assert stats.median == 40.0
    assert stats.minimum == 30.0


def test_no_peer_with_a_calculable_value_yields_no_statistics() -> None:
    company = _metrics("AAPL", price_to_earnings=25.0)
    peers = [_metrics("A", price_to_earnings=None)]

    stats = calculate_peer_statistics(company, peers, "price_to_earnings")

    assert stats.peer_count == 0
    assert stats.median is None
    assert stats.percentile is None
    assert stats.vs_median is None
    assert stats.warning is not None


def test_company_without_a_calculable_value_still_summarises_the_group() -> None:
    company = _metrics("AAPL", price_to_earnings=None)
    peers = [
        _metrics("A", price_to_earnings=30.0),
        _metrics("B", price_to_earnings=50.0),
    ]

    stats = calculate_peer_statistics(company, peers, "price_to_earnings")

    assert stats.median == 40.0
    assert stats.company_value is None
    assert stats.percentile is None
    assert stats.vs_median is None
    assert stats.warning is not None


def test_zero_median_does_not_produce_a_division_by_zero() -> None:
    company = _metrics("AAPL", net_margin=0.1)
    peers = [_metrics("A", net_margin=0.0), _metrics("B", net_margin=0.0)]

    stats = calculate_peer_statistics(company, peers, "net_margin")

    assert stats.median == 0.0
    assert stats.vs_median is None
    assert stats.warning is not None


def test_no_peers_at_all_yields_no_statistics() -> None:
    stats = calculate_peer_statistics(_metrics("AAPL"), [], "net_margin")

    assert stats.peer_count == 0
    assert stats.median is None
    assert stats.warning is not None
