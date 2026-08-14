from __future__ import annotations

import gzip
import io
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any
import urllib.request

USER_AGENT = "andresdario.2001@gmail.com"


def _download_sec_json(url: str) -> Any:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/json;q=0.9, */*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = response.read()
    if payload.startswith(b"\x1f\x8b"):
        payload = gzip.decompress(payload)
    return json.loads(payload.decode("utf-8"))


def _ticker_map_from_sec() -> dict[str, int]:
    """Carga el mapeo de ticker a CIK desde SEC.

    Prima el archivo JSON oficial de SEC y usa fallback local si no está disponible.
    """
    url = "https://www.sec.gov/files/company_tickers.json"
    try:
        payload = _download_sec_json(url)
        if isinstance(payload, dict):
            mapping: dict[str, int] = {}
            for item in payload.values():
                if not isinstance(item, dict):
                    continue
                ticker = str(item.get("ticker") or "").strip().upper()
                cik = item.get("cik_str")
                if ticker and cik is not None:
                    try:
                        mapping[ticker] = int(cik)
                    except (TypeError, ValueError):
                        continue
            if mapping:
                return mapping
    except Exception:
        pass

    local_path = Path(__file__).resolve().parent.parent / "sec_tickers.txt"
    if local_path.exists():
        mapping: dict[str, int] = {}
        for line in local_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            text = line.strip()
            if not text or text.startswith("#"):
                continue
            parts = text.split()
            if len(parts) >= 2:
                ticker = parts[0].strip().upper()
                try:
                    mapping[ticker] = int(parts[1])
                except ValueError:
                    continue
        if mapping:
            return mapping

    return {}


def resolve_ticker_cik(ticker: str) -> int | None:
    """Resuelve el CIK de un ticker usando SEC EDGAR cuando está disponible."""
    symbol = str(ticker or "").strip().upper()
    if not symbol:
        return None
    map_by_ticker = _ticker_map_from_sec()
    return map_by_ticker.get(symbol)


def recent_sec_filing_date(ticker: str) -> date | None:
    """Devuelve la fecha del filing más reciente disponible para un ticker."""
    symbol = str(ticker or "").strip().upper()
    if not symbol:
        return None

    cik = resolve_ticker_cik(symbol)
    if cik is None:
        return None

    cik_text = f"{cik:010d}"
    url = f"https://data.sec.gov/submissions/CIK{cik_text}.json"
    try:
        payload = _download_sec_json(url)
    except Exception:
        return None

    recent = payload.get("filings", {}).get("recent", {}) if isinstance(payload, dict) else {}
    dates = recent.get("filing_date") or []
    if not dates:
        return None
    for item in reversed(dates):
        if not item:
            continue
        try:
            return datetime.strptime(str(item), "%Y-%m-%d").date()
        except ValueError:
            continue
    return None


def sec_filing_priority_score(ticker: str, *, reference_date: date | None = None) -> tuple[int, float | None]:
    """Calcula una prioridad útil para ranking por cercanía de reportes.

    Devuelve: (dias_hasta_filing, filing_date_o_none) con `days` como número de días hasta el siguiente filing más reciente.
    """
    symbol = str(ticker or "").strip().upper()
    if not symbol:
        return (9999, None)

    filing_date = recent_sec_filing_date(symbol)
    if filing_date is None:
        return (9999, None)
    ref = reference_date or datetime.utcnow().date()
    days = max(0, (filing_date - ref).days)
    return (days, filing_date)
