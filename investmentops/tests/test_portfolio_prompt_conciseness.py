"""Tests para verificar que el prompt de portfolio es extremadamente conciso."""

from investmentops.analysis_engines.prompts import load_prompt


def test_portfolio_prompt_requires_extreme_conciseness():
    """Test que el prompt requiere respuesta extremadamente concisa."""
    prompt = load_prompt("portfolio")

    # Verificar que menciona respuesta extremadamente concisa
    assert "EXTREMADAMENTE CONCISA" in prompt or "extremadamente concisa" in prompt.lower()

    # Verificar que prohíbe razonamiento paso a paso
    assert "No mostrar razonamiento paso a paso" in prompt or "no mostrar razonamiento" in prompt.lower()

    # Verificar que prohíbe deliberaciones internas
    assert "deliberaciones internas" in prompt.lower()

    # Verificar que limita la longitud de respuesta
    assert "3-5 líneas" in prompt or "máximo" in prompt.lower()

    # Verificar que menciona formato obligatorio
    assert "Formato obligatorio" in prompt or "formato obligatorio" in prompt.lower()


def test_portfolio_prompt_prohibits_long_explanations():
    """Test que el prompt prohíbe explicaciones largas."""
    prompt = load_prompt("portfolio")

    # Verificar que prohíbe análisis largos
    assert "análisis largos" in prompt.lower() or "ensayo largo" in prompt.lower()

    # Verificar que prohíbe repetir información
    assert "repetir información" in prompt.lower()

    # Verificar que prohíbe divagar
    assert "divagar" in prompt.lower()


def test_portfolio_prompt_has_strict_format():
    """Test que el prompt tiene un formato estricto."""
    prompt = load_prompt("portfolio")

    # Verificar que tiene formato para COMPRAR
    assert "COMPRAR a $" in prompt

    # Verificar que tiene formato para VENDER
    assert "VENDER a $" in prompt

    # Verificar que tiene formato para ESPERAR
    assert "ESPERAR:" in prompt