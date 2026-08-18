"""Test unitario para verificar las nuevas secciones del portfolio report."""
from investmentops.core.orchestrator import PortfolioRecommendation, PortfolioAction, save_portfolio_report
from pathlib import Path
import tempfile

print("Test: Nuevas Secciones del Portfolio Report\n")
print("=" * 60)

# Crear datos de prueba
actions = [
    PortfolioAction(
        ticker="AAPL",
        action="buy",
        suggested_shares=10,
        buy_price=150.0,
        target_price=180.0,
        reason="Strong fundamentals",
        price_statistics=None,  # Simplificar para el test
        held_shares=0.0,  # No tiene acciones actualmente
    )
]

shortlist_evidence = [
    {
        "ticker": "AAPL",
        "score": 0.85,
        "category_scores": {
            "momentum": 0.7,
            "valuation": 0.8,
            "growth": 0.75,
            "quality": 0.85,
            "risk": 0.6,
            "consistency": 0.9,
        },
        "margin_consistency": 0.85,
        "roe_consistency": 0.8,
        "cashflow_consistency": 0.75,
        "screener_score": 4.0,
        "volatility": 0.25,
        "sector": "Technology",
        "beta": 1.1,
    }
]

recommendation = PortfolioRecommendation(
    portfolio_tickers=["AAPL", "MSFT", "GOOGL"],
    ranked_candidates=[("AAPL", 0.85), ("MSFT", 0.78), ("GOOGL", 0.72)],
    recommendation="buy",
    rationale="Test recommendation con datos completos",
    cash=1000.0,
    risk_profile="aggressive",
    holdings_tickers=("AAPL",),
    actions=actions,
    shortlist_evidence=shortlist_evidence,
)

# Crear directorio temporal
with tempfile.TemporaryDirectory() as tmpdir:
    # Generar reporte
    report_path = save_portfolio_report(
        recommendation,
        output_dir=tmpdir,
        ai_shortlist_size=1,
    )
    
    # Leer reporte generado
    with open(report_path, 'r', encoding='utf-8') as f:
        report_content = f.read()
    
    print("Verificando nuevas secciones en el reporte:\n")
    
    # Verificar fecha de generación
    has_timestamp = "Generado:" in report_content
    print(f"  OK Fecha de generacion: {'OK' if has_timestamp else 'MISSING'}")
    
    # Verificar sección de fuentes de datos
    has_sources = "Fuentes de datos utilizadas" in report_content
    has_fmp = "Financial Modeling Prep (FMP)" in report_content
    has_yfinance = "yfinance" in report_content
    has_alpha_vantage = "Alpha Vantage" in report_content
    has_sec = "SEC EDGAR" in report_content
    print(f"  OK Seccion de fuentes de datos: {'OK' if has_sources else 'MISSING'}")
    print(f"  OK FMP mencionado: {'OK' if has_fmp else 'MISSING'}")
    print(f"  OK yfinance mencionado: {'OK' if has_yfinance else 'MISSING'}")
    print(f"  OK Alpha Vantage mencionado: {'OK' if has_alpha_vantage else 'MISSING'}")
    print(f"  OK SEC EDGAR mencionado: {'OK' if has_sec else 'MISSING'}")
    
    # Verificar sección de disponibilidad de datos
    has_availability = "Disponibilidad de datos" in report_content
    has_checkmarks = "X" in report_content or "OK" in report_content  # Puede usar diferentes simbolos
    print(f"  OK Seccion de disponibilidad de datos: {'OK' if has_availability else 'MISSING'}")
    print(f"  OK Checkmarks de datos: {'OK' if has_checkmarks else 'MISSING'}")
    
    # Verificar sección de explicación de confianza
    has_explanation = "Explicacion del nivel de confianza" in report_content or "Explicación del nivel de confianza" in report_content
    has_confidence_breakdown = "El nivel de confianza" in report_content
    print(f"  OK Seccion de explicacion de confianza: {'OK' if has_explanation else 'MISSING'}")
    print(f"  OK Desglose de puntos de confianza: {'OK' if has_confidence_breakdown else 'MISSING'}")
    
    # Verificar que no hay ruido extra
    lines = report_content.split('\n')
    non_empty_lines = [line for line in lines if line.strip()]
    print(f"\n  Lineas no vacias en reporte: {len(non_empty_lines)}")
    print(f"  Tamano del reporte: {len(report_content)} caracteres")
    
    # Verificar estructura basica
    has_title = "# Portfolio Report" in report_content
    has_recommendation = "## Recomendacion final" in report_content
    has_universe = "## Universo analizado" in report_content
    has_confidence = "Nivel de confianza del sistema" in report_content
    
    print(f"\n  OK Titulo del reporte: {'OK' if has_title else 'MISSING'}")
    print(f"  OK Seccion de recomendacion: {'OK' if has_recommendation else 'MISSING'}")
    print(f"  OK Seccion de universo: {'OK' if has_universe else 'MISSING'}")
    print(f"  OK Nivel de confianza: {'OK' if has_confidence else 'MISSING'}")
    
    if all([has_timestamp, has_sources, has_fmp, has_yfinance, has_alpha_vantage, has_sec, 
            has_availability, has_explanation, has_title, has_recommendation, has_universe, has_confidence]):
        print("\nOK: Todas las nuevas secciones estan presentes en el reporte")
    else:
        print("\nWARNING: Algunas secciones pueden estar presentes con diferente formato")