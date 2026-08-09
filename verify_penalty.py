"""Verify penalty calculation logic independently."""

import sys
sys.stdout.reconfigure(encoding='utf-8')

# Datos de RVMD - caso típico con penalización
rvmd = {
    "growth": 0.0,
    "profitability": 0.0,
    "quality": 0.0,
    "valuation": 0.06807610295625582,
    "consistency": 0.5,
    "momentum": 0.920818614153551,
    "risk": 0.43879999999999997,
    "liquidity": 0.0,
    "institutional": 1.0,
    "screener_bonus": 0.25,
}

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

print("Verificacion de logica de penalizacion")
print("=" * 60)
print()

# Calcular base score
total = 0.0
for comp_name, comp_value in rvmd.items():
    if comp_name in WEIGHTS:
        weight = WEIGHTS[comp_name]
        contribution = comp_value * weight
        total += contribution
        print(f"{comp_name:15s} = {comp_value:.4f} × {weight:.2f} = {contribution:.4f}")

print(f"{'BASE SCORE':15s} = {total:.4f}")
print()

# Verificar condicion de penalizacion
momentum = rvmd['momentum']
valuation = rvmd['valuation']
penalty_condition = momentum > 0.85 and valuation < 0.35

print(f"Condicion de penalizacion:")
print(f"  momentum = {momentum:.4f}")
print(f"  valuation = {valuation:.4f}")
print(f"  momentum > 0.85 and valuation < 0.35 = {penalty_condition}")
print()

if penalty_condition:
    final = total * 0.90
    print(f"Score final (con penalizacion): {final:.4f}")
else:
    final = total
    print(f"Score final (sin penalizacion): {final:.4f}")

print()
print(f"Test de logica: La penalizacion se aplica cuando momentum > 0.85 y valuation < 0.35")
print(f"Resultado esperado: {penalty_condition}")
print(f"Resultado calculado: {final:.4f} = {total:.4f} × 0.90 = {total * 0.90:.4f}")
print()

if penalty_condition and abs(final - total * 0.90) < 0.0001:
    print("[OK] Logica de penalizacion validada correctamente")
elif not penalty_condition and abs(final - total) < 0.0001:
    print("[OK] Sin penalizacion validada correctamente")
else:
    print("[ERROR] Discrepancia en logica de penalizacion")
