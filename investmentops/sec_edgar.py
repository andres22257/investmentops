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
    # `filings.recent` viene en orden cronológico inverso (índice 0 = filing
    # más reciente); iterar en orden directo devuelve el más reciente.
    for item in dates:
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


def fetch_filings_metadata(ticker: str, *, limit: int = 5) -> list[dict]:
    """Devuelve una lista ordenada de metadata de filings recientes para `ticker`.

    Cada entrada es un dict con claves: `form`, `accession_number`,
    `filing_date`, `primary_document`, `filing_href`.

    Esta función usa el JSON de submissions de la SEC (`CIK#########.json`) y
    construye una URL de visualización tentativa para el filing. No intenta
    parsear el contenido del filing (eso queda para `download_filing_text`).
    """
    symbol = str(ticker or "").strip().upper()
    if not symbol:
        return []

    cik = resolve_ticker_cik(symbol)
    if cik is None:
        return []

    cik_text = f"{cik:010d}"
    url = f"https://data.sec.gov/submissions/CIK{cik_text}.json"
    try:
        payload = _download_sec_json(url)
    except Exception:
        return []

    recent = payload.get("filings", {}).get("recent", {}) if isinstance(payload, dict) else {}
    forms = recent.get("form") or []
    accession_numbers = recent.get("accessionNumber") or []
    primary_documents = recent.get("primaryDocument") or []
    filing_dates = recent.get("filingDate") or []

    entries: list[dict] = []
    count = min(limit, len(forms) or 0)
    # Fallback: if forms list is empty but accessionNumbers exists, iterate over that
    if count == 0 and accession_numbers:
        count = min(limit, len(accession_numbers))

    for i in range(count):
        form = forms[i] if i < len(forms) else None
        acc = accession_numbers[i] if i < len(accession_numbers) else None
        prim = primary_documents[i] if i < len(primary_documents) else None
        fdate = filing_dates[i] if i < len(filing_dates) else None

        filing_href = None
        if acc:
            # Build a best-effort URL to the filing page / ix viewer
            acc_nodash = str(acc).replace("-", "")
            if prim:
                filing_href = f"https://www.sec.gov/ix?doc=/Archives/edgar/data/{cik}/{acc_nodash}/{prim}"
            else:
                filing_href = f"https://www.sec.gov/ix?doc=/Archives/edgar/data/{cik}/{acc_nodash}/"

        entries.append(
            {
                "form": form,
                "accession_number": acc,
                "filing_date": fdate,
                "primary_document": prim,
                "filing_href": filing_href,
            }
        )

    return entries


def download_filing_text(filing_href: str, timeout: int = 20) -> str | None:
    """Descarga el contenido textual de un filing a partir de `filing_href`.

    Devuelve `None` ante cualquier fallo de red o decodificación.
    """
    if not filing_href:
        return None
    request = urllib.request.Request(
        filing_href,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read()
        if payload.startswith(b"\x1f\x8b"):
            try:
                payload = gzip.decompress(payload)
            except Exception:
                pass
        try:
            return payload.decode("utf-8", errors="replace")
        except Exception:
            return None
    except Exception:
        return None


def analyze_filings_for_insights(ticker: str, *, limit: int = 1) -> list[dict]:
    """Fetch filings metadata + short analysis heurístico para señales útiles.

    Returns a list of dicts with keys: form, accession_number, filing_date,
    filing_href, mdna_excerpt, risk_factors_excerpt, guidance_change ('up'|'down'|None),
    material_8k (bool), text_hash.
    """
    results: list[dict] = []
    metas = fetch_filings_metadata(ticker, limit=limit)
    if not metas:
        return results

    import hashlib

    for m in metas:
        href = m.get("filing_href")
        text = None
        if href:
            text = download_filing_text(href)
        mdna_excerpt = None
        risk_excerpt = None
        guidance_change = None
        material_8k = False
        text_hash = None

        if text:
            # compute hash for provenance/dedup
            text_hash = hashlib.sha1(text.encode('utf-8', errors='ignore')).hexdigest()

            lower = text.lower()

            # simple heading-based extraction heuristics
            def _extract_after(headings: list[str], max_chars: int = 600) -> str | None:
                for h in headings:
                    idx = lower.find(h.lower())
                    if idx != -1:
                        start = idx + len(h)
                        snippet = text[start:start + max_chars].strip()
                        # Trim to nearest sentence end
                        if '.' in snippet:
                            snippet = snippet.split('.')[:3]
                            snippet = '.'.join(snippet).strip() + '.'
                        return snippet
                return None

            mdna_headings = ["management's discussion", "management discussion", "management's discussion and analysis", "management discussion and analysis", "item 2."]
            risk_headings = ["risk factors", "item 1a.", "item 1a", "risks that" ]

            mdna_excerpt = _extract_after(mdna_headings)
            risk_excerpt = _extract_after(risk_headings)

            # guidance change detection: keywords near "guidance" or "outlook"
            if "guidance" in lower or "outlook" in lower:
                # look for indications of raise/lower/update
                if any(k in lower for k in ("raise guidance", "increased guidance", "raises guidance", "upward guidance", "raising guidance", "revised upward", "increase guidance")):
                    guidance_change = "up"
                elif any(k in lower for k in ("lower guidance", "reduced guidance", "reduces guidance", "downward guidance", "revising guidance downward", "cut guidance")):
                    guidance_change = "down"
                else:
                    # fuzzy: look for 'guidance' within 100 chars of 'increase'/'decrease' words
                    pos = lower.find("guidance")
                    if pos != -1:
                        window = lower[max(0, pos - 100): pos + 100]
                        if any(w in window for w in ("increase", "raised", "upward", "raise")):
                            guidance_change = "up"
                        elif any(w in window for w in ("lower", "reduc", "cut", "down")):
                            guidance_change = "down"

            # material 8-K: form or presence of '8-k' patterns
            form = (m.get("form") or "").lower()
            if form.startswith("8-k") or "8-k" in lower or "item 1.01" in lower or "item 2.02" in lower:
                material_8k = True

        results.append(
            {
                "form": m.get("form"),
                "accession_number": m.get("accession_number"),
                "filing_date": m.get("filing_date"),
                "filing_href": href,
                "mdna_excerpt": mdna_excerpt,
                "risk_factors_excerpt": risk_excerpt,
                "guidance_change": guidance_change,
                "material_8k": material_8k,
                "text_hash": text_hash,
            }
        )

    return results
    
