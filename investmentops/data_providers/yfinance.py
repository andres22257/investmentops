"""Proveedor de datos fundamentales basado en yfinance."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

import pandas as pd
import yfinance as yf

from investmentops.data_providers.contracts import DataProviderError, ProviderMetadata, RawProviderData


def _describe_yfinance_failure(ticker: str, exc: Exception) -> str:
    """Traduce un fallo de yfinance a un mensaje accionable en español.

    yfinance no expone excepciones propias para los fallos de red: deja
    escapar las de `curl_cffi`/`requests`, cuyo texto es críptico para
    quien usa la CLI (ej. ``curl: (60) SSL certificate ... self signed
    certificate in certificate chain``). Ese caso concreto es habitual en
    redes corporativas que interceptan TLS y **no** es un problema del
    ticker ni de los datos, así que merece una explicación distinta a la
    de un fallo genérico.

    Se conserva siempre el texto original del error: el objetivo es
    agregar contexto accionable, no ocultar el diagnóstico real.
    """
    detail = str(exc)
    lowered = detail.lower()

    if "certificate" in lowered or "ssl" in lowered:
        return (
            f"No se pudo consultar yfinance para '{ticker}': la conexión TLS "
            f"con Yahoo Finance fue rechazada por verificación de "
            f"certificado ({detail}). Suele ocurrir en redes corporativas "
            "que interceptan TLS: exporta el certificado raíz de tu "
            "organización y apunta las variables de entorno "
            "CURL_CA_BUNDLE, REQUESTS_CA_BUNDLE y SSL_CERT_FILE a ese "
            "archivo .pem (ver CONFIGURATION.md)."
        )

    return f"No se pudo consultar yfinance para '{ticker}': {detail}"


def _resolve_quote_timestamp(info: dict[str, Any]) -> int:
    """Devuelve el momento al que corresponde la cotización, en epoch UTC.

    Yahoo entrega en `regularMarketTime` la marca de tiempo real del
    último precio. Usar en su lugar la hora actual haría creer que el
    precio es de este instante cuando puede ser el cierre de la sesión
    anterior (o de hace días, en mercados poco líquidos), lo que distorsiona
    cualquier métrica que dependa del precio. Se prefiere siempre el dato
    del proveedor y solo se cae a la hora actual si Yahoo no lo entrega.
    """
    for key in ("regularMarketTime", "postMarketTime", "preMarketTime"):
        raw = info.get(key)
        if isinstance(raw, bool) or raw is None:
            continue
        if isinstance(raw, datetime):
            moment = raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
            return int(moment.timestamp())
        if isinstance(raw, (int, float)) and raw > 0:
            return int(raw)

    return int(datetime.now(timezone.utc).timestamp())


def _normalize_key(key: str) -> str:
    return str(key).strip().lower().replace(" ", "").replace("_", "")


def _select_value(mapping: dict[str, Any], aliases: tuple[str, ...]) -> Any:
    if not isinstance(mapping, dict):
        return None

    normalized_mapping = {_normalize_key(key): value for key, value in mapping.items()}
    for alias in aliases:
        normalized_alias = _normalize_key(alias)
        if normalized_alias in normalized_mapping:
            return normalized_mapping[normalized_alias]

    return None


def _format_date_value(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime().date().isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return datetime.fromisoformat(text).date().isoformat()
        except ValueError:
            return text
    return str(value)


def _normalize_index_label(label: Any) -> str:
    if label is None:
        return ""
    return str(label).strip().lower().replace(" ", "")


def _pick_value_from_frame(frame: pd.DataFrame, *, aliases: tuple[str, ...], period_label: Any) -> Any:
    for index_label in frame.index:
        normalized_index = _normalize_index_label(index_label)
        for alias in aliases:
            if _normalize_index_label(alias) == normalized_index:
                return frame.loc[index_label, period_label]
    return None


def _coerce_records(value: Any) -> list[dict[str, Any]]:
    if value is None:
        return []
    if isinstance(value, pd.DataFrame):
        frame = value.copy()
        if frame.empty:
            return []

        normalized_columns = {_normalize_key(column) for column in frame.columns}
        if any(alias in normalized_columns for alias in ("date", "period", "periodend", "reportdate")):
            records: list[dict[str, Any]] = []
            for row in frame.to_dict(orient="records"):
                clean_row: dict[str, Any] = {}
                for key, item in row.items():
                    if key is None:
                        continue
                    if isinstance(item, pd.Timestamp):
                        clean_row[str(key)] = item.to_pydatetime().date().isoformat()
                    elif isinstance(item, datetime):
                        clean_row[str(key)] = item.date().isoformat()
                    elif isinstance(item, date):
                        clean_row[str(key)] = item.isoformat()
                    else:
                        clean_row[str(key)] = item
                if "date" in clean_row and isinstance(clean_row["date"], str):
                    clean_row["date"] = _format_date_value(clean_row["date"])
                records.append(clean_row)
            return records

        records: list[dict[str, Any]] = []
        if frame.columns is not None and len(frame.columns) > 0:
            for period_label in frame.columns:
                period_entry: dict[str, Any] = {"date": _format_date_value(period_label)}
                period_entry["totalRevenue"] = None
                period_entry["netIncome"] = None
                period_entry["totalDebt"] = None
                period_entry["debt"] = None
                period_entry["revenue"] = None
                period_entry["freeCashFlow"] = None
                records.append(period_entry)
            return records

        return []
    if isinstance(value, pd.Series):
        return [value.to_dict()]
    if isinstance(value, (list, tuple)):
        return [_coerce_records(item)[0] if isinstance(item, (list, tuple)) else item for item in value]
    if isinstance(value, dict):
        return [value]
    return []


def _normalize_statement_rows(rows: Any, *, kind: str, fallback_values: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    normalized_rows: list[dict[str, Any]] = []
    fallback = fallback_values or {}

    if isinstance(rows, pd.DataFrame):
        frame = rows.copy()
        if frame.empty:
            return []

        normalized_columns = {_normalize_key(column) for column in frame.columns}
        if any(alias in normalized_columns for alias in ("date", "period", "periodend", "reportdate")):
            for entry in _coerce_records(frame):
                if not isinstance(entry, dict):
                    continue
                normalized_entry: dict[str, Any] = {}
                date_value = _select_value(entry, ("date", "period", "period_end", "reportDate", "Date"))
                if date_value is not None:
                    normalized_entry["date"] = _format_date_value(date_value)
                if kind == "income":
                    revenue = _select_value(entry, ("revenue", "totalRevenue", "Revenue", "total_revenue"))
                    net_income = _select_value(entry, ("netIncome", "NetIncome", "net_income", "Net Income"))
                    normalized_entry["revenue"] = revenue if revenue is not None else fallback.get("revenue", 0.0)
                    normalized_entry["totalRevenue"] = normalized_entry["revenue"]
                    normalized_entry["netIncome"] = net_income if net_income is not None else fallback.get("net_income", 0.0)
                elif kind == "balance":
                    debt = _select_value(entry, ("totalDebt", "debt", "TotalDebt", "Total Debt", "longTermDebt"))
                    normalized_entry["totalDebt"] = debt if debt is not None else fallback.get("debt", 0.0)
                    normalized_entry["debt"] = normalized_entry["totalDebt"]
                elif kind == "cashflow":
                    free_cash_flow = _select_value(entry, ("freeCashFlow", "freecashflow", "Free Cash Flow"))
                    if free_cash_flow is not None:
                        normalized_entry["freeCashFlow"] = free_cash_flow

                normalized_rows.append(normalized_entry)
            return normalized_rows

        for period_label in frame.columns:
            normalized_entry: dict[str, Any] = {"date": _format_date_value(period_label)}
            if kind == "income":
                revenue = _pick_value_from_frame(frame, aliases=("totalrevenue", "revenue", "total revenue"), period_label=period_label)
                net_income = _pick_value_from_frame(frame, aliases=("netincome", "net income"), period_label=period_label)
                normalized_entry["revenue"] = revenue if revenue is not None else fallback.get("revenue", 0.0)
                normalized_entry["totalRevenue"] = normalized_entry["revenue"]
                normalized_entry["netIncome"] = net_income if net_income is not None else fallback.get("net_income", 0.0)
            elif kind == "balance":
                debt = _pick_value_from_frame(frame, aliases=("totaldebt", "debt", "total debt", "longtermdebt"), period_label=period_label)
                normalized_entry["totalDebt"] = debt if debt is not None else fallback.get("debt", 0.0)
                normalized_entry["debt"] = normalized_entry["totalDebt"]
            elif kind == "cashflow":
                free_cash_flow = _pick_value_from_frame(frame, aliases=("freecashflow", "free cash flow"), period_label=period_label)
                if free_cash_flow is not None:
                    normalized_entry["freeCashFlow"] = free_cash_flow

            normalized_rows.append(normalized_entry)
        return normalized_rows

    for entry in _coerce_records(rows):
        if not isinstance(entry, dict):
            continue

        normalized_entry: dict[str, Any] = {}
        date_value = _select_value(entry, ("date", "period", "period_end", "reportDate", "Date"))
        if date_value is not None:
            normalized_entry["date"] = _format_date_value(date_value)

        if kind == "income":
            revenue = _select_value(entry, ("revenue", "totalRevenue", "Revenue", "total_revenue"))
            net_income = _select_value(entry, ("netIncome", "NetIncome", "net_income", "Net Income"))
            normalized_entry["revenue"] = revenue if revenue is not None else fallback.get("revenue", 0.0)
            normalized_entry["totalRevenue"] = normalized_entry["revenue"]
            normalized_entry["netIncome"] = net_income if net_income is not None else fallback.get("net_income", 0.0)
        elif kind == "balance":
            debt = _select_value(entry, ("totalDebt", "debt", "TotalDebt", "Total Debt", "longTermDebt"))
            normalized_entry["totalDebt"] = debt if debt is not None else fallback.get("debt", 0.0)
            normalized_entry["debt"] = normalized_entry["totalDebt"]
        elif kind == "cashflow":
            free_cash_flow = _select_value(entry, ("freeCashFlow", "freecashflow", "Free Cash Flow"))
            if free_cash_flow is not None:
                normalized_entry["freeCashFlow"] = free_cash_flow

        normalized_rows.append(normalized_entry)

    return normalized_rows


def _normalize_info_payload(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, pd.Series):
        return value.to_dict()
    if isinstance(value, pd.DataFrame):
        if value.shape[0] == 1:
            return value.iloc[0].to_dict()
        return {}
    if isinstance(value, dict):
        return value
    return {}


def _safe_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None
    if isinstance(value, pd.Series):
        if len(value) == 0:
            return None
        return _safe_float(value.iloc[0])
    if isinstance(value, pd.DataFrame):
        if value.shape[0] == 0:
            return None
        return _safe_float(value.iloc[0, 0])
    return None


def _extract_quote_fallbacks(asset: Any, info: dict[str, Any]) -> dict[str, Any]:
    fallback: dict[str, Any] = {}

    fast_info = getattr(asset, "fast_info", None)
    if fast_info is not None:
        if info.get("currency") is None and getattr(fast_info, "currency", None) is not None:
            fallback["currency"] = getattr(fast_info, "currency")
        if info.get("marketCap") is None:
            fallback["marketCap"] = _safe_float(getattr(fast_info, "marketCap", None))
        if info.get("currentPrice") is None and getattr(fast_info, "lastPrice", None) is not None:
            fallback["currentPrice"] = _safe_float(getattr(fast_info, "lastPrice"))
        if info.get("price") is None and getattr(fast_info, "lastPrice", None) is not None:
            fallback["price"] = _safe_float(getattr(fast_info, "lastPrice"))

    history_metadata = getattr(asset, "history_metadata", None)
    if isinstance(history_metadata, dict):
        if info.get("currency") is None and history_metadata.get("currency") is not None:
            fallback["currency"] = history_metadata.get("currency")
        if info.get("marketCap") is None and history_metadata.get("marketCap") is not None:
            fallback["marketCap"] = _safe_float(history_metadata.get("marketCap"))
        if info.get("currentPrice") is None and history_metadata.get("regularMarketPrice") is not None:
            fallback["currentPrice"] = _safe_float(history_metadata.get("regularMarketPrice"))
        if info.get("price") is None and history_metadata.get("regularMarketPrice") is not None:
            fallback["price"] = _safe_float(history_metadata.get("regularMarketPrice"))

    return fallback


def _convert_amount_to_quote_currency(amount: float | None, *, quote_currency: str | None, statement_currency: str | None) -> float | None:
    if amount is None:
        return None
    if not quote_currency or not statement_currency:
        return float(amount)
    if str(quote_currency).upper() == str(statement_currency).upper():
        return float(amount)

    try:
        fx_ticker = f"{quote_currency.upper()}{statement_currency.upper()}=X"
        fx_data = yf.Ticker(fx_ticker).history(period="1d")
    except Exception:
        return float(amount)

    if fx_data is None or fx_data.empty:
        return float(amount)

    close_price = fx_data["Close"].iloc[-1]
    if close_price is None:
        return float(amount)

    return float(amount) / float(close_price)


class YahooFinanceFundamentalsProvider:
    """Implementación mínima de DataProvider usando yfinance."""

    def __init__(self, *, config: dict[str, Any] | None = None, timeout: float = 10.0) -> None:
        self._timeout = timeout
        self._config = config or {}

    def fetch(self, ticker: str) -> RawProviderData:
        if not ticker or not ticker.strip():
            raise DataProviderError("El ticker no puede estar vacío.")

        normalized_ticker = ticker.strip().upper()
        try:
            asset = yf.Ticker(normalized_ticker)
            if self._timeout is not None:
                try:
                    asset = yf.Ticker(normalized_ticker, timeout=self._timeout)
                except TypeError:
                    asset = yf.Ticker(normalized_ticker)
            info = _normalize_info_payload(getattr(asset, "info", None))
            balance_sheet = getattr(asset, "balance_sheet", None)
            cashflow = getattr(asset, "cashflow", None)
            income_stmt = getattr(asset, "income_stmt", None)
        except Exception as exc:  # pragma: no cover - defensivo
            raise DataProviderError(_describe_yfinance_failure(ticker, exc)) from exc

        quote_fallbacks = _extract_quote_fallbacks(asset, info)
        quote_currency = info.get("currency") or info.get("financialCurrency") or quote_fallbacks.get("currency")
        statement_currency = info.get("financialCurrency") or info.get("currency") or quote_fallbacks.get("currency")
        fallback_values = {
            "revenue": _safe_float(info.get("totalRevenue")) or 0.0,
            "net_income": _safe_float(info.get("netIncome")) or 0.0,
            "debt": _safe_float(info.get("totalDebt")) or 0.0,
        }
        quote_payload = {
            "symbol": info.get("symbol") or normalized_ticker,
            "currency": quote_currency,
            "price": _safe_float(info.get("currentPrice")) if info.get("currentPrice") is not None else _safe_float(quote_fallbacks.get("currentPrice")),
            "marketCap": _safe_float(info.get("marketCap")) if info.get("marketCap") is not None else _safe_float(quote_fallbacks.get("marketCap")),
            "timestamp": _resolve_quote_timestamp(info),
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "recommendationKey": info.get("recommendationKey"),
            "targetMeanPrice": _safe_float(info.get("targetMeanPrice")),
            "beta": _safe_float(info.get("beta")),
            "dividendYield": _safe_float(info.get("dividendYield")),
            "earningsQuarterlyGrowth": _safe_float(info.get("earningsQuarterlyGrowth")),
            "fullTimeEmployees": _safe_float(info.get("fullTimeEmployees")),
            "website": info.get("website"),
            "longBusinessSummary": info.get("longBusinessSummary"),
        }
        if statement_currency is not None and quote_currency is not None and statement_currency != quote_currency:
            quote_payload["financialCurrency"] = statement_currency
        income_rows = _normalize_statement_rows(
            income_stmt,
            kind="income",
            fallback_values={"revenue": fallback_values["revenue"], "net_income": fallback_values["net_income"]},
        )
        balance_rows = _normalize_statement_rows(
            balance_sheet,
            kind="balance",
            fallback_values={"debt": fallback_values["debt"]},
        )

        for row in income_rows:
            if "revenue" in row:
                converted = _convert_amount_to_quote_currency(
                    row.get("revenue"), quote_currency=quote_currency, statement_currency=statement_currency
                )
                row["revenue"] = converted if converted is not None else row.get("revenue")
                row["totalRevenue"] = row["revenue"]
            if "netIncome" in row:
                converted = _convert_amount_to_quote_currency(
                    row.get("netIncome"), quote_currency=quote_currency, statement_currency=statement_currency
                )
                row["netIncome"] = converted if converted is not None else row.get("netIncome")

        for row in balance_rows:
            if "totalDebt" in row:
                converted = _convert_amount_to_quote_currency(
                    row.get("totalDebt"), quote_currency=quote_currency, statement_currency=statement_currency
                )
                row["totalDebt"] = converted if converted is not None else row.get("totalDebt")
                row["debt"] = row["totalDebt"]

        payload = {
            "quote": quote_payload,
            "balance_sheet_statement": balance_rows,
            "cashflow_statement": _normalize_statement_rows(cashflow, kind="cashflow"),
            "income_statement": income_rows,
            "metadata": {
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "recommendationKey": info.get("recommendationKey"),
                "currency": quote_payload["currency"],
                "marketCap": quote_payload["marketCap"],
                "targetMeanPrice": quote_payload["targetMeanPrice"],
                "beta": quote_payload["beta"],
                "dividendYield": quote_payload["dividendYield"],
                "earningsQuarterlyGrowth": quote_payload["earningsQuarterlyGrowth"],
            },
        }

        metadata = ProviderMetadata(
            source="yfinance",
            queried_at=datetime.now(timezone.utc),
            reliability="media",
        )
        return RawProviderData(ticker=normalized_ticker, payload=payload, metadata=metadata)

    def fetch_historical(
        self,
        ticker: str,
        *,
        period: str = "annual",
        limit: int = 5,
    ) -> RawProviderData:
        if not ticker or not ticker.strip():
            raise DataProviderError("El ticker no puede estar vacío.")

        normalized_ticker = ticker.strip().upper()
        try:
            asset = yf.Ticker(normalized_ticker)
            if self._timeout is not None:
                try:
                    asset = yf.Ticker(normalized_ticker, timeout=self._timeout)
                except TypeError:
                    asset = yf.Ticker(normalized_ticker)
            info = _normalize_info_payload(getattr(asset, "info", None))
            balance_sheet = getattr(asset, "balance_sheet", None)
            income_stmt = getattr(asset, "income_stmt", None)
        except Exception as exc:  # pragma: no cover - defensivo
            raise DataProviderError(_describe_yfinance_failure(ticker, exc)) from exc

        quote_fallbacks = _extract_quote_fallbacks(asset, info)
        quote_currency = info.get("currency") or info.get("financialCurrency") or quote_fallbacks.get("currency")
        statement_currency = info.get("financialCurrency") or info.get("currency") or quote_fallbacks.get("currency")

        income_rows = _normalize_statement_rows(
            income_stmt,
            kind="income",
            fallback_values={"revenue": info.get("totalRevenue", 0.0), "net_income": info.get("netIncome", 0.0)},
        )
        balance_rows = _normalize_statement_rows(
            balance_sheet,
            kind="balance",
            fallback_values={"debt": info.get("totalDebt", 0.0)},
        )
        if not income_rows:
            raise DataProviderError(
                f"El ticker '{normalized_ticker}' no existe o yfinance no devolvió datos históricos para él."
            )

        if limit > 0:
            income_rows = income_rows[:limit]
            balance_rows = balance_rows[:limit]

        for row in income_rows:
            if "revenue" in row:
                converted = _convert_amount_to_quote_currency(
                    row.get("revenue"), quote_currency=quote_currency, statement_currency=statement_currency
                )
                row["revenue"] = converted if converted is not None else row.get("revenue")
                row["totalRevenue"] = row["revenue"]
            if "netIncome" in row:
                converted = _convert_amount_to_quote_currency(
                    row.get("netIncome"), quote_currency=quote_currency, statement_currency=statement_currency
                )
                row["netIncome"] = converted if converted is not None else row.get("netIncome")

        for row in balance_rows:
            if "totalDebt" in row:
                converted = _convert_amount_to_quote_currency(
                    row.get("totalDebt"), quote_currency=quote_currency, statement_currency=statement_currency
                )
                row["totalDebt"] = converted if converted is not None else row.get("totalDebt")
                row["debt"] = row["totalDebt"]

        payload = {
            "income_statement": income_rows,
            "balance_sheet_statement": balance_rows,
            "currency": quote_currency,
            "financialCurrency": statement_currency,
        }
        metadata = ProviderMetadata(
            source="yfinance",
            queried_at=datetime.now(timezone.utc),
            reliability="media",
        )
        return RawProviderData(ticker=normalized_ticker, payload=payload, metadata=metadata)
