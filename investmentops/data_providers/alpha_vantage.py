"""Cliente mínimo de Alpha Vantage — datos de earnings como fallback.

Alpha Vantage se usa COMPLEMENTARIAMENTE a FMP y yfinance:
- FMP es el proveedor principal para fundamentales
- yfinance es el proveedor principal para precios/históricos
- Alpha Vantage es fallback SOLO para earnings cuando FMP/yfinance fallan

Alcance limitado para minimizar llamadas API (plan gratuito):
- Earnings (EPS/Revenue historical con surprise)
- NO duplicar datos que ya están bien cubiertos por FMP/yfinance
- Solo usar cuando FMP/yfinance no tengan datos suficientes
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import os
import requests

from investmentops.data_providers.contracts import (
    DataProviderError,
    ProviderMetadata,
    RawProviderData,
)


class AlphaVantageEarningsProvider:
    """Cliente de Alpha Vantage para earnings como fallback de FMP/yfinance.
    
    SOLO implementa earnings (EPS/Revenue historical) como complemento.
    NO implementa fundamentales generales (cubiertos por FMP).
    NO implementa precios/históricos (cubiertos por yfinance).
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        config: dict[str, Any] | None = None,
        timeout: float = 10.0,
    ) -> None:
        """Crea el cliente, resolviendo credenciales desde argumentos o env var.
        
        Parameters
        ----------
        api_key:
            API key de Alpha Vantage. Si no se indica, se lee de la
            variable de entorno ALPHA_VANTAGE_API_KEY.
        timeout:
            Tiempo máximo (segundos) de espera por solicitud HTTP.
        """
        if api_key is None and config is not None:
            api_key = config.get("data_providers", {}).get("alpha_vantage", {}).get("api_key")
        if api_key is None:
            api_key = os.environ.get("ALPHA_VANTAGE_API_KEY")
        if api_key is None:
            from investmentops.config import load_config

            cfg = load_config()
            api_key = cfg.get("data_providers", {}).get("alpha_vantage", {}).get("api_key")
        
        if not api_key:
            raise DataProviderError(
                "Falta la API key de Alpha Vantage. Configúrala mediante "
                "la variable de entorno ALPHA_VANTAGE_API_KEY."
            )
        
        self._api_key = api_key
        self._base_url = "https://www.alphavantage.co/query"
        self._timeout = timeout

    def fetch_earnings(self, ticker: str) -> RawProviderData:
        """Obtiene earnings históricos de Alpha Vantage como fallback.
        
        Consulta el endpoint EARNINGS de Alpha Vantage que devuelve
        quarterlyEarnings con reportedEPS, estimatedEPS, surprise, etc.
        
        Parameters
        ----------
        ticker:
            Identificador de la empresa a consultar (ej. "AAPL").
            
        Returns
        -------
        RawProviderData
            Datos crudos con payload["quarterlyEarnings"] conteniendo
            earnings históricos.
            
        Raises
        ------
        DataProviderError
            Si el ticker está vacío, si Alpha Vantage no responde, o si la
            API key es inválida.
        """
        if not ticker or not ticker.strip():
            raise DataProviderError("El ticker no puede estar vacío.")
        
        ticker = ticker.strip().upper()
        
        params = {
            "function": "EARNINGS",
            "symbol": ticker,
            "apikey": self._api_key,
        }
        
        try:
            response = requests.get(
                self._base_url,
                params=params,
                timeout=self._timeout
            )
        except requests.RequestException as exc:
            raise DataProviderError(
                f"No se pudo contactar a Alpha Vantage para el ticker '{ticker}': {exc}"
            ) from exc
        
        if response.status_code >= 400:
            raise DataProviderError(
                f"Alpha Vantage respondió con un error ({response.status_code}) "
                f"para el ticker '{ticker}'."
            )
        
        try:
            data = response.json()
        except ValueError as exc:
            raise DataProviderError(
                f"Alpha Vantage devolvió una respuesta que no se pudo interpretar "
                f"como JSON para el ticker '{ticker}'."
            ) from exc
        
        # Verificar si hay earnings data
        if 'quarterlyEarnings' not in data or not data['quarterlyEarnings']:
            raise DataProviderError(
                f"Alpha Vantage no devolvió datos de earnings para el ticker '{ticker}'."
            )
        
        metadata = ProviderMetadata(
            source="alpha_vantage",
            queried_at=datetime.now(timezone.utc),
            reliability="media",  # Fallback source
        )
        
        return RawProviderData(
            ticker=ticker,
            payload={"quarterlyEarnings": data['quarterlyEarnings']},
            metadata=metadata,
        )

    def fetch(self, ticker: str) -> RawProviderData:
        """Obtiene fundamentales y cotización con el formato interno común.

        Alpha Vantage es el último recurso del flujo de fundamentales. Se
        consultan sus endpoints específicos y se traducen aquí al payload
        que consume la capa de normalización, manteniendo esa capa agnóstica
        respecto del proveedor.
        """
        if not ticker or not ticker.strip():
            raise DataProviderError("El ticker no puede estar vacío.")

        normalized_ticker = ticker.strip().upper()

        def request(function: str) -> dict[str, Any]:
            try:
                response = requests.get(
                    self._base_url,
                    params={
                        "function": function,
                        "symbol": normalized_ticker,
                        "apikey": self._api_key,
                    },
                    timeout=self._timeout,
                )
                response.raise_for_status()
                data = response.json()
            except requests.RequestException as exc:
                raise DataProviderError(
                    f"No se pudo contactar a Alpha Vantage para el ticker "
                    f"'{normalized_ticker}': {exc}"
                ) from exc
            except ValueError as exc:
                raise DataProviderError(
                    f"Alpha Vantage devolvió JSON inválido para el ticker "
                    f"'{normalized_ticker}'."
                ) from exc

            if not isinstance(data, dict) or "Note" in data or "Information" in data:
                detail = data.get("Note", data.get("Information", "sin datos"))
                raise DataProviderError(
                    f"Alpha Vantage no devolvió datos utilizables para "
                    f"'{normalized_ticker}': {detail}"
                )
            return data

        income_data = request("INCOME_STATEMENT")
        balance_data = request("BALANCE_SHEET")
        overview_data = request("OVERVIEW")
        quote_data = request("GLOBAL_QUOTE")
        income = (income_data.get("annualReports") or income_data.get("quarterlyReports") or [])[:1]
        balance = (balance_data.get("annualReports") or balance_data.get("quarterlyReports") or [])[:1]
        quote = quote_data.get("Global Quote") or {}
        if not income or not balance or not quote or not overview_data:
            raise DataProviderError(
                f"Alpha Vantage no devolvió datos fundamentales completos para "
                f"'{normalized_ticker}'."
            )

        metadata = ProviderMetadata(
            source="alpha_vantage",
            queried_at=datetime.now(timezone.utc),
            reliability="baja",
        )
        return RawProviderData(
            ticker=normalized_ticker,
            payload={
                "income_statement": [
                    {
                        "date": income[0].get("fiscalDateEnding"),
                        "revenue": income[0].get("totalRevenue"),
                        "netIncome": income[0].get("netIncome"),
                    }
                ],
                "balance_sheet_statement": [
                    {
                        "date": balance[0].get("fiscalDateEnding"),
                        "totalDebt": balance[0].get("totalLiabilities"),
                    }
                ],
                "quote": [
                    {
                        "price": quote.get("05. price"),
                        "marketCap": overview_data.get("MarketCapitalization"),
                        "timestamp": int(datetime.now(timezone.utc).timestamp()),
                    }
                ],
            },
            metadata=metadata,
        )

    def fetch_analyst_ratings(self, ticker: str) -> RawProviderData:
        """Obtiene analyst ratings de Alpha Vantage como complemento.
        
        Consulta el endpoint OVERVIEW de Alpha Vantage que incluye
        AnalystTargetPrice, AnalystRatingStrongBuy, etc.
        
        Parameters
        ----------
        ticker:
            Identificador de la empresa a consultar (ej. "AAPL").
            
        Returns
        -------
        RawProviderData
            Datos crudos con payload conteniendo analyst ratings.
            
        Raises
        ------
        DataProviderError
            Si el ticker está vacío, si Alpha Vantage no responde, o si la
            API key es inválida.
        """
        if not ticker or not ticker.strip():
            raise DataProviderError("El ticker no puede estar vacío.")
        
        ticker = ticker.strip().upper()
        
        params = {
            "function": "OVERVIEW",
            "symbol": ticker,
            "apikey": self._api_key,
        }
        
        try:
            response = requests.get(
                self._base_url,
                params=params,
                timeout=self._timeout
            )
        except requests.RequestException as exc:
            raise DataProviderError(
                f"No se pudo contactar a Alpha Vantage para el ticker '{ticker}': {exc}"
            ) from exc
        
        if response.status_code >= 400:
            raise DataProviderError(
                f"Alpha Vantage respondió con un error ({response.status_code}) "
                f"para el ticker '{ticker}'."
            )
        
        try:
            data = response.json()
        except ValueError as exc:
            raise DataProviderError(
                f"Alpha Vantage devolvió una respuesta que no se pudo interpretar "
                f"como JSON para el ticker '{ticker}'."
            ) from exc
        
        # Alpha Vantage retorna {"Note": "Thank you for using Alpha Vantage..."} cuando hay rate limit
        if 'Note' in data or 'Information' in data:
            raise DataProviderError(
                f"Alpha Vantage rate limit alcanzado o mensaje informativo: {data.get('Note', data.get('Information', 'N/A'))}"
            )
        
        # Verificar si hay datos
        if not data or 'Symbol' not in data:
            raise DataProviderError(
                f"Alpha Vantage no devolvió datos para el ticker '{ticker}'."
            )
        
        # Retornar todos los datos de overview para tener más contexto
        metadata = ProviderMetadata(
            source="alpha_vantage",
            queried_at=datetime.now(timezone.utc),
            reliability="media",  # Complemento
        )
        
        return RawProviderData(
            ticker=ticker,
            payload=data,  # Retornar todos los datos para mayor flexibilidad
            metadata=metadata,
        )