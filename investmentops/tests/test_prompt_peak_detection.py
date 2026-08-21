"""Tests para verificar que el prompt de portfolio detecta picos por emoción de noticias."""

from investmentops.analysis_engines.prompts import load_prompt


def test_portfolio_prompt_includes_peak_detection_rules():
    """Test que el prompt de portfolio incluye reglas para detectar picos usando métricas integradas."""
    prompt = load_prompt("portfolio")

    # Verificar que el prompt menciona current_percentile
    assert "current_percentile" in prompt

    # Verificar que menciona no comprar en picos >= 90
    assert "current_percentile >= 90" in prompt or "current_percentile >=  90" in prompt

    # Verificar que menciona position_classification
    assert "position_classification" in prompt

    # Verificar que menciona VERY_EXPENSIVE o EXPENSIVE
    assert "VERY_EXPENSIVE" in prompt or "EXPENSIVE" in prompt

    # Verificar que menciona las métricas de sobrevaloración integradas
    assert "per_z_score" in prompt
    assert "erp_inverse" in prompt
    assert "ev_ebitda_vs_sector" in prompt
    assert "price_margin_divergence" in prompt
    assert "roic_vs_wacc" in prompt
    assert "rsi_weekly" in prompt
    assert "rsi_monthly" in prompt
    assert "ema_breakdown" in prompt


def test_portfolio_prompt_includes_simple_buy_rules():
    """Test que el prompt incluye reglas simples de compra usando métricas disponibles."""
    prompt = load_prompt("portfolio")

    # Verificar que menciona regla simple de compra
    assert "current_percentile < 70" in prompt or "current_percentile<70" in prompt

    # Verificar que menciona momentum positivo
    assert "momentum positivo" in prompt.lower() or "positive momentum" in prompt.lower()

    # Verificar que lista las métricas disponibles
    assert "Métricas disponibles" in prompt or "metricas disponibles" in prompt.lower()

    # Verificar que menciona recommended_buy_price como equivalente técnico
    assert "recommended_buy_price" in prompt


def test_portfolio_review_prompt_includes_peak_detection_for_selling():
    """Test que el prompt de portfolio-review incluye reglas para vender en picos."""
    prompt = load_prompt("portfolio")

    # Verificar que menciona vender parcialmente en picos
    assert "VENDER PARCIALMENTE" in prompt

    # Verificar que menciona current_percentile en contexto de venta
    assert "current_percentile >= 90" in prompt or "current_percentile >=  90" in prompt


def test_prompt_distinguishes_good_company_vs_good_entry():
    """Test que el prompt distingue entre empresa buena y buen punto de entrada."""
    prompt = load_prompt("portfolio")

    # Verificar que menciona que una empresa puede estar en pico temporal
    assert "pico temporal" in prompt.lower() or "temporary peak" in prompt.lower()


def test_prompt_mentions_news_emotion_risk():
    """Test que el prompt menciona el riesgo de emoción por noticias."""
    prompt = load_prompt("portfolio")

    # Verificar que menciona noticias positivas + pico
    assert "noticias" in prompt.lower() or "news" in prompt.lower()
    assert "positivas" in prompt.lower() or "positive" in prompt.lower()


def test_prompt_includes_simple_rule_section():
    """Test que el prompt incluye sección de regla simple."""
    prompt = load_prompt("portfolio")

    # Verificar que menciona REGLA SIMPLE
    assert "REGLA SIMPLE" in prompt or "REGLA SIMPLE:" in prompt


def test_prompt_emphasizes_medium_long_term_focus():
    """Test que el prompt enfatiza el enfoque en mediano/largo plazo con métricas de sobrevaloración integradas."""
    prompt = load_prompt("portfolio")

    # Verificar que menciona mediano/largo plazo
    assert "MEDIANO/LARGO PLAZO" in prompt or "mediano/largo plazo" in prompt.lower()

    # Verificar que menciona priorizar fundamentales sobre técnicos de corto plazo
    assert "fundamentales" in prompt.lower()
    assert "corto plazo" in prompt.lower() or "short term" in prompt.lower()

    # Verificar que menciona usar momentum_30d y momentum_90d más que momentum_7d
    assert "momentum_30d" in prompt
    assert "momentum_90d" in prompt
    assert "momentum_7d" in prompt

    # Verificar que menciona que volume_spike y volatility tienen menos peso
    assert "volume_spike" in prompt
    assert "volatility" in prompt

    # Verificar que menciona las métricas de sobrevaloración integradas para mediano/largo plazo
    assert "per_z_score" in prompt
    assert "erp_inverse" in prompt
    assert "ev_ebitda_vs_sector" in prompt
    assert "price_margin_divergence" in prompt
    assert "roic_vs_wacc" in prompt
