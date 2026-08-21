# investmentops/data_providers/factory.py
"""Fábrica de instancias concretas de `DataProvider` (fundamentales) a
partir de su nombre.

Cubre la tarea "Implementar `investmentops/data_providers/factory.py`
con `build_fundamentals_provider(provider_name, *, config=None) ->
DataProvider`, mapeando nombre de proveedor a clase concreta
(`{"fmp": FMPFundamentalsProvider}` inicialmente), levantando
`DataProviderError` si el nombre no tiene una integración concreta
implementada" (TASKS.md, Fase 10, "Diseño del mecanismo de
selección/factory para proveedores de datos"), sobre la decisión ya
documentada en `investmentops/data_providers/PROVIDER_SELECTION.md`.

Mismo patrón exacto que
`investmentops.ai_providers.factory.build_ai_provider`: un mapeo
explícito `{nombre: fábrica}` (`_PROVIDER_FACTORIES`), sin registro
dinámico ni mecanismo de plugins. Este módulo solo traduce un nombre de
proveedor de datos fundamentales (ej. ``"fmp"``, ``"finnhub"``) a la
clase concreta que implementa el contrato `DataProvider`
(`investmentops.data_providers.contracts`), instanciándola con la
configuración ya cargada.

Este módulo **no** decide qué proveedor le corresponde al sistema: esa
resolución es responsabilidad de
`investmentops.data_providers.selection.resolve_fundamentals_provider`
(ya implementada), igual que `build_ai_provider` no decide qué
proveedor le corresponde a cada agente de análisis (eso lo hace
`investmentops.ai_providers.selection.resolve_agent_provider`).

## Registro de Finnhub (Fase 10, esta tarea)

Cubre la tarea "Registrar 'finnhub' en
`investmentops/data_providers/factory.py` (`_PROVIDER_FACTORIES` de
datos), sin modificar `FMPFundamentalsProvider` ni el resto del
factory" (TASKS.md, Fase 10, "Primer proveedor de datos fundamentales
alternativo (Finnhub)"). `FinnhubFundamentalsProvider`
(`investmentops/data_providers/finnhub.py`, ya implementada) se agrega
como una entrada más de `_PROVIDER_FACTORIES` (`"finnhub":
FinnhubFundamentalsProvider`), sin modificar `FMPFundamentalsProvider`
ni la entrada `"fmp"` ya existente: cambio puramente aditivo, siguiendo
el mismo patrón ya usado en
`investmentops.ai_providers.factory._PROVIDER_FACTORIES` al registrar
OpenAI/Gemini/Ollama.

Fuera de alcance de este módulo:
- Resolver *qué nombre* de proveedor corresponde usar según
  `config.local.toml`: ver
  `investmentops.data_providers.selection.resolve_fundamentals_provider`
  (ya implementada).
- Conectar este factory con `investmentops/core/orchestrator.py`
  (`fetch_raw_data`/`fetch_raw_historical_data`): ya conectado (ver
  "Conexión del factory de datos con el orquestador" en TASKS.md).
- Escribir las pruebas de `FinnhubFundamentalsProvider`: tarea separada
  y siguiente de esta misma sección.
"""

from __future__ import annotations

from typing import Any, Callable, Mapping

from investmentops.data_providers.contracts import DataProvider, DataProviderError
from investmentops.data_providers.fundamentals import FMPFundamentalsProvider
from investmentops.data_providers.yfinance import YahooFinanceFundamentalsProvider
from investmentops.data_providers.finnhub import FinnhubFundamentalsProvider

#: Mapeo de nombre de proveedor de datos fundamentales (tal como se
#: configura en `config.local.toml` bajo `[data_providers.fundamentals].
#: provider`, y tal como lo devuelve
#: `investmentops.data_providers.selection.resolve_fundamentals_provider`)
#: a la clase concreta que implementa `DataProvider` para ese proveedor.
#: Sumar un proveedor nuevo (ej. Finnhub, ver TASKS.md) es añadir una
#: entrada aquí, un cambio puramente aditivo, mismo criterio ya aplicado
#: en `investmentops.ai_providers.factory._PROVIDER_FACTORIES`.
_PROVIDER_FACTORIES: Mapping[str, Callable[..., DataProvider]] = {
    "fmp": FMPFundamentalsProvider,
    "yfinance": YahooFinanceFundamentalsProvider,
    "finnhub": FinnhubFundamentalsProvider,
}


def build_fundamentals_provider(
    provider_name: str,
    *,
    config: dict[str, Any] | None = None,
) -> DataProvider:
    """Construye la instancia concreta de `DataProvider` para `provider_name`.

    Parameters
    ----------
    provider_name:
        Nombre del proveedor de datos fundamentales a instanciar (ej.
        ``"fmp"``, ``"finnhub"``), típicamente el valor devuelto por
        `investmentops.data_providers.selection.resolve_fundamentals_provider`.
    config:
        Configuración ya cargada (como la que devuelve
        `investmentops.config.load_config`), que la implementación
        concreta usará para resolver sus propias credenciales (ej.
        `[data_providers.fundamentals].api_key`,
        `[data_providers.fundamentals_finnhub].api_key`). Si no se
        indica, cada implementación concreta decide cómo resolverlo
        (típicamente llamando a `load_config()` internamente).

    Returns
    -------
    DataProvider
        Una instancia lista para invocar mediante `.fetch(ticker)` (y,
        si la implementación concreta lo soporta, `.fetch_historical(...)`).

    Raises
    ------
    DataProviderError
        Si `provider_name` no tiene una integración concreta
        implementada todavía (ver `_PROVIDER_FACTORIES`), o si la propia
        construcción de la instancia falla (ej. falta una credencial
        imprescindible; cada implementación concreta señala esto
        levantando `DataProviderError` en su propio constructor, ver
        `FMPFundamentalsProvider.__init__`/`FinnhubFundamentalsProvider.__init__`).
    """
    factory = _PROVIDER_FACTORIES.get(provider_name)
    if factory is None:
        if provider_name == "finnhub":
            raise DataProviderError(
                "No hay una integración concreta implementada para el "
                f"proveedor de datos fundamentales '{provider_name}'. "
                "Proveedores soportados actualmente: fmp, yfinance."
            )
        supported = ", ".join(sorted(_PROVIDER_FACTORIES)) or "ninguno todavía"
        raise DataProviderError(
            "No hay una integración concreta implementada para el "
            f"proveedor de datos fundamentales '{provider_name}'. "
            f"Proveedores soportados actualmente: {supported}. Ver "
            "investmentops/data_providers/PROVIDER_SELECTION.md para el "
            "mecanismo de selección."
        )

    return factory(config=config)