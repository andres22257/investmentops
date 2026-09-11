"""Test de diagnóstico para el problema de IA en portfolio."""

from unittest.mock import patch, Mock, MagicMock
from investmentops.core.orchestrator import (
    _summarize_portfolio_with_ai,
    _compact_portfolio_ai_summary,
    _parse_ai_portfolio_actions,
    _reconcile_actions_with_ai,
    PortfolioAction,
    PortfolioPosition,
    PortfolioProfile,
    PortfolioRecommendation,
)
from investmentops.discovery import DiscoveryEntry


def test_compact_portfolio_ai_summary_keeps_actions_only():
    text = """Voy a analizar toda la cartera paso a paso.

    La empresa tiene buen crecimiento y la valoración parece razonable.
    **Decisión global:** WAIT
    - **Acción:** Mantener efectivo.
    - **Razón:** Ninguna entrada cumple el margen de seguridad.
    """

    compact = _compact_portfolio_ai_summary(text)

    assert "paso a paso" not in compact
    assert "WAIT" in compact
    assert "Mantener efectivo" in compact


def test_compact_portfolio_ai_summary_discards_long_reasoning():
    text = """We need to evaluate all candidates before deciding.
    BUY is attractive in theory, but we should discuss many possibilities.
    **Decisión global:** BUY
    - **INTR:** COMPRAR a $5.55 | VENDER a $8.75 | Razón: entrada barata.
    """

    compact = _compact_portfolio_ai_summary(text)

    assert "We need" not in compact
    assert "possibilities" not in compact
    assert "Decisión global" in compact
    assert "INTR" in compact


def test_compact_portfolio_ai_summary_keeps_action_reason_and_risk():
    text = """**Decisión global:** WAIT
    - **INTR:** ESPERAR | Motivo: deuda elevada y liquidez insuficiente.
    - Riesgo: la tesis depende de que mejore el margen.
    - Condición de entrada: comprar solo si el precio cae 10%.
    """

    compact = _compact_portfolio_ai_summary(text)

    assert "INTR" in compact
    assert "deuda elevada" in compact
    assert "Riesgo" in compact
    assert "Condición de entrada" in compact


def test_ai_prompt_echo_is_not_saved_as_summary():
    with patch("investmentops.core.orchestrator.load_prompt", return_value="Test prompt"), \
         patch("investmentops.core.orchestrator.resolve_agent_provider", return_value=MagicMock(provider="test")), \
         patch("investmentops.core.orchestrator.build_ai_provider") as build_provider:
        provider = MagicMock()
        provider.complete.return_value.content = (
            "We need to output decision: BUY, HOLD, WAIT according to the instructions."
        )
        build_provider.return_value = provider

        result = _summarize_portfolio_with_ai(
            selected=(DiscoveryEntry(ticker="AAPL", score=0.8, metrics={}),),
            ranked_candidates=(("AAPL", 0.8),),
            actions=(),
            portfolio_cash=1000.0,
            risk_profile="balanced",
            cash_buffer=50.0,
            portfolio_value=1000.0,
            positions=(),
            holdings_list=(),
            config={},
        )

    assert result is None


def test_parse_ai_portfolio_actions_supports_buy_and_wait():
    parsed = _parse_ai_portfolio_actions(
        "BUY\n- CRM: COMPRAR a $100 | VENDER a $120\n- ORCL: ESPERAR",
        ["CRM", "ORCL"],
    )

    assert parsed == [
        {"ticker": "CRM", "action": "buy", "buy_price": 100.0, "sell_price": 120.0},
        {"ticker": "ORCL", "action": "wait", "buy_price": None, "sell_price": None},
    ]


def test_parse_ai_portfolio_actions_supports_bold_ticker_format():
    parsed = _parse_ai_portfolio_actions(
        "- **ORCL:** COMPRAR a $146.47 (entrada) | VENDER a $221.39 (salida)",
        ["ORCL"],
    )

    assert parsed == [
        {"ticker": "ORCL", "action": "buy", "buy_price": 146.47, "sell_price": 221.39}
    ]


def test_parse_ai_portfolio_actions_supports_natural_language_plan():
    text = (
        "**Decisión principal:** Comprar CRM (Salesforce)\n"
        "- Comprar **2.00 acciones** de CRM a **$209.17** (entrada)"
    )

    parsed = _parse_ai_portfolio_actions(text, ["CRM"])

    assert parsed == [
        {"ticker": "CRM", "action": "buy", "buy_price": 209.17, "sell_price": None}
    ]


def test_reconcile_actions_allows_more_than_three_valid_buys():
    actions = [
        PortfolioAction(ticker=ticker, action="wait", current_price=10.0)
        for ticker in ("AAA", "BBB", "CCC", "DDD")
    ]
    summary = "\n".join(
        f"- **{ticker}:** COMPRAR a $10 | VENDER a $12"
        for ticker in ("AAA", "BBB", "CCC", "DDD")
    )

    reconciled, mode = _reconcile_actions_with_ai(
        summary,
        actions,
        portfolio_cash=500.0,
        cash_buffer=50.0,
        portfolio_value=500.0,
        max_position_pct=0.5,
    )

    assert mode == "ai_authoritative"
    assert sum(action.action == "buy" for action in reconciled) == 4
    assert sum(action.suggested_shares or 0 for action in reconciled) * 10.0 <= 450.0


def test_clean_ai_payload_keeps_all_candidate_actions():
    from investmentops.core.orchestrator import _build_ai_signal_payload

    actions = [
        {"ticker": ticker, "action": "buy", "current_price": 10.0}
        for ticker in ("AAA", "BBB", "CCC", "DDD")
    ]
    payload = _build_ai_signal_payload(
        {
            "portfolio_profile": {"investment_horizon": "12-24 meses"},
            "candidate_actions": actions,
            "ranked_candidates": [
                {"ticker": ticker, "score": 0.9}
                for ticker in ("AAA", "BBB", "CCC", "DDD")
            ],
            "universe": [],
        }
    )

    assert [action["ticker"] for action in payload["candidate_actions"]] == [
        "AAA", "BBB", "CCC", "DDD"
    ]


def test_reconcile_actions_uses_ai_selection_and_budget():
    actions = [
        PortfolioAction(ticker="CRM", action="wait", current_price=100.0),
        PortfolioAction(ticker="COP", action="buy", current_price=100.0, suggested_shares=1),
    ]

    reconciled, mode = _reconcile_actions_with_ai(
        "BUY\n- CRM: COMPRAR a $100 | VENDER a $120",
        actions,
        portfolio_cash=500.0,
        cash_buffer=50.0,
        portfolio_value=500.0,
        max_position_pct=0.5,
    )

    assert mode == "ai_authoritative"
    assert reconciled[0].action == "buy"
    assert reconciled[0].suggested_shares == 2.5
    assert reconciled[1].action == "wait"
    assert reconciled[1].suggested_shares is None


def test_reconcile_actions_ignores_unvalidated_ai_buy_price():
    actions = [PortfolioAction(ticker="FICO", action="wait", current_price=950.0)]

    reconciled, mode = _reconcile_actions_with_ai(
        "BUY\n- FICO: COMPRAR a $1126.63 | VENDER a $1200",
        actions,
        portfolio_cash=2_000.0,
        cash_buffer=0.0,
        portfolio_value=2_000.0,
        max_position_pct=1.0,
    )

    assert mode == "ai_authoritative"
    assert reconciled[0].action == "buy"
    assert reconciled[0].buy_price == 950.0
    assert reconciled[0].suggested_shares == 2.105


def test_reconcile_actions_blocks_algorithm_buys_when_ai_is_not_executable():
    actions = [PortfolioAction(ticker="COP", action="buy", current_price=100.0, suggested_shares=1)]

    reconciled, mode = _reconcile_actions_with_ai(
        "No hay una oportunidad suficientemente clara; conservar efectivo.",
        actions,
        portfolio_cash=500.0,
        cash_buffer=50.0,
        portfolio_value=500.0,
        max_position_pct=0.5,
    )

    assert mode == "ai_authoritative"
    assert reconciled[0].action == "wait"
    assert reconciled[0].suggested_shares is None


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
        mock_response.content = (
            "**Decisión global:** WAIT\n"
            "- Motivo: ninguna entrada cumple el margen de seguridad."
        )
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
        assert "Decisión global" in result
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
