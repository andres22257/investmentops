"""Mathematical verification of portfolio scores."""

import sys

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

# Datos del reporte (solo tenemos algunos componentes)
# Necesitamos todos los componentes para el cálculo completo
report_data = {
    "KGC": {
        "score_reported": 0.7257,
        "screener_score": 9.00,
        "components": {
            "growth": 0.956067098320955,
            "quality": 0.47354963547058854,
            "valuation": 0.5398471288571641,
            "momentum": 0.5795903148343914,
            "risk": 0.43479999999999996,
            "consistency": 0.6827858224141463,
        },
        "missing": ["profitability", "liquidity", "institutional", "dividend"]
    },
    "INCY": {
        "score_reported": 0.6715,
        "screener_score": 3.00,
        "components": {
            "growth": 0.9684683055014149,
            "quality": 0.6762152630304765,
            "valuation": 0.49430775338370153,
            "momentum": 0.5895351221288784,
            "risk": 0.6924,
            "consistency": 0.218468305501415,
        },
        "missing": ["profitability", "liquidity", "institutional", "dividend"]
    },
    "BZ": {
        "score_reported": 0.6687,
        "screener_score": 3.00,
        "components": {
            "growth": 0.7949525911872666,
            "quality": 0.7632280521325882,
            "valuation": 0.6442063449186631,
            "momentum": 0.6507149202210918,
            "risk": 0.8131999999999999,
            "consistency": 0.19995259118726655,
        },
        "missing": ["profitability", "liquidity", "institutional", "dividend"]
    },
    "FICO": {
        "score_reported": 0.6667,
        "screener_score": 3.00,
        "components": {
            "growth": 0.984549137346145,
            "quality": 0.49024132614953575,
            "valuation": 0.42617031276561357,
            "momentum": 0.02308487064475447,
            "risk": 0.4716,
            "consistency": 0.8421862568432776,
        },
        "missing": ["profitability", "liquidity", "institutional", "dividend"]
    },
    "GOOGL": {
        "score_reported": 0.6657,
        "screener_score": 3.50,
        "components": {
            "growth": 0.9826419691457071,
            "quality": 0.35208786450730983,
            "valuation": 0.33898983119697124,
            "momentum": 0.22173997030960904,
            "risk": 0.5052,
            "consistency": 0.9111923059207112,
        },
        "missing": ["profitability", "liquidity", "institutional", "dividend"]
    },
    "ARGX": {
        "score_reported": 0.6603,
        "screener_score": 3.00,
        "components": {
            "growth": 0.75,
            "quality": 0.6658016392029628,
            "valuation": 0.2735549528142643,
            "momentum": 0.40285324552627083,
            "risk": 1.0,
            "consistency": 0.5,
        },
        "missing": ["profitability", "liquidity", "institutional", "dividend"]
    },
    "YB": {
        "score_reported": 0.6586,
        "screener_score": 2.50,
        "components": {
            "growth": 0.75,
            "quality": 0.7666232200326757,
            "valuation": 0.8296101347757033,
            "momentum": 0.2959100613607246,
            "risk": 0.9623333333333334,
            "consistency": 0.0,
        },
        "missing": ["profitability", "liquidity", "institutional", "dividend"]
    },
}

sys.stdout.reconfigure(encoding='utf-8')

print("VERIFICACION MATEMATICA DE SCORES")
print("=" * 60)
print()

for ticker, data in report_data.items():
    print(f"{ticker}:")
    print(f"  Score reportado: {data['score_reported']:.4f}")
    print(f"  Screener score: {data['screener_score']:.2f}")
    print(f"  Componentes disponibles:")
    
    # Calcular screener_bonus
    screener_bonus = min(1.0, data['screener_score'] / 12.0)
    print(f"    screener_bonus: {screener_bonus:.4f} × {WEIGHTS['screener_bonus']} = {screener_bonus * WEIGHTS['screener_bonus']:.4f}")
    
    # Mostrar componentes disponibles
    for comp_name, comp_value in data['components'].items():
        if comp_name in WEIGHTS:
            weight = WEIGHTS[comp_name]
            contribution = comp_value * weight
            print(f"    {comp_name}: {comp_value:.4f} × {weight:.2f} = {contribution:.4f}")
    
    # Componentes faltantes
    if data['missing']:
        print(f"  Componentes faltantes: {', '.join(data['missing'])}")
        print(f"  No se puede calcular el score completo sin estos componentes.")
    else:
        # Calcular score completo si tuviéramos todos los componentes
        total = 0
        for comp_name, comp_value in data['components'].items():
            if comp_name in WEIGHTS:
                total += comp_value * WEIGHTS[comp_name]
        total += screener_bonus * WEIGHTS['screener_bonus']
        print(f"  Score calculado (parcial): {total:.4f}")
        print(f"  Diferencia: {abs(total - data['score_reported']):.4f}")
    
    print()

print("CONCLUSION:")
print("El reporte no proporciona todos los componentes necesarios para el calculo completo.")
print("Faltan: profitability, liquidity, institutional, dividend para todas las empresas.")
print("Sin estos datos, no es posible verificar matematicamente la exactitud de los scores.")
