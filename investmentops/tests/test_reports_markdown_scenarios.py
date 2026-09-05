"""Regresión: la sección de escenarios se añade sin recortar las existentes (Fase 8)."""

from investmentops.core.orchestrator import assemble_research_result
from investmentops.reports import render_markdown

_ALWAYS_SECTIONS = [
    "## Salud financiera",
    "## Valoración",
    "## Evolución de ingresos y beneficios",
    "## Noticias recientes relevantes",
    "## Trading de corto plazo",
    "## Comparables del sector",
    "## Lecturas por estrategia de inversión",
    "## Resumen ejecutivo",
]


def test_render_markdown_keeps_all_sections_and_adds_scenarios():
    result = assemble_research_result("AAPL", [])
    output = render_markdown(result)

    for section in _ALWAYS_SECTIONS:
        assert section in output
    assert "## Escenarios (1-2 años)" in output
    assert output.index("## Escenarios (1-2 años)") < output.index("## Resumen ejecutivo")
