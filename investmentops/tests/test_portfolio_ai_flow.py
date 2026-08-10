"""Test para simular el flujo completo de IA en portfolio."""

from investmentops.core.orchestrator import _summarize_portfolio_with_ai
from investmentops.discovery import DiscoveryEntry
from investmentops.config import load_config

print("=== Simulando el flujo de IA en portfolio ===")

# Cargar configuración real
try:
    config = load_config()
    print(f"Configuración cargada: {config.get('ai_providers', {})}")
    print(f"Agents config: {config.get('agents', {})}")
except Exception as e:
    print(f"Error cargando configuración: {e}")
    config = {}

# Crear datos mínimos que deberían ser similares a los que usa recommend_portfolio
selected_entries = [
    DiscoveryEntry(
        ticker="AAPL",
        score=0.75,
        metrics={"current_price": 150.0, "growth_score": 0.8, "quality_score": 0.7}
    )
]

ranked_candidates = [("AAPL", 0.75)]

actions = []

portfolio_cash = 465.0  # Valor del reporte que generaste
risk_profile = "aggressive"
cash_buffer = 50.0
portfolio_value = 571.45
positions = []
holdings_list = ["KGC"]  # Del reporte que generaste

print(f"Datos de prueba:")
print(f"- universe_size: 1")
print(f"- portfolio_cash: {portfolio_cash}")
print(f"- risk_profile: {risk_profile}")
print(f"- holdings_list: {holdings_list}")

try:
    print("\nLlamando a _summarize_portfolio_with_ai...")
    import logging
    logging.basicConfig(level=logging.INFO)
    result = _summarize_portfolio_with_ai(
        selected=selected_entries,
        ranked_candidates=ranked_candidates,
        actions=actions,
        portfolio_cash=portfolio_cash,
        risk_profile=risk_profile,
        cash_buffer=cash_buffer,
        portfolio_value=portfolio_value,
        positions=positions,
        holdings_list=holdings_list,
        universe_size=1,
        config=config,  # Configuración real
    )
    
    print(f"\nResultado de _summarize_portfolio_with_ai:")
    print(f"Tipo: {type(result)}")
    
    if result:
        try:
            print(f"Longitud: {len(result)}")
            print(f"Primeros 200 caracteres: {result[:200]}")
            
            if result.startswith("Error generando resumen de IA"):
                print("❌ Error capturado: La función detectó el error")
            else:
                print("✅ IA generó contenido exitosamente")
                print(f"Contenido completo:\n{result}")
        except Exception as print_error:
            print(f"Error al imprimir resultado: {print_error}")
            print(f"Resultado crudo (repr): {repr(result[:500])}")
    else:
        print("❌ Resultado es None - la función falló sin capturar el error")
        
except Exception as e:
    print(f"❌ Excepción no capturada: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
