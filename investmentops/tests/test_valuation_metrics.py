"""Tests para métricas de sobrevaloración/venta."""

import pytest
from investmentops.data_layer.portfolio import (
    calculate_per_z_score,
    calculate_erp_inverse,
    calculate_ev_ebitda_vs_sector,
    calculate_price_margin_divergence,
    calculate_roic_vs_wacc,
)


def test_per_z_score_extreme_overvaluation():
    """Test Z-Score del PER con sobrevaloración extrema."""
    current_pe = 40.0
    historical_pe = [15.0, 16.0, 17.0, 18.0, 15.0, 16.0, 17.0, 18.0, 15.0, 16.0]

    z_score = calculate_per_z_score(current_pe, historical_pe)

    assert z_score is not None
    assert z_score > 2.0  # Sobrevaloración extrema


def test_per_z_score_normal():
    """Test Z-Score del PER con valoración normal."""
    current_pe = 16.0
    historical_pe = [15.0, 16.0, 17.0, 18.0, 15.0, 16.0, 17.0, 18.0, 15.0, 16.0]

    z_score = calculate_per_z_score(current_pe, historical_pe)

    assert z_score is not None
    assert z_score < 1.0  # Valoración normal


def test_per_z_score_insufficient_data():
    """Test Z-Score del PER con datos insuficientes."""
    current_pe = 40.0
    historical_pe = [15.0, 16.0]  # Solo 2 datos

    z_score = calculate_per_z_score(current_pe, historical_pe)

    assert z_score is None


def test_erp_inverse_negative():
    """Test ERP inversa negativa (acción más cara que bonos)."""
    pe = 50.0  # Earnings yield = 2%
    risk_free_rate = 0.04  # 4%

    erp = calculate_erp_inverse(pe, risk_free_rate)

    assert erp is not None
    assert erp < 0  # Negativo: acción ofrece menos que bonos


def test_erp_inverse_positive():
    """Test ERP inversa positiva (acción ofrece más que bonos)."""
    pe = 10.0  # Earnings yield = 10%
    risk_free_rate = 0.04  # 4%

    erp = calculate_erp_inverse(pe, risk_free_rate)

    assert erp is not None
    assert erp > 0  # Positivo: acción ofrece más que bonos


def test_erp_inverse_zero():
    """Test ERP inversa cercana a cero (acción igual a bonos)."""
    pe = 25.0  # Earnings yield = 4%
    risk_free_rate = 0.04  # 4%

    erp = calculate_erp_inverse(pe, risk_free_rate)

    assert erp is not None
    assert abs(erp) < 0.01  # Cercano a cero


def test_ev_ebitda_vs_sector_overvalued():
    """Test EV/EBITDA vs sector con sobrevaloración."""
    current_ev_ebitda = 24.0
    sector_avg_ev_ebitda = 18.0

    diff = calculate_ev_ebitda_vs_sector(current_ev_ebitda, sector_avg_ev_ebitda)

    assert diff is not None
    assert diff > 0.20  # +20% vs sector


def test_ev_ebitda_vs_sector_undervalued():
    """Test EV/EBITDA vs sector con subvaloración."""
    current_ev_ebitda = 14.0
    sector_avg_ev_ebitda = 18.0

    diff = calculate_ev_ebitda_vs_sector(current_ev_ebitda, sector_avg_ev_ebitda)

    assert diff is not None
    assert diff < 0  # Más barato que sector


def test_price_margin_divergence_dangerous():
    """Test divergencia precio/margen peligrosa."""
    price_change_pct = 0.40  # Precio subió 40%
    margin_change_pct = -0.10  # Margen cayó 10%

    divergence = calculate_price_margin_divergence(price_change_pct, margin_change_pct)

    assert divergence is not None
    assert divergence > 0.30  # Divergencia > 30%


def test_price_margin_divergence_safe():
    """Test divergencia precio/margen segura."""
    price_change_pct = 0.20  # Precio subió 20%
    margin_change_pct = 0.15  # Margen subió 15%

    divergence = calculate_price_margin_divergence(price_change_pct, margin_change_pct)

    assert divergence is not None
    assert divergence < 0.10  # Divergencia pequeña


def test_roic_vs_wacc_value_destruction():
    """Test ROIC vs WACC con destrucción de valor."""
    roic = 0.08  # 8%
    wacc = 0.12  # 12%

    spread = calculate_roic_vs_wacc(roic, wacc)

    assert spread is not None
    assert spread < 0  # ROIC < WACC: destruyendo valor


def test_roic_vs_wacc_value_creation():
    """Test ROIC vs WACC con creación de valor."""
    roic = 0.15  # 15%
    wacc = 0.10  # 10%

    spread = calculate_roic_vs_wacc(roic, wacc)

    assert spread is not None
    assert spread > 0  # ROIC > WACC: creando valor


def test_per_z_score_with_none():
    """Test Z-Score del PER con PE None."""
    z_score = calculate_per_z_score(None, [15.0, 16.0, 17.0])
    assert z_score is None


def test_erp_inverse_with_none():
    """Test ERP inversa con PE None."""
    erp = calculate_erp_inverse(None, 0.04)
    assert erp is None


def test_ev_ebitda_vs_sector_with_none():
    """Test EV/EBITDA vs sector con datos None."""
    diff = calculate_ev_ebitda_vs_sector(None, 18.0)
    assert diff is None

    diff = calculate_ev_ebitda_vs_sector(24.0, None)
    assert diff is None


def test_price_margin_divergence_with_none():
    """Test divergencia precio/margen con datos None."""
    divergence = calculate_price_margin_divergence(None, -0.10)
    assert divergence is None

    divergence = calculate_price_margin_divergence(0.40, None)
    assert divergence is None


def test_roic_vs_wacc_with_none():
    """Test ROIC vs WACC con datos None."""
    spread = calculate_roic_vs_wacc(None, 0.10)
    assert spread is None

    spread = calculate_roic_vs_wacc(0.15, None)
    assert spread is None
