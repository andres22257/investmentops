"""Test de diagnóstico para el problema de IA en portfolio."""

from unittest.mock import patch, Mock, MagicMock
from investmentops.core.orchestrator import (
    _summarize_portfolio_with_ai,
    PortfolioAction,
    PortfolioPosition,
    PortfolioProfile,
    PortfolioRecommendation,
)
from investmentops.discovery import DiscoveryEntry


def test_ai_summary_generation_with_mocked_provider():
    """Test para verificar que la IA se llama correctamente y genera contenido."""
    
    # Crear datos de prueba simulados
    selected_entries = [
        DiscoveryEntry(
            ticker="AAPL",
            score=0.75,
            metrics={"current_price": 150.0, "growth_score": 0.8, "quality_score": 0.7}
        ),
        DiscoveryEntry(
            ticker="MSFT", 
            score=0.65,
            metrics={"current_price": 250.0, "growth_score": 0.6, "quality_score": 0.8}
        )
    ]
    
    ranked_candidates = [("AAPL", 0.75), ("MSFT", 0.65)]
    
    actions = [
        PortfolioAction(
            ticker="AAPL",
            held_shares=0,
            average_cost=None,
            market_value=None,
            unrealized_pnl=None,
            unrealized_pnl_pct=None,
            action="buy",
            current_price=150.0,
            target_price=160.0,
            buy_price=152.0,
            sell_price=168.0,
            suggested_shares=10,
            reason="Aparece bien rankeado",
        )
    ]
    
    portfolio_cash = 1000.0
    risk_profile = "aggressive"
    cash_buffer = 100.0
    portfolio_value = 2000.0
    positions = []
    holdings_list = []
    
    # Mockear las funciones necesarias
    with patch("investmentops.core.orchestrator.load_prompt", return_value="Test prompt"), \
         patch("investmentops.core.orchestrator.resolve_agent_provider", return_value=MagicMock(provider="test_provider")), \
         patch("investmentops.core.orchestrator.build_ai_provider") as mock_build_provider:
        
        # Crear un mock del proveedor que simule respuesta exitosa
        mock_provider = MagicMock()
        mock_response = MagicMock()
        mock_response.content = "Este es un resumen de IA generado exitosamente para el portafolio."
        mock_provider.complete.return_value = mock_response
        mock_build_provider.return_value = mock_provider
        
        # Ejecutar la función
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
            universe_size=2,
            config={},
        )
        
        # Verificar que se generó contenido
        assert result is not None
        assert "Este es un resumen de IA generado exitosamente" in result
        assert "Error generando resumen de IA" not in result
        
        # Verificar que se llamó al proveedor de IA
        mock_provider.complete.assert_called_once()
        print("✅ Test de IA exitoso: la función llama al proveedor y genera contenido")


def test_ai_summary_generation_with_provider_error():
    """Test para verificar el manejo de errores cuando falla el proveedor de IA."""
    
    # Crear datos mínimos
    selected_entries = [
        DiscoveryEntry(
            ticker="AAPL",
            score=0.75,
            metrics={"current_price": 150.0}
        )
    ]
    
    ranked_candidates = [("AAPL", 0.75)]
    actions = []
    portfolio_cash = 1000.0
    risk_profile = "balanced"
    cash_buffer = 100.0
    portfolio_value = 2000.0
    positions = []
    holdings_list = []
    
    # Mockear para que falle el proveedor de IA
    with patch("investmentops.core.orchestrator.load_prompt", return_value="Test prompt"), \
         patch("investmentops.core.orchestrator.resolve_agent_provider", return_value=MagicMock(provider="test_provider")), \
         patch("investmentops.core.orchestrator.build_ai_provider") as mock_build_provider:
        
        # Crear un mock que falle
        mock_provider = MagicMock()
        mock_provider.complete.side_effect = Exception("Error simulado: tokens insuficientes")
        mock_build_provider.return_value = mock_provider
        
        # Ejecutar la función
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
            config={},
        )
        
        # Verificar que devuelve el mensaje de error
        assert result is not None
        assert "Error generando resumen de IA" in result
        assert "tokens insuficientes" in result
        print("✅ Test de manejo de errores exitoso: se captura y reporta el error específico")


def test_ai_summary_without_config():
    """Test para verificar qué pasa cuando no hay configuración de IA."""
    
    # Crear datos mínimos
    selected_entries = [
        DiscoveryEntry(
            ticker="AAPL",
            score=0.75,
            metrics={"current_price": 150.0}
        )
    ]
    
    ranked_candidates = [("AAPL", 0.75)]
    actions = []
    portfolio_cash = 1000.0
    risk_profile = "balanced"
    cash_buffer = 100.0
    portfolio_value = 2000.0
    positions = []
    holdings_list = []
    
    # Sin mocks - usa la configuración real
    try:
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
            config={},  # Config vacía
        )
        
        print(f"Resultado de IA con config vacía: {result}")
        
        if result is None:
            print("❌ Resultado es None - la función falló completamente")
        elif "Error generando resumen de IA" in result:
            print(f"✅ Error capturado: {result}")
        else:
            print(f"✅ IA generó contenido: {result[:100]}...")
            
    except Exception as e:
        print(f"❌ Excepción no capturada: {type(e).__name__}: {e}")


if __name__ == "__main__":
    print("=== Test 1: IA con proveedor mockeado exitoso ===")
    test_ai_summary_generation_with_mocked_provider()
    
    print("\n=== Test 2: IA con error de proveedor ===")
    test_ai_summary_generation_with_provider_error()
    
    print("\n=== Test 3: IA con configuración real (vacía) ===")
    test_ai_summary_without_config()
