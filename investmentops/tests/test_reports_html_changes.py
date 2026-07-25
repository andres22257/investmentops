"""Pruebas para la sección opcional "Cambios desde la última ejecución"
del generador HTML (investmentops.reports.html.render_html).

Cubre la tarea "Añadir a la plantilla de reporte (Markdown y HTML) una
sección opcional de 'cambios desde la última ejecución'" (TASKS.md, Fase
9, "Reportes"), equivalente HTML de `test_reports_markdown_changes.py`.
No prueba de nuevo `mark_changes`/`detect_changes` (ya cubiertos en sus
propios archivos de prueba).
"""

from investmentops.core.change_detection import ChangeSummary
from investmentops.core.orchestrator import assemble_research_result
from investmentops.reports import render_html


def test_render_omits_section_when_change_summary_not_given() -> None:
    result = assemble_research_result("AAPL", [])

    output = render_html(result)

    assert "Cambios desde la última ejecución" not in output


def test_render_includes_section_with_descriptions_when_has_changes() -> None:
    result = assemble_research_result("AAPL", [])
    change_summary = ChangeSummary(
        has_changes=True,
        descriptions=["Se encontraron 1 noticia nueva desde la última ejecución."],
    )

    output = render_html(result, change_summary=change_summary)

    assert "<h2>Cambios desde la última ejecución</h2>" in output
    assert (
        "<li>Se encontraron 1 noticia nueva desde la última ejecución.</li>"
        in output
    )


def test_render_indicates_no_changes_explicitly() -> None:
    result = assemble_research_result("AAPL", [])
    change_summary = ChangeSummary(has_changes=False, descriptions=[])

    output = render_html(result, change_summary=change_summary)

    assert "<h2>Cambios desde la última ejecución</h2>" in output
    assert (
        "<p>(sin cambios detectados, o sin histórico previo con el que comparar)</p>"
        in output
    )


def test_render_escapes_html_special_characters_in_descriptions() -> None:
    result = assemble_research_result("AAPL", [])
    change_summary = ChangeSummary(
        has_changes=True,
        descriptions=["<script>alert('x')</script> & otro cambio"],
    )

    output = render_html(result, change_summary=change_summary)

    assert "<script>alert" not in output
    assert "&lt;script&gt;" in output
    assert "&amp;" in output


def test_render_still_returns_valid_html_document_with_section() -> None:
    result = assemble_research_result("AAPL", [])
    change_summary = ChangeSummary(has_changes=False, descriptions=[])

    output = render_html(result, change_summary=change_summary)

    assert output.startswith("<!DOCTYPE html>")
    assert output.rstrip("\n").endswith("</html>")


def test_render_section_appears_after_strategies_section() -> None:
    result = assemble_research_result("AAPL", [])
    change_summary = ChangeSummary(has_changes=False, descriptions=[])

    output = render_html(result, change_summary=change_summary)

    assert output.index("<h2>Lecturas por estrategia de inversión</h2>") < output.index(
        "<h2>Cambios desde la última ejecución</h2>"
    )