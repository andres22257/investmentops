"""Validate score math for 7 companies."""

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

# Datos extraídos del reporte
companies = {
    "KGC": {
        "growth": 0.956067098320955,
        "profitability": 0.9906874896372765,
        "quality": 0.47354963547058854,
        "valuation": 0.5398471288571641,
        "consistency": 0.6827858224141463,
        "momentum": 0.5795903148343914,
        "risk": 0.43479999999999996,
        "liquidity": 1.0,
        "institutional": 1.0,
        "screener_bonus": 0.75,
        "score_reported": 0.7257,
        "penalty_applied": False,
    },
    "INCY": {
        "growth": 0.9684683055014149,
        "profitability": 0.7683199999999999,
        "quality": 0.6762152630304765,
        "valuation": 0.49430775338370153,
        "consistency": 0.218468305501415,
        "momentum": 0.5895351221288784,
        "risk": 0.6924,
        "liquidity": 1.0,
        "institutional": 1.0,
        "screener_bonus": 0.25,
        "score_reported": 0.6715,
        "penalty_applied": False,
    },
    "BZ": {
        "growth": 0.7949525911872666,
        "profitability": 0.658130004,
        "quality": 0.7632280521325882,
        "valuation": 0.6442229649589759,
        "consistency": 0.19995259118726655,
        "momentum": 0.6507149202210918,
        "risk": 0.8131999999999999,
        "liquidity": 1.0,
        "institutional": 1.0,
        "screener_bonus": 0.25,
        "score_reported": 0.6687,
        "penalty_applied": False,
    },
    "FICO": {
        "growth": 0.984549137346145,
        "profitability": 0.9800848375106441,
        "quality": 0.49024132614953575,
        "valuation": 0.42617031276561357,
        "consistency": 0.8421862568432776,
        "momentum": 0.02308487064475447,
        "risk": 0.4716,
        "liquidity": 0.5915,
        "institutional": 1.0,
        "screener_bonus": 0.25,
        "score_reported": 0.6667,
        "penalty_applied": False,
    },
    "GOOGL": {
        "growth": 0.9826419691457071,
        "profitability": 0.9169929486970372,
        "quality": 0.35208786450730983,
        "valuation": 0.33898983119697124,
        "consistency": 0.9111923059207112,
        "momentum": 0.22173997030960904,
        "risk": 0.5052,
        "liquidity": 1.0,
        "institutional": 1.0,
        "screener_bonus": 0.2916666666666667,
        "score_reported": 0.6657,
        "penalty_applied": False,
    },
    "ARGX": {
        "growth": 0.75,
        "profitability": 0.8954375,
        "quality": 0.6658016392029628,
        "valuation": 0.2735549528142643,
        "consistency": 0.5,
        "momentum": 0.40285324552627083,
        "risk": 1.0,
        "liquidity": 1.0,
        "institutional": 1.0,
        "screener_bonus": 0.25,
        "score_reported": 0.6603,
        "penalty_applied": False,
    },
    "YB": {
        "growth": 0.75,
        "profitability": 0.8,
        "quality": 0.7666232200326757,
        "valuation": 0.8296101347757033,
        "consistency": 0.0,
        "momentum": 0.2959100613607246,
        "risk": 0.9623333333333334,
        "liquidity": 1.0,
        "institutional": 0.72,
        "screener_bonus": 0.20833333333333334,
        "score_reported": 0.6586,
        "penalty_applied": False,
    },
}

print("VALIDACION MATEMATICA DE SCORES")
print("=" * 80)
print()

print("Verificacion de pesos:")
total_weight = sum(WEIGHTS.values())
print(f"Suma de pesos: {total_weight:.4f}")
assert abs(total_weight - 1.0) < 0.0001, "Los pesos no suman 1.0"
print("[OK] Los pesos suman 1.0")
print()

print("Calculo de scores:")
print("-" * 80)

results = []

for ticker, data in companies.items():
    print(f"\n{ticker}:")
    print("-" * 40)
    
    # Calcular base score
    components = {}
    total = 0.0
    
    for comp_name, comp_value in data.items():
        if comp_name in WEIGHTS:
            weight = WEIGHTS[comp_name]
            contribution = comp_value * weight
            components[comp_name] = contribution
            total += contribution
            print(f"  {comp_name:15s} = {comp_value:.4f} × {weight:.2f} = {contribution:.4f}")
    
    print(f"  {'BASE SCORE':15s} = {total:.4f}")
    
    # Verificar penalizacion
    momentum = data['momentum']
    valuation = data['valuation']
    penalty_condition = momentum > 0.85 and valuation < 0.35
    penalty_applied_in_data = data['penalty_applied']
    
    print(f"  Penalizacion: momentum={momentum:.4f}, valuation={valuation:.4f}")
    print(f"  Condicion: momentum > 0.85 and valuation < 0.35 = {penalty_condition}")
    print(f"  Penalty aplicado (reporte): {penalty_applied_in_data}")
    
    if penalty_condition:
        final = total * 0.90
        print(f"  Score final (con penalizacion): {final:.4f}")
    else:
        final = total
        print(f"  Score final (sin penalizacion): {final:.4f}")
    
    # Comparar con score reportado
    score_reported = data['score_reported']
    difference = abs(final - score_reported)
    
    print(f"  Score reportado: {score_reported:.4f}")
    print(f"  Diferencia: {difference:.6f}")
    
    if difference < 0.0001:
        print(f"  [OK] Score coincide (diferencia < 0.0001)")
    else:
        print(f"  [ERROR] Score NO coincide (diferencia >= 0.0001)")
    
    results.append({
        "ticker": ticker,
        "base_score": total,
        "penalty_applied": penalty_applied_in_data,
        "final_score": final,
        "score_reported": score_reported,
        "difference": difference,
    })

print()
print("=" * 80)
print("RESUMEN")
print("=" * 80)
print()
print(f"{'Ticker':<10} {'Base score':>12} {'Penalty':>8} {'Final':>12} {'Reportado':>12} {'Diferencia':>12}")
print("-" * 80)

all_ok = True
for r in results:
    ok = r['difference'] < 0.0001
    print(f"{r['ticker']:<10} {r['base_score']:>12.4f} {str(r['penalty_applied']):>8} {r['final_score']:>12.4f} {r['score_reported']:>12.4f} {r['difference']:>12.6f} {'[OK]' if ok else '[ERROR]'}")
    if not ok:
        all_ok = False

print("-" * 80)

print()
print("Verificacion de screener_bonus:")
print("-" * 80)
screener_scores = {
    "KGC": 9.00,
    "INCY": 3.00,
    "BZ": 3.00,
    "FICO": 3.00,
    "GOOGL": 3.50,
    "ARGX": 3.00,
    "YB": 2.50,
}

for ticker, screener_score in screener_scores.items():
    expected_bonus = min(1.0, screener_score / 12.0)
    actual_bonus = companies[ticker]['screener_bonus']
    diff = abs(expected_bonus - actual_bonus)
    ok = diff < 0.0001
    print(f"{ticker}: screener_score={screener_score:.2f}, bonus= {actual_bonus:.4f}, expected={expected_bonus:.4f}, diff={diff:.6f} {'[OK]' if ok else '[ERROR]'}")
    if not ok:
        all_ok = False

print()
print("=" * 80)
if all_ok:
    print("CONCLUSION: A. SCORE MATEMATICAMENTE VALIDADO")
else:
    print("CONCLUSION: C. DISCREPANCIA ENCONTRADA")
print("=" * 80)
