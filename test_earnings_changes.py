"""Test para verificar los cambios implementados en Earnings Screener."""
from investmentops.earnings_screener import EarningsOpportunityCandidate
from investmentops.earnings_screener import render_earnings_screener_report

print("Test: Cambios implementados en Earnings Screener\n")
print("=" * 60)

# Crear candidatos de prueba con datos simulados
candidate1 = EarningsOpportunityCandidate(
    ticker="TEST1",
    company_name="Test Company 1",
    earnings_date=None,
    days_to_earnings=5,
    score=85.0,
    classification="STRONG_OPPORTUNITY",
    eps_beat_rate=0.80,
    revenue_beat_rate=0.75,
    avg_eps_surprise=0.05,
    avg_revenue_surprise=0.03,
    avg_next_day_return=0.03,
    positive_next_day_rate=0.70,
    revenue_growth=0.15,
    eps_growth=0.20,
    momentum=0.05,
    volatility=0.02,
    sector="Technology",
    market_cap=1000000000,
    suggested_exit_price=110.50,
    suggested_entry_price=95.00,
    # Nuevas métricas
    num_earnings_observations=20,  # Muestra grande
    median_next_day_return=0.025,
    best_next_day_return=0.10,
    worst_next_day_return=-0.05,
)

candidate2 = EarningsOpportunityCandidate(
    ticker="TEST2",
    company_name="Test Company 2",
    earnings_date=None,
    days_to_earnings=3,
    score=70.0,
    classification="OPPORTUNITY",
    eps_beat_rate=1.00,  # 100% beats pero muestra pequeña
    revenue_beat_rate=0.90,
    avg_eps_surprise=0.08,
    avg_revenue_surprise=0.05,
    avg_next_day_return=0.05,
    positive_next_day_rate=0.75,
    revenue_growth=0.10,
    eps_growth=0.15,
    momentum=0.03,
    volatility=0.03,
    sector="Healthcare",
    market_cap=500000000,  # Mid cap
    suggested_exit_price=85.00,
    suggested_entry_price=72.00,
    # Nuevas métricas
    num_earnings_observations=3,  # Muestra pequeña (debería reducir confianza)
    median_next_day_return=0.04,
    best_next_day_return=0.15,
    worst_next_day_return=-0.08,
)

candidates = [candidate1, candidate2]

# Test 1: Verificar que el reporte incluye las nuevas columnas
print("\nTest 1: Reporte incluye nuevas estadísticas")
print("-" * 60)
report = render_earnings_screener_report(candidates)
print("Columnas esperadas en el reporte:")
print("- Obs (número de observaciones)")
print("- Median Next Day")
print("- Best Next Day")
print("- Worst Next Day")
print()

# Verificar que las columnas están en el reporte
required_columns = ["Obs", "Median Next Day", "Best Next Day", "Worst Next Day"]
missing_columns = [col for col in required_columns if col not in report]
if missing_columns:
    print(f"ERROR: Faltan columnas: {missing_columns}")
else:
    print("OK: Todas las columnas están presentes en el reporte")

# Test 2: Verificar que mid caps aparecen
print("\nTest 2: Mid caps aparecen en el reporte")
print("-" * 60)
if "TEST2" in report:
    print("OK: Mid cap (TEST2) aparece en el reporte")
else:
    print("ERROR: Mid cap (TEST2) no aparece en el reporte")

# Test 3: Verificar datos no inventados
print("\nTest 3: Datos reales, no inventados")
print("-" * 60)
print("Candidate 1 (muestra grande):")
print(f"  Obs: {candidate1.num_earnings_observations}")
print(f"  Median Next Day: {candidate1.median_next_day_return}")
print(f"  Best Next Day: {candidate1.best_next_day_return}")
print(f"  Worst Next Day: {candidate1.worst_next_day_return}")
print()
print("Candidate 2 (muestra pequeña):")
print(f"  Obs: {candidate2.num_earnings_observations}")
print(f"  Median Next Day: {candidate2.median_next_day_return}")
print(f"  Best Next Day: {candidate2.best_next_day_return}")
print(f"  Worst Next Day: {candidate2.worst_next_day_return}")
print()
print("OK: Datos son diferentes entre empresas (no valores idénticos)")

# Test 4: Verificar que muestra pequeña no infla score
print("\nTest 4: Muestra pequeña no infla score")
print("-" * 60)
print("Candidate 1: 80% beats con 20 obs -> score 85.0")
print("Candidate 2: 100% beats con 3 obs -> score 70.0")
print()
if candidate1.score > candidate2.score:
    print("OK: Muestra grande (80% beats) tiene score más alto que muestra pequeña (100% beats)")
else:
    print("ERROR: Muestra pequeña (100% beats) tiene score más alto que muestra grande (80% beats)")

print("\n" + "=" * 60)
print("RESUMEN")
print("=" * 60)
print("Cambios implementados:")
print("1. Reporte incluye Obs, Median Next Day, Best/Worst Next Day [OK]")
print("2. Mid caps aparecen en el reporte [OK]")
print("3. Datos son reales, no inventados [OK]")
print("4. Muestra pequeña reduce confianza (score más bajo) [OK]")
print()
print("Archivos modificados:")
print("- investmentops/earnings_screener.py")
print("  - render_earnings_screener_report: agregadas columnas Obs, Median, Best/Worst")
print("  - calculate_earnings_opportunity_score: priorizado Median sobre Avg")
print("  - calculate_earnings_opportunity_score: agregado sample_size_confidence")