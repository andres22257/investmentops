"""Contexto común sobre disponibilidad de datos para los agentes de IA.

Los prompts de InvestmentOps pueden recibir, además de sus métricas
específicas, un bloque estándar de contexto que indica qué secciones o
métricas están presentes y cuáles faltan. Eso permite que el modelo
explique explícitamente los huecos sin tratarlos como fallos.
"""

from __future__ import annotations

from typing import Any, Sequence


def build_analysis_context(
    *,
    available_sections: Sequence[str],
    missing_sections: Sequence[str] = (),
    notes: Sequence[str] = (),
) -> dict[str, Any]:
    """Construye un bloque uniforme de contexto de disponibilidad de datos.

    Parameters
    ----------
    available_sections:
        Nombres legibles de las secciones o métricas que sí llegaron al
        agente.
    missing_sections:
        Nombres legibles de las secciones o métricas que faltan. Su
        ausencia no es un error: el prompt debe tratarla como una
        limitación explícita y seguir con lo disponible.
    notes:
        Observaciones adicionales que el agente debería tener en cuenta.

    Returns
    -------
    dict[str, Any]
        Bloque serializable para enviar como parte del `data` del
        proveedor de IA.
    """
    return {
        "available_sections": list(dict.fromkeys(available_sections)),
        "missing_sections": list(dict.fromkeys(missing_sections)),
        "notes": list(notes),
        "partial_data_is_normal": True,
        "instruction": (
            "Si faltan secciones o métricas, no trates eso como un fallo. "
            "Describe explícitamente lo disponible, menciona lo faltante "
            "como limitación y continúa con el análisis normalmente. "
            "Si no hay información suficiente para una observación concreta, "
            "dilo claramente en vez de adivinar."
        ),
    }