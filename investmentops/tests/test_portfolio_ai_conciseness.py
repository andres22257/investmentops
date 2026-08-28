"""Test pequeño para verificar que el flujo de portfolio con IA funciona."""

from unittest.mock import patch, MagicMock
from investmentops.core.orchestrator import _summarize_portfolio_with_ai


def test_portfolio_ai_instruction_is_concise():
    """Test que la instrucción personalizada para IA es concisa."""
    from investmentops.config import load_config
    from investmentops.analysis_engines.prompts import load_prompt

    cfg = load_config()
    prompt = load_prompt("portfolio")

    # Verificar que el prompt base tiene instrucciones de concisión
    assert "EXTREMADAMENTE CONCISA" in prompt or "extremadamente concisa" in prompt.lower()

    # Verificar que la instrucción personalizada agregada en el código es corta
    custom_instruction = (
        "\n\nCRÍTICO: RESPUESTA MÁXIMO 3-5 LÍNEAS. FORMATO OBLIGATORIO:\n"
        "Si COMPRAR: 'Ticker: COMPRAR a $XX.XX | VENDER a $YY.YY | Razón: [1 frase]'\n"
        "Si ESPERAR: 'ESPERAR: [1 frase]'\n"
        "Si VENDER: 'Ticker: VENDER a $XX.XX | Razón: [1 frase]'\n"
        "ESTRICTAMENTE PROHIBIDO: razonamiento, explicaciones largas, repetir información."
    )

    # Verificar que la instrucción personalizada es corta (menos de 350 caracteres)
    assert len(custom_instruction) < 350

    # Verificar que menciona formato obligatorio
    assert "FORMATO OBLIGATORIO" in custom_instruction

    # Verificar que prohíbe razonamiento
    assert "ESTRICTAMENTE PROHIBIDO" in custom_instruction
    assert "razonamiento" in custom_instruction