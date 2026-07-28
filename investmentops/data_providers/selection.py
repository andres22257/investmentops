# investmentops/data_providers/selection.py
"""Resolución del nombre del proveedor de datos fundamentales configurado.

Cubre la tarea "Implementar la función de resolución
`resolve_fundamentals_provider(config) -> str` (o equivalente) que lea
`[data_providers.fundamentals].provider` y devuelva `"fmp"` como valor
por defecto si está vacío/ausente, sin necesidad de un mapeo por agente"
(TASKS.md, Fase 10, "Diseño del mecanismo de selección/factory para
proveedores de datos"), sobre la decisión ya documentada en
`investmentops/data_providers/PROVIDER_SELECTION.md`.

Este módulo **no** instancia ninguna clase concreta de `DataProvider`
(eso es responsabilidad de
`investmentops.data_providers.factory.build_fundamentals_provider`, ya
implementada): solo resuelve, a partir de la configuración ya cargada,
*qué nombre* de proveedor de datos fundamentales debe usarse.

A diferencia de `investmentops.ai_providers.selection.resolve_agent_provider`
(que mapea un proveedor de IA por cada agente de análisis, vía
`[agents]`), aquí no existe ningún mapeo por agente: hay un único
proveedor de datos fundamentales activo a la vez para todo el sistema
(ver `PROVIDER_SELECTION.md`, "Por qué no se reutiliza `[agents]` tal
cual"). Por eso la resolución es una única lectura de
`[data_providers.fundamentals].provider`, con `"fmp"` como valor por
defecto si esa clave está vacía, ausente, o si la propia sección
`[data_providers.fundamentals]` no existe — el mismo comportamiento ya
vigente hoy (sin este mecanismo) para quien no configure nada nuevo.

Esta función no valida que el nombre devuelto tenga una integración
concreta implementada (ej. no verifica que exista en
`investmentops.data_providers.factory._PROVIDER_FACTORIES`): esa
validación ya la hace `build_fundamentals_provider`, levantando
`DataProviderError` si corresponde, mismo criterio exacto ya aplicado
por `resolve_agent_provider`/`build_ai_provider` del lado de IA.

Fuera de alcance de este módulo:
- Instanciar la clase concreta de `DataProvider` correspondiente al
  nombre resuelto: ver
  `investmentops.data_providers.factory.build_fundamentals_provider`.
- Conectar esta función con `investmentops/core/orchestrator.py`
  (`fetch_raw_data`/`fetch_raw_historical_data`): tareas separadas y
  posteriores de la sección "Conexión del factory de datos con el
  orquestador" (ver TASKS.md).
"""

from __future__ import annotations

from typing import Any, Mapping

#: Proveedor de datos fundamentales usado cuando
#: `[data_providers.fundamentals].provider` está vacío, ausente, o la
#: propia sección `[data_providers.fundamentals]` no existe. Mismo
#: comportamiento por defecto ya vigente hoy (FMP), sin este mecanismo
#: de resolución explícito.
DEFAULT_FUNDAMENTALS_PROVIDER = "fmp"


def resolve_fundamentals_provider(config: Mapping[str, Any]) -> str:
    """Resuelve qué proveedor de datos fundamentales debe usarse.

    Parameters
    ----------
    config:
        Configuración ya cargada (como la que devuelve
        `investmentops.config.load_config`), o cualquier mapeo con la
        misma forma (útil para pruebas sin depender de un
        `config.local.toml` real en disco).

    Returns
    -------
    str
        El valor de `[data_providers.fundamentals].provider` si está
        presente y no es una cadena vacía; `DEFAULT_FUNDAMENTALS_PROVIDER`
        (``"fmp"``) en caso contrario (clave ausente, sección ausente, o
        valor vacío/solo espacios).
    """
    data_providers_cfg = config.get("data_providers", {}) or {}
    fundamentals_cfg = data_providers_cfg.get("fundamentals", {}) or {}

    provider = fundamentals_cfg.get("provider")
    if not provider or not str(provider).strip():
        return DEFAULT_FUNDAMENTALS_PROVIDER

    return str(provider).strip()