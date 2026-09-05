"""Pruebas del motor de escenarios a 1-2 años (Fase 8, determinístico)."""

from unittest.mock import Mock

import pytest

from investmentops.analysis_engines.scenarios import build_scenarios


def _series(revenues, net_incomes):
    statements = []
    for revenue, net_income in zip(revenues, net_incomes):
        statement = Mock()
        statement.revenue = revenue
        statement.net_income = net_income
        statements.append(statement)
    series = Mock()
    series.statements = statements
    return series


def test_build_scenarios_projects_growth():
    series = _series([121.0, 110.0], [11.0, 10.0])

    scenarios = build_scenarios(series)

    assert scenarios is not None
    assert scenarios["base"]["revenue_growth"] == pytest.approx(0.10)
    assert scenarios["bear"]["revenue_growth"] == pytest.approx(0.05)
    assert scenarios["bull"]["revenue_growth"] == pytest.approx(0.15)
    assert scenarios["base"]["revenue_1y"] == pytest.approx(121.0 * 1.10)
    assert scenarios["base"]["revenue_2y"] == pytest.approx(121.0 * 1.10**2)


def test_build_scenarios_requires_two_periods():
    assert build_scenarios(_series([121.0], [11.0])) is None


def test_build_scenarios_handles_missing_revenue():
    assert build_scenarios(_series([None, 110.0], [11.0, 10.0])) is None
