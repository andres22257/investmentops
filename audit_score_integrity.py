"""Audit score integrity by reading internal metrics from preanalysis."""

import sys
sys.stdout.reconfigure(encoding='utf-8')

# Pesos actuales del código
WEIGHTS = {
    "growth": 0.18,
    "profitability": 0.16,
    "quality": 0.16,
    "valuation": 0.14,
    "consistency": 0.12,
    "momentum": 0.08,
    "risk": 0.07,
    "liquidity": 0.04,
    "institutional": 0.03,
    "screener_bonus": 0.02,
}

# Empresas a auditar
TARGET_TICKERS = ["KGC", "INCY", "BZ", "FICO", "GOOGL", "ARGX", "YB"]

print("AUDITORÍA DE INTEGRIDAD MATEMÁTICA DEL SCORE")
print("=" * 70)
print()

# Nota: Esta auditoría requiere acceso a los datos internos de preanalysis
# Como no podemos modificar el código para exportar estos datos,
# vamos a documentar qué datos necesitamos para completar la auditoría

print("ESTADO ACTUAL:")
print("-" * 70)
print("El código devuelve la siguiente estructura en metrics:")
print("{")
print("  'growth_score': growth_score,")
print("  'profitability_score': profitability_score,")
print("  'quality_score': quality_score,")
print("  'valuation_score': valuation_score,")
print("  'consistency_score': consistency_score,")
print("  'momentum_score': momentum_score,")
print("  'risk_score': risk_score,")
print("  'liquidity_score': liquidity_score,")
print("  'institutional_score': institutional_score,")
print("  'dividend_score': dividend_score,")
print("  'preanalysis_score': final_score,")
print("}")
print()
print("PERO el reporte solo muestra algunos componentes en la sección 'Componentes':")
print("- growth")
print("- quality")
print("- valuation")
print("- momentum")
print("- risk")
print("- consistency")
print()
print("FALTAN en el reporte:")
print("- profitability_score")
print("- liquidity_score")
print("- institutional_score")
print("- dividend_score")
print("- screener_bonus (se puede calcular desde screener_score)")
print()

print("VERIFICACIÓN DE PESOS:")
print("-" * 70)
total_weight = sum(WEIGHTS.values())
print(f"Suma de pesos: {total_weight:.2f}")
print(f"Componentes: {', '.join(WEIGHTS.keys())}")
print(f"Valores: {', '.join(str(v) for v in WEIGHTS.values())}")
print()
if abs(total_weight - 1.0) < 0.001:
    print("[OK] Los pesos suman 1.0")
else:
    print(f"[ERROR] Los pesos NO suman 1.0 (diferencia: {abs(total_weight - 1.0):.4f})")
print()

print("FÓRMULA DE SCREENER_BONUS:")
print("-" * 70)
print("screener_bonus = min(1.0, screener_score / 12.0)")
print("contribution = screener_bonus × 0.02")
print()

print("FÓRMULA FINAL DEL SCORE:")
print("-" * 70)
print("final_score = (")
print("    0.18 * growth_score")
print("    + 0.16 * profitability_score")
print("    + 0.16 * quality_score")
print("    + 0.14 * valuation_score")
print("    + 0.12 * consistency_score")
print("    + 0.08 * momentum_score")
print("    + 0.07 * risk_score")
print("    + 0.04 * liquidity_score")
print("    + 0.03 * institutional_score")
print("    + 0.02 * screener_bonus")
print(")")
print("if momentum_score > 0.85 and valuation_score < 0.35:")
print("    final_score *= 0.90")
print()

print("CONCLUSIÓN:")
print("=" * 70)
print("NO ES POSIBLE REALIZAR LA AUDITORÍA MATEMÁTICA COMPLETA SIN:")
print("1. Modificar el código para exportar todos los scores individuales al reporte")
print("2. O agregar logging temporal que capture los valores reales utilizados")
print()
print("Los datos faltantes son:")
print("- profitability_score (usado en cálculo)")
print("- liquidity_score (usado en cálculo)")
print("- institutional_score (usado en cálculo)")
print("- dividend_score (NO usado en cálculo, es un campo auxiliar)")
print("- screener_bonus (se puede calcular desde screener_score)")
print()
print("Sin estos datos, NO es posible:")
print("- Recalcular el score independientemente")
print("- Verificar si los scores reportados son matemáticamente correctos")
print("- Confirmar que no hay discrepancias en el cálculo")
print()
print("RECOMENDACIÓN:")
print("Agregar a la sección 'Componentes' del reporte todos los scores individuales")
print("que participan en el cálculo del preanalysis_score.")
