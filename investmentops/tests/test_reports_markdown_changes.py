"""Pruebas para la sección opcional "Cambios desde la última ejecución"
del generador Markdown (investmentops.reports.markdown.render_markdown).

Cubre la tarea "Añadir a la plantilla de reporte (Markdown y HTML) una
sección opcional de 'cambios desde la última ejecución'" (TASKS.md, Fase
9, "Reportes"), sobre el `ChangeSummary` ya producido por
`investmentops.core.change_detection.mark_changes`. No prueba de nuevo
`mark_changes`/`detect_changes` (ya cubiertos en
`test_core_change_detection.py`/`test_core_change_detection_marking.py`):
construye directamente los `ChangeSummary` de entrada.
"""

from investmentops.core.change_detection import ChangeSummary
from investmentops.core.orchestrator import assemble_research_result
from investmentops.reports import render_markdown


def test_render_omits_section_when_change_summary_not_given() -> None:
    result = assemble_research_result("AAPL", [])

    output = render_markdown(result)

    assert "Cambios desde la última ejecución" not in output


def test_render_includes_section_with_descriptions_when_has_changes() -> None:
    result = assemble_research_result("AAPL", [])
    change_summary = ChangeSummary(
        has_changes=True,
        descriptions=["Se encontraron 1 noticia nueva desde la última ejecución."],
    )

    output = render_markdown(result, change_summary=change_summary)

    assert "## Cambios desde la última ejecución" in output
    assert "- Se encontraron 1 noticia nueva desde la última ejecución." in output


def test_render_indicates_no_changes_explicitly() -> None:
    result = assemble_research_result("AAPL", [])
    change_summary = ChangeSummary(has_changes=False, descriptions=[])

    output = render_markdown(result, change_summary=change_summary)

    assert "## Cambios desde la última ejecución" in output
    assert (
        "(sin cambios detectados, o sin histórico previo con el que comparar)"
        in output
    )


def test_render_section_is_the_last_section_of_the_document() -> None:
    result = assemble_research_result("AAPL", [])
    change_summary = ChangeSummary(has_changes=False, descriptions=[])

    output = render_markdown(result, change_summary=change_summary)

    assert output.rstrip("\n").endswith(
        output[output.index("## Cambios desde la última ejecución"):].rstrip("\n")
    )


def test_render_shows_multiple_descriptions_in_order() -> None:
    result = assemble_research_result("AAPL", [])
    change_summary = ChangeSummary(
        has_changes=True,
        descriptions=[
            "Se encontraron 2 noticias nuevas desde la última ejecución.",
            "El precio subió un 20.0% desde la última ejecución (umbral: 5%).",
        ],
    )

    output = render_markdown(result, change_summary=change_summary)

    first_index = output.index("noticias nuevas")
    second_index = output.index("El precio subió")
    assert first_index < second_index


def test_render_without_change_summary_matches_previous_behavior() -> None:
    """Regresión: sin `change_summary`, el reporte sigue terminando en la
    sección de estrategias, sin ningún cambio en su contenido previo."""
    result = assemble_research_result("AAPL", [])

    output = render_markdown(result)

    assert output.rstrip("\n").endswith(
        output[output.index("## Lecturas por estrategia de inversión"):].rstrip("\n")
    )