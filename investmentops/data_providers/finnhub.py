# investmentops/data_providers/finnhub.py
"""Cliente mínimo de Finnhub — proveedor alternativo de datos fundamentales.

Cubre la tarea "Implementar `FinnhubFundamentalsProvider` en
`investmentops/data_providers/finnhub.py`, cumpliendo el contrato
`DataProvider` (`fetch(ticker) -> RawProviderData`), leyendo sus
credenciales desde una sección nueva y separada
`[data_providers.fundamentals_finnhub]`..." (TASKS.md, Fase 10, "Primer
proveedor de datos fundamentales alternativo (Finnhub)"), sobre el
mapeo de endpoints ya decidido y documentado en
`investmentops/data_providers/FINNHUB_MAPPING.md`.

Este módulo implementa el contrato `DataProvider`
(investmentops.data_providers.contracts): recibe un ticker y devuelve
`RawProviderData` cuyo `payload` tiene **exactamente la misma forma** ya
esperada por `investmentops.data_layer.normalization.financial_statement_from_raw`/
`market_data_from_raw` (las mismas que ya consume `FMPFundamentalsProvider`):
un dict con las claves `"income_statement"`, `"balance_sheet_statement"`
y `"quote"`, cada una una lista con al menos el elemento más reciente
primero, con los campos `"revenue"`/`"netIncome"`/`"date"`,
`"totalDebt"`, y `"price"`/`"marketCap"`/`"timestamp"` respectivamente.
Esto es lo que permite que `FinnhubFundamentalsProvider` sea
intercambiable con `FMPFundamentalsProvider` sin tocar la capa de
normalización ni los agentes de análisis (ver `FINNHUB_MAPPING.md`, "Por
qué este mapeo importa antes de escribir código").

## Endpoints usados (ver `FINNHUB_MAPPING.md`)

- `GET /stock/financials-reported?symbol=<ticker>&freq=annual`: una
  única llamada que trae, por cada periodo reportado, dos bloques de
  conceptos línea a línea (`"report"."ic"` para el estado de resultados,
  `"report"."bs"` para el balance general). A diferencia de FMP (campos
  con nombre fijo), aquí cada concepto viene como
  `{"concept": ..., "label": ..., "value": ...}`, por lo que este
  cliente busca dentro de esa lista los conceptos correspondientes a
  ingresos, utilidad neta y deuda total (`_find_concept_value`), usando
  una lista de identificadores XBRL candidatos en orden de prioridad
  (`_REVENUE_CONCEPTS`, `_NET_INCOME_CONCEPTS`, `_TOTAL_DEBT_CONCEPTS`).
  Un periodo cuyo concepto buscado no aparece en la lista simplemente no
  se incluye en la sección correspondiente del `payload` (no se inventa
  ni se aproxima un valor).
- `GET /quote?symbol=<ticker>`: precio actual (`"c"`) y timestamp de la
  cotización (`"t"`, ya en segundos Unix, mismo formato que ya espera
  `market_data_from_raw`).
- `GET /stock/profile2?symbol=<ticker>`: `"marketCapitalization"`, que
  Finnhub entrega en **millones** (a diferencia de FMP, que la entrega
  en unidades absolutas); este cliente la convierte multiplicando por
  1,000,000 antes de incluirla en el `payload`, para que
  `market_data_from_raw` la interprete de la misma forma que ya lo hace
  para FMP.

`quote` combina las dos últimas llamadas en un único elemento de la
lista `"quote"` del `payload`, mismo criterio ya usado por
`FMPFundamentalsProvider.fetch` para combinar varios endpoints propios.

## Credenciales

Lee su API key desde una sección **nueva y separada**,
`[data_providers.fundamentals_finnhub]` (no
`[data_providers.fundamentals]`, que sigue siendo la sección de FMP), en
`config.local.toml`/`config.example.toml`, mismo criterio ya aplicado en
`NEWS_PROVIDER.md`/`COMPARABLES_PROVIDER.md` para no acoplar
accidentalmente las credenciales de proveedores distintos aunque en el
futuro ambos convivan configurados a la vez.

## Manejo de errores

Mismo criterio ya aplicado por `FMPFundamentalsProvider`/
`FMPComparablesProvider`: cualquier fallo de red, autenticación
(401/403), límite de tasa (429), error de servidor (≥400), o respuesta
no interpretable como JSON se traduce a `DataProviderError`, nunca se
deja escapar una excepción específica de `requests` sin traducir. Si
`/stock/financials-reported` no devuelve ningún periodo utilizable
(ningún concepto de ingresos/utilidad neta/deuda encontrado para ningún
periodo), se señala `DataProviderError` indicando que el ticker no
existe o Finnhub no devolvió datos, mismo criterio ya usado por
`FMPFundamentalsProvider.fetch` para un ticker inexistente.

Fuera de alcance de este módulo (tareas separadas y siguientes de esta
misma sección de `TASKS.md`):
- Registrar `"finnhub"` en `investmentops/data_providers/factory.py`.
- Escribir las pruebas de este proveedor.
- Confirmar/implementar soporte de series históricas (`fetch_historical`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import requests

from investmentops.config import load_config
from investmentops.data_providers.contracts import (
    DataProviderError,
    ProviderMetadata,
    RawProviderData,
)

DEFAULT_BASE_URL = "https://finnhub.io/api/v1"

_REPORTS_ENDPOINT = "/stock/financials-reported"
_QUOTE_ENDPOINT = "/quote"
_PROFILE_ENDPOINT = "/stock/profile2"

# Identificadores de concepto XBRL candidatos para cada campo del estado
# de resultados/balance general, en orden de prioridad (se usa el primer
# concepto que aparezca en la lista de conceptos de ese periodo). No es
# una lista exhaustiva de toda la taxonomía posible: cubre los
# identificadores más comunes reportados por empresas estadounidenses.
_REVENUE_CONCEPTS: tuple[str, ...] = (
    "us-gaap_Revenues",
    "us-gaap_RevenueFromContractWithCustomerExcludingAssessedTax",
    "us-gaap_SalesRevenueNet",
)
_NET_INCOME_CONCEPTS: tuple[str, ...] = (
    "us-gaap_NetIncomeLoss",
    "us-gaap_ProfitLoss",
)
_TOTAL_DEBT_CONCEPTS: tuple[str, ...] = (
    "us-gaap_Liabilities",
    "us-gaap_LiabilitiesCurrent",
)


def _find_concept_value(
    items: list[dict[str, Any]], candidates: tuple[str, ...]
) -> float | None:
    """Busca, dentro de una lista de conceptos de un reporte de Finnhub, el
    primer valor cuyo `"concept"` coincida con alguno de `candidates`.

    Parameters
    ----------
    items:
        Lista de conceptos línea a línea (`"report"."ic"`/`"report"."bs"`
        de `/stock/financials-reported`), cada uno con `"concept"` y
        `"value"`.
    candidates:
        Identificadores de concepto a buscar, en orden de prioridad (se
        devuelve el primero que aparezca con un valor no nulo).

    Returns
    -------
    float | None
        El valor del primer concepto candidato encontrado, o ``None`` si
        ninguno aparece en `items` (no se aproxima ni se inventa un
        valor sustituto).
    """
    by_concept = {
        item.get("concept"): item.get("value")
        for item in items
        if isinstance(item, dict)
    }
    for concept in candidates:
        value = by_concept.get(concept)
        if value is not None:
            return value
    return None


def _normalize_date(raw_date: Any) -> str | None:
    """Normaliza el campo de fecha de Finnhub a YYYY-MM-DD.

    Finnhub puede devolver fechas de corte como "YYYY-MM-DD HH:MM:SS".
    Esta función conserva solo la fecha en formato ISO esperado por el
    normalizador del proyecto.
    """
    if raw_date is None:
        return None

    if isinstance(raw_date, str):
        try:
            parsed = datetime.fromisoformat(raw_date)
        except ValueError:
            try:
                parsed = datetime.strptime(raw_date, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                return None
        return parsed.date().isoformat()

    if isinstance(raw_date, datetime):
        return raw_date.date().isoformat()

    return None


def _attach_point_provenance(
    points: list[dict[str, Any]], metadata: ProviderMetadata
) -> list[dict[str, Any]]:
    """Adjunta procedencia a cada punto de una serie histórica."""
    return [
        {**point, "source": metadata.source, "queried_at": metadata.queried_at.isoformat()}
        for point in points
    ]


class FinnhubFundamentalsProvider:
    """Cliente mínimo de Finnhub que cumple el contrato `DataProvider`.

    Ver investmentops.data_providers.contracts.DataProvider: cualquier
    objeto con un método `fetch(ticker) -> RawProviderData` cumple el
    contrato de forma estructural (`Protocol`), sin necesidad de heredar
    de una clase base. Esta clase es una implementación concreta de ese
    contrato para Finnhub, el primer proveedor de datos fundamentales
    alternativo a FMP (ver `FINNHUB_MAPPING.md`).
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        *,
        config: dict[str, Any] | None = None,
        timeout: float = 10.0,
    ) -> None:
        """Crea el cliente, resolviendo credenciales desde argumentos o config.

        Parameters
        ----------
        api_key:
            API key de Finnhub. Si no se indica, se intenta leer desde
            `config.local.toml`, sección
            `[data_providers.fundamentals_finnhub]` (sección nueva y
            separada de `[data_providers.fundamentals]`, que sigue
            siendo la de FMP).
        base_url:
            URL base de la API de Finnhub. Si no se indica, se intenta
            leer desde la misma sección de configuración; si tampoco
            está ahí, se usa `DEFAULT_BASE_URL`.
        config:
            Diccionario de configuración ya cargado (como el que
            devuelve `investmentops.config.load_config`). Útil para
            pruebas, para no depender de un `config.local.toml` real en
            disco. Si no se indica y falta `api_key` o `base_url`, se
            llama a `load_config()` para leer el archivo real.
        timeout:
            Tiempo máximo (segundos) de espera por solicitud HTTP.
        """
        if api_key is None:
            cfg = config if config is not None else load_config()
            finnhub_cfg = cfg.get("data_providers", {}).get("fundamentals_finnhub", {})
            api_key = api_key or finnhub_cfg.get("api_key")
            base_url = base_url or finnhub_cfg.get("base_url")

        if not api_key:
            raise DataProviderError(
                "Falta la API key de Finnhub. Configúrala en "
                "config.local.toml, sección "
                "[data_providers.fundamentals_finnhub] (ver "
                "CONFIGURATION.md)."
            )

        self._api_key = api_key
        self._base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._timeout = timeout

    def fetch(self, ticker: str) -> RawProviderData:
        """Obtiene los datos crudos de una empresa desde Finnhub.

        Consulta `/stock/financials-reported` (estado de resultados y
        balance general combinados), `/quote` (precio) y
        `/stock/profile2` (capitalización de mercado) para `ticker`, y
        combina sus respuestas en un único `payload` con la misma forma
        ya esperada por `investmentops.data_layer.normalization`
        (`"income_statement"`, `"balance_sheet_statement"`, `"quote"`,
        ver docstring del módulo).

        Parameters
        ----------
        ticker:
            Identificador de la empresa a consultar (ej. ``"AAPL"``). Se
            normaliza a mayúsculas, mismo criterio ya usado por
            `FMPFundamentalsProvider.fetch`.

        Returns
        -------
        RawProviderData
            Datos crudos con `payload["income_statement"]`/
            `payload["balance_sheet_statement"]` (uno o más periodos, el
            más reciente primero, tal como ya los ordena la respuesta de
            Finnhub) y `payload["quote"]` (a lo sumo un único elemento,
            el más reciente), junto con los metadatos de procedencia de
            esta consulta (`source="finnhub"`).

        Raises
        ------
        DataProviderError
            Si el ticker está vacío, si Finnhub no responde (error de
            red), si la API key es inválida, si Finnhub responde con un
            error HTTP, si la respuesta no se puede interpretar como
            JSON, o si no se encontró ningún periodo con conceptos de
            ingresos/utilidad neta/deuda utilizables (equivalente a "el
            ticker no existe" para `FMPFundamentalsProvider.fetch`).
        """
        if not ticker or not ticker.strip():
            raise DataProviderError("El ticker no puede estar vacío.")

        ticker = ticker.strip().upper()

        reports = self._get(
            _REPORTS_ENDPOINT, ticker, {"symbol": ticker, "freq": "annual"}
        )
        data_points = reports.get("data") if isinstance(reports, dict) else None
        data_points = data_points or []

        income_statement: list[dict[str, Any]] = []
        balance_sheet_statement: list[dict[str, Any]] = []

        for point in data_points:
            if not isinstance(point, dict):
                continue
            report = point.get("report") or {}
            period_end_raw = point.get("endDate") or point.get("year")
            period_end = _normalize_date(period_end_raw)
            if period_end is None:
                continue

            ic_items = report.get("ic") or []
            bs_items = report.get("bs") or []

            revenue = _find_concept_value(ic_items, _REVENUE_CONCEPTS)
            net_income = _find_concept_value(ic_items, _NET_INCOME_CONCEPTS)
            total_debt = _find_concept_value(bs_items, _TOTAL_DEBT_CONCEPTS)

            if revenue is not None and net_income is not None:
                income_statement.append(
                    {
                        "date": period_end,
                        "revenue": revenue,
                        "netIncome": net_income,
                    }
                )
            if total_debt is not None:
                balance_sheet_statement.append(
                    {"date": period_end, "totalDebt": total_debt}
                )

        if not income_statement and not balance_sheet_statement:
            raise DataProviderError(
                f"El ticker '{ticker}' no existe o Finnhub no devolvió "
                "datos financieros reportados utilizables para él."
            )

        quote_data = self._get(_QUOTE_ENDPOINT, ticker, {"symbol": ticker})
        profile_data = self._get(_PROFILE_ENDPOINT, ticker, {"symbol": ticker})

        price = quote_data.get("c") if isinstance(quote_data, dict) else None
        timestamp = quote_data.get("t") if isinstance(quote_data, dict) else None
        market_cap_millions = (
            profile_data.get("marketCapitalization")
            if isinstance(profile_data, dict)
            else None
        )
        market_cap = (
            market_cap_millions * 1_000_000 if market_cap_millions is not None else None
        )

        quote: list[dict[str, Any]] = []
        if price is not None and market_cap is not None and timestamp is not None:
            quote.append(
                {"price": price, "marketCap": market_cap, "timestamp": timestamp}
            )

        payload: dict[str, Any] = {
            "income_statement": income_statement,
            "balance_sheet_statement": balance_sheet_statement,
            "quote": quote,
        }

        metadata = ProviderMetadata(
            source="finnhub",
            queried_at=datetime.now(timezone.utc),
            reliability="alta",
        )

        return RawProviderData(ticker=ticker, payload=payload, metadata=metadata)

    def fetch_historical(
        self,
        ticker: str,
        *,
        period: str = "annual",
        limit: int = 5,
    ) -> RawProviderData:
        """Obtiene series históricas de ingresos y deuda desde Finnhub."""
        if not ticker or not ticker.strip():
            raise DataProviderError("El ticker no puede estar vacío.")

        if period not in ("annual", "quarter"):
            raise DataProviderError(
                "El parámetro 'period' debe ser uno de ('annual', 'quarter'), "
                f"no {period!r}."
            )

        if limit < 1:
            raise DataProviderError(
                "El parámetro 'limit' debe ser un entero mayor o igual a 1, "
                f"no {limit!r}."
            )

        ticker = ticker.strip().upper()
        freq = period if period == "annual" else "quarterly"

        reports = self._get(
            _REPORTS_ENDPOINT, ticker, {"symbol": ticker, "freq": freq}
        )
        data_points = reports.get("data") if isinstance(reports, dict) else None
        data_points = data_points or []

        income_statement: list[dict[str, Any]] = []
        balance_sheet_statement: list[dict[str, Any]] = []

        for point in data_points:
            if not isinstance(point, dict):
                continue
            report = point.get("report") or {}
            period_end_raw = point.get("endDate") or point.get("year")
            period_end = _normalize_date(period_end_raw)
            if period_end is None:
                continue

            ic_items = report.get("ic") or []
            bs_items = report.get("bs") or []

            revenue = _find_concept_value(ic_items, _REVENUE_CONCEPTS)
            net_income = _find_concept_value(ic_items, _NET_INCOME_CONCEPTS)
            total_debt = _find_concept_value(bs_items, _TOTAL_DEBT_CONCEPTS)

            if revenue is not None and net_income is not None:
                income_statement.append(
                    {
                        "date": period_end,
                        "revenue": revenue,
                        "netIncome": net_income,
                    }
                )
            if total_debt is not None:
                balance_sheet_statement.append(
                    {"date": period_end, "totalDebt": total_debt}
                )

        income_statement = income_statement[:limit]
        balance_sheet_statement = balance_sheet_statement[:limit]

        if not income_statement:
            raise DataProviderError(
                f"El ticker '{ticker}' no existe o Finnhub no devolvió "
                "datos históricos utilizables para él."
            )

        metadata = ProviderMetadata(
            source="finnhub",
            queried_at=datetime.now(timezone.utc),
            reliability="alta",
        )

        payload: dict[str, Any] = {
            "income_statement": _attach_point_provenance(income_statement, metadata),
            "balance_sheet_statement": _attach_point_provenance(
                balance_sheet_statement, metadata
            ),
        }

        return RawProviderData(ticker=ticker, payload=payload, metadata=metadata)

    def _get(self, path: str, ticker: str, params: dict[str, Any]) -> Any:
        """Ejecuta una solicitud GET a un endpoint de Finnhub y devuelve su JSON.

        Traduce cualquier fallo (de red, de autenticación, de formato) a
        `DataProviderError`, conforme al contrato `DataProvider`: nunca
        deja escapar una excepción específica de `requests`. Mismo
        patrón ya usado por `FMPFundamentalsProvider._get`.

        Parameters
        ----------
        path:
            Ruta del endpoint a consultar (ej. `_QUOTE_ENDPOINT`).
        ticker:
            El ticker consultado, usado solo para mensajes de error.
        params:
            Parámetros de consulta específicos del endpoint (ej.
            `{"symbol": ticker}`); la API key se agrega automáticamente
            como `"token"` (convención de autenticación de Finnhub).
        """
        url = f"{self._base_url}{path}"
        request_params = {**params, "token": self._api_key}

        try:
            response = requests.get(url, params=request_params, timeout=self._timeout)
        except requests.RequestException as exc:
            raise DataProviderError(
                f"No se pudo contactar a Finnhub para el ticker '{ticker}': {exc}"
            ) from exc

        if response.status_code in (401, 403):
            raise DataProviderError(
                "Finnhub rechazó la solicitud (API key inválida o sin "
                "permisos para este recurso)."
            )
        if response.status_code == 429:
            raise DataProviderError(
                "Finnhub respondió con un límite de tasa excedido (429)."
            )
        if response.status_code >= 400:
            raise DataProviderError(
                f"Finnhub respondió con un error ({response.status_code}) "
                f"para el ticker '{ticker}'."
            )

        try:
            return response.json()
        except ValueError as exc:
            raise DataProviderError(
                "Finnhub devolvió una respuesta que no se pudo "
                f"interpretar como JSON para el ticker '{ticker}'."
            ) from exc