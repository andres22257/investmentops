from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Sequence

import pandas as pd
import requests
import yfinance as yf

from investmentops.ai_providers.factory import build_ai_provider
from investmentops.ai_providers.selection import resolve_agent_provider
from investmentops.analysis_engines.prompts import load_prompt
from investmentops.config import load_config
from investmentops.core.orchestrator import fetch_and_normalize_news, investigate_and_generate_reports
from investmentops.screening import passes_min_price
from investmentops.data_layer.news import News
from investmentops.earnings_screener import _calculate_bollinger_bands, _calculate_ema, _calculate_rsi, _calculate_rvol


def _dedupe_key(title: str, summary: str) -> str:
    text = f"{title or ''} {summary or ''}".lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def _parse_news_tickers(raw_ticker: str) -> list[str]:
    """Normaliza una entrada tipo 'NVDA, MSFT, AAPL' en varios tickers."""
    if raw_ticker is None:
        return []

    tokens = re.split(r"[\s,;|]+", str(raw_ticker).strip())
    tickers = [token.strip().upper() for token in tokens if token and token.strip()]
    return list(dict.fromkeys(tickers))


def _as_utc(value: datetime) -> datetime:
    """Normaliza fechas naive y aware a UTC para comparaciones seguras."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _merge_news_across_tickers(
    tickers: Sequence[str],
    *,
    config: dict[str, Any] | None = None,
    limit: int = 50,
    ticker_by_url: dict[str, str] | None = None,
) -> list[News]:
    """Une noticias de varios tickers con deduplicación por URL."""
    merged: list[News] = []
    seen_urls: set[str] = set()

    for ticker in tickers:
        if not ticker:
            continue
        try:
            items = fetch_and_normalize_news(ticker, config=config)
        except Exception:
            continue

        for item in items:
            url = str(item.url or "").strip()
            if ticker_by_url is not None:
                mapping_key = url or f"{item.title}|{_as_utc(item.published_at).isoformat()}"
                ticker_by_url.setdefault(mapping_key, ticker)
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            merged.append(item)

    merged.sort(
        key=lambda item: _as_utc(item.published_at),
        reverse=True,
    )
    return merged[:limit]


def _resolve_news_universe(limit: int, config: dict[str, Any] | None = None) -> list[str]:
    """Obtiene un universo pequeño y líquido para escaneo event-driven."""
    try:
        from investmentops.earnings_screener import resolve_default_earnings_universe

        candidates = resolve_default_earnings_universe()
    except Exception:
        candidates = []
    return list(dict.fromkeys(str(ticker).strip().upper() for ticker in candidates if ticker))[:limit]


def _parse_market_news_date(value: Any) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y%m%dT%H%M%S"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


_MATERIAL_NEWS_PATTERNS: dict[str, tuple[str, ...]] = {
    "earnings": (
        "earnings", "quarterly results", "financial results", "results call", "eps",
        "revenue", "profit", "loss", "net income", "quarter", "trimestral",
        "resultados trimestrales", "resultados financieros", "resultados", "beneficio",
        "ganancias", "ingresos", "ventas", "utilidad neta", "perdidas",
    ),
    "guidance": (
        "guidance", "outlook", "forecast", "raises outlook", "lowers outlook",
        "raised guidance", "lowered guidance", "guidance update", "outlook update",
        "preannouncement", "preanuncio", "previsiones", "pronostico", "perspectivas",
        "previsiones elevadas", "recorta previsiones", "eleva sus previsiones",
    ),
    "regulation": (
        "fda", "fda approval", "fda clearance", "regulatory", "regulator", "approval",
        "approved", "cleared", "authorized", "authorization", "label expansion",
        "sec filing", "regulatory approval", "fda aprueba", "aprobacion de la fda",
        "regulador", "regulacion", "aprobacion", "autorizacion", "permiso regulatorio",
    ),
    "contract": (
        "contract", "order", "purchase order", "award", "deal", "wins", "secures",
        "bookings", "backlog", "signed agreement", "multi-year contract", "government contract",
        "contrato", "pedido", "orden de compra", "adjudicacion", "acuerdo firmado",
        "cartera de pedidos", "ventas contratadas", "gana contrato", "nuevo cliente",
    ),
    "m_and_a": (
        "acquisition", "acquire", "acquires", "merger", "merges", "takeover", "buyout",
        "strategic transaction", "definitive agreement", "tender offer", "acquisition target",
        "adquisicion", "adquiere", "fusion", "fusions", "compra", "oferta publica",
        "operacion corporativa", "acuerdo definitivo", "objetivo de adquisicion",
    ),
    "clinical": (
        "clinical trial", "trial results", "phase 1", "phase 2", "phase 3", "endpoint",
        "primary endpoint", "topline data", "positive data", "study results", "patient data",
        "ensayo clinico", "resultados del ensayo", "fase 1", "fase 2", "fase 3", "objetivo primario",
        "datos clinicos", "datos positivos", "resultados del estudio", "datos de pacientes",
    ),
    "product": (
        "launches", "launch", "new product", "product release", "commercial launch", "production",
        "manufacturing", "breakthrough", "new platform", "new service", "producto nuevo",
        "lanzamiento", "presenta producto", "lanzamiento comercial", "produccion", "fabricacion",
        "avance tecnologico", "nueva plataforma", "nuevo servicio", "innovacion",
    ),
    "leadership": (
        "ceo", "cfo", "coo", "appoints", "appointed", "resigns", "steps down", "executive change",
        "management change", "new chairman", "director change", "ceo", "director financiero",
        "nombra", "nombramiento", "renuncia", "dimite", "cambio de direccion", "cambio ejecutivo",
        "nuevo presidente", "cambio de directivos", "consejero delegado",
    ),
    "financing": (
        "financing", "funding", "debt", "offering", "raises capital", "credit facility", "refinancing",
        "convertible notes", "bond offering", "liquidity", "bankruptcy", "restructuring",
        "financiacion", "financiamiento", "deuda", "emision", "ampliacion de capital", "credito",
        "refinanciacion", "bonos convertibles", "liquidez", "quiebra", "reestructuracion",
    ),
    "legal": (
        "lawsuit", "litigation", "investigation", "subpoena", "settlement", "indictment", "fraud",
        "antitrust", "regulatory probe", "class action", "demanda", "litigio", "investigacion",
        "citacion judicial", "acuerdo legal", "acusacion", "fraude", "antimonopolio", "proceso colectivo",
    ),
    "analyst": (
        "upgrade", "downgrade", "price target", "estimate revision", "rating change", "initiates coverage",
        "buy rating", "sell rating", "overweight", "underweight", "mejora de recomendacion",
        "rebaja de recomendacion", "precio objetivo", "revision de estimaciones", "cambio de rating",
        "inicia cobertura", "sobreponderar", "infraponderar",
    ),
    "partnership": (
        "partnership", "alliance", "strategic collaboration", "expansion", "joint venture", "distribution agreement",
        "commercial agreement", "strategic partnership", "alianza", "asociacion", "colaboracion estrategica",
        "expansion", "empresa conjunta", "acuerdo de distribucion", "acuerdo comercial", "alianza estrategica",
    ),
    "stock_movement": (
        "surges", "surge", "soars", "jumps", "rallies", "spikes", "plunges",
        "falls", "drops", "slumps", "tumbles", "selloff", "sell-off",
        "shares rise", "shares fall", "stock rises", "stock falls",
        "pre-market", "after-hours", "premarket", "afterhours",
    ),
    "insider": (
        "insider buying", "insider selling", "insider purchase", "insider sale",
        "director buys", "director sells", "executive buys", "executive sells",
        "insider transaction", "insider trading", "insider ownership",
    ),
    "shareholder": (
        "share buyback", "buyback", "repurchase", "share repurchase",
        "dividend", "special dividend", "dividend increase", "dividend cut",
        "stock split", "split announcement", "shareholder return",
    ),
    "capital_allocation": (
        "buyback program", "repurchase program", "capital return",
        "capital allocation", "returns capital", "return of capital",
    ),
    "ipo_offering": (
        "ipo", "initial public offering", "secondary offering",
        "follow-on offering", "public offering", "share offering",
        "equity offering", "dilution", "dilutive", "new shares",
    ),
    "operations": (
        "store closures", "plant closure", "facility closure",
        "capacity expansion", "capacity increase", "capacity reduction",
        "production increase", "production cut", "supply shortage",
        "supply disruption", "supply agreement", "inventory buildup",
    ),
    "macro_exposure": (
        "tariff", "tariffs", "trade restrictions", "sanctions",
        "export restrictions", "import restrictions", "interest rates",
        "rate cut", "rate hike", "currency impact", "foreign exchange",
    ),
    "credit_debt": (
        "credit downgrade", "credit upgrade", "default", "debt restructuring",
        "debt repayment", "debt reduction", "covenant breach",
        "credit rating", "rating downgrade", "rating upgrade",
    ),
    "activist": (
        "activist investor", "activist stake", "activist campaign",
        "proxy fight", "board seat", "board seats", "shareholder activist",
        "strategic review", "review strategic alternatives",
    ),
    "guidance_change": (
        "raises forecast", "raises estimates", "cuts forecast",
        "cuts estimates", "narrows guidance", "reaffirms guidance",
        "maintains guidance", "withdraws guidance",
    ),
    "restructuring": (
        "restructuring plan", "restructuring charge", "cost cutting",
        "cost reduction", "layoffs", "job cuts", "workforce reduction",
        "workforce restructuring", "turnaround plan",
    ),
}
_TRUSTED_NEWS_SOURCES = {"reuters", "bloomberg", "wsj", "financial times", "associated press", "sec"}


def _extract_tickers_from_text(text: str) -> list[str]:
    matches = re.findall(
        r"(?:\$|\b(?:NASDAQ|NYSE|AMEX|OTC)\s*:\s*)([A-Z][A-Z0-9.-]{0,9})\b",
        text.upper(),
    )
    return list(dict.fromkeys(matches))


def _explicit_tickers_from_text(text: str) -> list[str]:
    return _extract_tickers_from_text(text)


def _news_relevance(title: str, summary: str, source: str, tickers: Sequence[str]) -> tuple[int, str, list[str]]:
    text = f"{title} {summary}".lower()
    category_matches = {
        category: max((pattern for pattern in patterns if pattern in text), key=len)
        for category, patterns in _MATERIAL_NEWS_PATTERNS.items()
        if any(pattern in text for pattern in patterns)
    }
    categories = list(category_matches)
    primary_category = (
        max(category_matches, key=lambda category: len(category_matches[category]))
        if category_matches
        else "general"
    )
    positive_score = _positive_news_score(title, summary)
    score = 0
    reasons: list[str] = []
    if tickers:
        score += 2
        reasons.append("ticker explícito o relacionado")
    if categories:
        score += 2
        reasons.append(f"evento material: {', '.join(categories[:3])}")
    if positive_score > 0:
        score += 1
        reasons.append("señal positiva")
    if positive_score < 0:
        score -= 1
        reasons.append("señal negativa")
    if any(name in source.lower() for name in _TRUSTED_NEWS_SOURCES):
        score += 1
        reasons.append("fuente prioritaria")
    return score, primary_category, reasons


def _market_news_from_feed(
    feed: Any,
    *,
    source: str,
) -> tuple[list[News], dict[str, str]]:
    news_items: list[News] = []
    ticker_by_url: dict[str, str] = {}
    if not isinstance(feed, list):
        return news_items, ticker_by_url

    for item in feed:
        if not isinstance(item, dict):
            continue
        published_at = _parse_market_news_date(
            item.get("publishedDate") or item.get("time_published")
        )
        if published_at is None:
            continue
        title = str(item.get("title") or "Sin título").strip()
        summary = str(item.get("text") or item.get("summary") or "").strip()
        url = str(item.get("url") or item.get("link") or "").strip()
        if not url:
            continue

        symbols: list[str] = []
        raw_symbols = item.get("symbol") or item.get("symbols") or item.get("ticker")
        if isinstance(raw_symbols, str):
            symbols.extend(re.split(r"[,;|\s]+", raw_symbols))
        elif isinstance(raw_symbols, list):
            symbols.extend(str(symbol) for symbol in raw_symbols)
        for sentiment in item.get("ticker_sentiment", []) or []:
            if isinstance(sentiment, dict):
                try:
                    relevance = float(sentiment.get("relevance_score") or 0.0)
                except (TypeError, ValueError):
                    relevance = 0.0
                if relevance >= 0.1:
                    symbols.append(str(sentiment.get("ticker") or ""))
        explicit_symbols = _explicit_tickers_from_text(f"{title} {summary}")
        if explicit_symbols:
            symbols = explicit_symbols
        symbols = list(dict.fromkeys(
            symbol.strip().upper() for symbol in symbols if re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", symbol.strip().upper())
        ))
        news_items.append(
            News(
                title=title,
                summary=summary,
                source=str(item.get("site") or item.get("source") or source),
                published_at=published_at,
                url=url,
            )
        )
        ticker_by_url[url] = ",".join(symbols)
    return news_items, ticker_by_url


def _fetch_market_news_first(
    *,
    config: dict[str, Any],
    limit: int,
    max_age_days: float = 3.0,
) -> tuple[list[News], dict[str, str], dict[str, str]]:
    """Consulta feeds generales y devuelve noticias recientes junto a sus símbolos."""
    providers = ("fmp", "alpha_vantage")
    statuses: dict[str, str] = {}
    ticker_by_url: dict[str, str] = {}
    for provider in providers:
        try:
            if provider == "fmp":
                news_cfg = config.get("data_providers", {}).get("news", {}) or {}
                api_key = news_cfg.get("api_key") or (
                    config.get("data_providers", {}).get("fundamentals", {}) or {}
                ).get("api_key")
                base_url = str(news_cfg.get("base_url") or "https://financialmodelingprep.com/api/v3").rstrip("/")
                if not api_key:
                    statuses[provider] = "missing_api_key"
                    continue
                response = requests.get(
                    f"{base_url}/stock_news",
                    params={"limit": limit, "apikey": api_key},
                    timeout=10,
                )
                if response.status_code != 200:
                    statuses[provider] = f"http_{response.status_code}"
                    continue
                feed = response.json()
            else:
                api_key = config.get("data_providers", {}).get("alpha_vantage", {}).get("api_key")
                if not api_key:
                    statuses[provider] = "missing_api_key"
                    continue
                response = requests.get(
                    "https://www.alphavantage.co/query",
                    params={"function": "NEWS_SENTIMENT", "sort": "LATEST", "limit": limit, "apikey": api_key},
                    timeout=10,
                )
                if response.status_code != 200:
                    statuses[provider] = f"http_{response.status_code}"
                    continue
                payload = response.json()
                feed = payload.get("feed", []) if isinstance(payload, dict) else []
            news_items, ticker_by_url = _market_news_from_feed(feed, source=provider)
            relevant_items = []
            for item in news_items:
                mapped = ticker_by_url.get(item.url, "").split(",")
                relevance_score, _, _ = _news_relevance(
                    item.title, item.summary, item.source, mapped
                )
                if relevance_score >= 2:
                    relevant_items.append(item)
            selected_items = relevant_items or news_items
            if max_age_days is not None and max_age_days > 0:
                cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
                selected_items = [
                    item for item in selected_items
                    if _as_utc(item.published_at) >= cutoff
                ]
            selected_items = sorted(
                selected_items, key=lambda item: _as_utc(item.published_at), reverse=True
            )
            selected_urls = {item.url for item in selected_items}
            ticker_by_url = {
                url: symbols for url, symbols in ticker_by_url.items() if url in selected_urls
            }
            if selected_items:
                statuses[provider] = f"ok_{len(selected_items)}"
                return selected_items, ticker_by_url, statuses
            statuses[provider] = "empty_or_unusable"
        except (requests.RequestException, ValueError, TypeError):
            statuses[provider] = "request_or_payload_error"
            continue
    # Global feeds are unavailable or empty. Use the project's bounded
    # trading universe and the configured ticker-level news provider so the
    # command can still produce a useful radar instead of an empty market.
    fallback_tickers = _resolve_news_universe(limit)
    if fallback_tickers:
        ticker_news = _merge_news_across_tickers(
            fallback_tickers,
            config=config,
            limit=limit,
            ticker_by_url=ticker_by_url,
        )
        if ticker_news:
            statuses["yfinance"] = f"fallback_ok_{len(ticker_news)}"
            return ticker_news, ticker_by_url, statuses
        statuses["yfinance"] = "fallback_empty_or_unusable"
    else:
        statuses["yfinance"] = "fallback_universe_empty"
    return [], {}, statuses


_POSITIVE_NEWS_TERMS = {
    "approval", "approved", "beat", "beats", "beating estimates", "above expectations",
    "contract", "deal", "expansion", "guidance raised", "raised guidance", "raises outlook",
    "partnership", "record", "revenue growth", "sales growth", "profit growth", "surge",
    "strong demand", "upgrade", "wins", "won", "win", "secures", "signs", "breakthrough",
    "positive results", "positive data", "successful trial", "launches", "new customer", "backlog",
    "aprobado", "aprobacion", "supera estimaciones", "por encima de expectativas", "contrato",
    "acuerdo", "expansion", "eleva previsiones", "mejora de guidance", "alianza", "record",
    "crecimiento de ingresos", "crecimiento de ventas", "fuerte demanda", "mejora de recomendacion",
    "resultados positivos", "datos positivos", "ensayo exitoso", "nuevo cliente", "cartera de pedidos",
}
_NEGATIVE_NEWS_TERMS = {
    "downgrade", "loss", "lawsuit", "miss", "misses estimates", "below expectations", "recall",
    "risk", "warn", "warning", "cut", "delay", "concern", "fraud", "investigation", "weak demand",
    "bankruptcy", "default", "offering", "dilution", "resigns", "restructuring", "clinical failure",
    "rebaja", "perdida", "demanda", "no alcanza estimaciones", "por debajo de expectativas", "retirada",
    "riesgo", "advierte", "recorte", "retraso", "preocupacion", "fraude", "investigacion", "demanda debil",
    "quiebra", "impago", "dilucion", "renuncia", "reestructuracion", "fracaso clinico",
}


def _positive_news_score(title: str, summary: str) -> int:
    text = f"{title} {summary}".lower()
    positive = sum(term in text for term in _POSITIVE_NEWS_TERMS)
    negative = sum(term in text for term in _NEGATIVE_NEWS_TERMS)
    return positive - negative


def _mapped_tickers(item: News, ticker_by_url: dict[str, str] | None) -> list[str]:
    if not ticker_by_url:
        return []
    mapping_key = item.url or f"{item.title}|{_as_utc(item.published_at).isoformat()}"
    return [ticker for ticker in ticker_by_url.get(mapping_key, "").split(",") if ticker]


def compress_news_events(
    news_items: Sequence[News],
    *,
    max_items: int = 5,
    max_chars_per_event: int = 220,
    days: int = 10,
    now: datetime | None = None,
    positive_only: bool = False,
    relevant_only: bool = False,
    ticker_by_url: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Reduce la lista de noticias a eventos relevantes y compactos para el modelo.

    La lógica sigue la cadena recomendada: recopilar varias noticias, deduplicarlas,
    agrupar por tema, resumir y dejar solo los eventos de mayor impacto para enviar a la IA.
    """
    reference_time = now if now is not None else datetime.now()
    cutoff = _as_utc(reference_time - timedelta(days=days))
    relevant = [item for item in news_items if _as_utc(item.published_at) >= cutoff]
    if not relevant:
        return []

    deduped: list[News] = []
    seen: set[str] = set()
    for item in relevant:
        mapped_tickers = _mapped_tickers(item, ticker_by_url)
        key = f"{','.join(mapped_tickers)}|{_dedupe_key(item.title, item.summary)}"
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append(item)

    grouped: dict[str, list[News]] = defaultdict(list)
    for item in deduped:
        title_tokens = re.findall(r"[A-Za-z0-9]+", item.title or "")
        anchor = " ".join(title_tokens[:5]).lower() or "general"
        grouped[anchor].append(item)

    events: list[dict[str, Any]] = []
    for key, items in grouped.items():
        if not items:
            continue
        primary = max(items, key=lambda n: (_as_utc(n.published_at), len(n.title)))
        related_tickers = sorted(
            {
                ticker
                for item in items
                for ticker in _mapped_tickers(item, ticker_by_url)
            }
        )
        relevance_score, material_category, relevance_reasons = _news_relevance(
            primary.title, primary.summary, primary.source, related_tickers
        )
        summary_parts = [
            item.summary.strip() for item in items[:3] if item.summary and item.summary.strip()
        ]
        summary_text = " ".join(summary_parts)
        if len(summary_text) > max_chars_per_event:
            summary_text = summary_text[:max_chars_per_event].rstrip() + "..."

        impact = "neutral"
        if re.search(r"\b(?:downturn|downgrade|loss|warn|risk|delay|cut|miss|lawsuit|recall|concern)\b", (primary.title + " " + summary_text).lower()):
            impact = "negative"
        elif _positive_news_score(primary.title, summary_text) >= 1:
            impact = "positive"

        event = {
            "title": primary.title,
            "summary": summary_text or primary.summary[:max_chars_per_event].rstrip() + "...",
            "source": primary.source,
            "published_at": _as_utc(primary.published_at).isoformat(),
            "url": primary.url,
            "impact": impact,
            "positive_score": _positive_news_score(primary.title, summary_text),
            "relevance_score": relevance_score,
            "material_category": material_category,
            "relevance_reasons": relevance_reasons,
            "confidence": min(0.95, max(0.4, 0.5 + (len(items) * 0.1))),
            "related_tickers": related_tickers,
        }
        if relevant_only and event["relevance_score"] < 2:
            continue
        if positive_only and event["positive_score"] < 1:
            continue
        events.append(event)

    events.sort(key=lambda e: (e["relevance_score"], e["published_at"]), reverse=True)
    return events[:max_items]


def _collect_technical_snapshot(ticker: str) -> dict[str, Any]:
    """Recoge señal técnica útil para combinar con noticias."""
    try:
        ticker_obj = yf.Ticker(ticker)
        history = ticker_obj.history(period="3mo", interval="1d", auto_adjust=True)
        if history.empty:
            return {}
        info = getattr(ticker_obj, "info", None) or {}
        currency = info.get("currency") or info.get("financialCurrency")

        closes = pd.Series(history["Close"].dropna())
        volumes = pd.Series(history["Volume"].dropna())
        current_price = float(closes.iloc[-1]) if not closes.empty else None
        # El precio de yfinance viene en la moneda del listado; convertirlo a
        # USD evita reportar niveles en moneda local como si fueran dólares.
        if current_price is not None and currency and str(currency).strip().upper() != "USD":
            try:
                from investmentops.data_layer.normalization import _convert_amount_to_usd

                current_price = _convert_amount_to_usd(current_price, currency)
            except Exception:
                pass
        prev_close = float(closes.iloc[-2]) if len(closes) >= 2 else current_price
        momentum_1d = ((current_price / prev_close) - 1.0) if current_price and prev_close else None

        rsi_14 = _calculate_rsi(closes, period=14)
        ema_9 = _calculate_ema(closes, period=9)
        ema_21 = _calculate_ema(closes, period=21)
        upper_band, lower_band = _calculate_bollinger_bands(closes, period=20, std_dev=2.0)
        current_volume = float(volumes.iloc[-1]) if not volumes.empty else 0.0
        rvol = _calculate_rvol(current_volume, volumes.iloc[:-1], period=20)

        volatility_20d = None
        if len(closes) >= 21:
            returns = closes.pct_change().dropna().tail(20)
            if not returns.empty:
                volatility_20d = float(returns.std() * (252 ** 0.5))

        signal = {
            "current_price": current_price,
            "momentum_1d": momentum_1d,
            "rsi_14": rsi_14,
            "ema_9": ema_9,
            "ema_21": ema_21,
            "bollinger_upper": upper_band,
            "bollinger_lower": lower_band,
            "relative_volume": rvol,
            "volatility_annualized_20d": volatility_20d,
        }

        if current_price is not None and ema_9 is not None and ema_21 is not None:
            if current_price > ema_9 > ema_21:
                signal["trend"] = "bullish"
            elif current_price < ema_9 < ema_21:
                signal["trend"] = "bearish"
            else:
                signal["trend"] = "neutral"

        if current_price is not None and ema_9 is not None and ema_21 is not None:
            signal["ema_spread_pct"] = (ema_9 / ema_21 - 1.0) if ema_21 else None
        if current_price is not None and upper_band is not None and lower_band is not None:
            band_width = upper_band - lower_band
            signal["bollinger_position"] = (
                (current_price - lower_band) / band_width if band_width else None
            )

        if rsi_14 is not None:
            if rsi_14 > 70:
                signal["rsi_signal"] = "overbought"
            elif rsi_14 < 30:
                signal["rsi_signal"] = "oversold"
            else:
                signal["rsi_signal"] = "neutral"

        if rvol is not None:
            signal["volume_signal"] = "high" if rvol > 1.5 else "normal" if rvol >= 0.8 else "low"

        signal["data_quality"] = {
            "price_observations": int(len(closes)),
            "volume_observations": int(len(volumes)),
            "has_rsi": rsi_14 is not None,
            "has_trend": "trend" in signal,
            "has_rvol": rvol is not None,
            "complete_for_trade": all(
                value is not None for value in (current_price, rsi_14, ema_9, ema_21, rvol)
            ),
        }

        return signal
    except Exception:
        return {}


def _collect_extended_trade_context(ticker: str) -> dict[str, Any]:
    """Reúne contexto de ejecución sin convertir news-trading en earnings-screener."""
    context: dict[str, Any] = {
        "ticker": ticker,
        "technical": _collect_technical_snapshot(ticker),
        "market_data_source": "yfinance",
        "professional_metrics_source": "yfinance",
        "sec_source": "SEC EDGAR",
    }
    try:
        asset = yf.Ticker(ticker)
        info = getattr(asset, "info", None) or {}
        context["company"] = info.get("shortName") or info.get("longName")
        context["sector"] = info.get("sector")
        context["industry"] = info.get("industry")
        market_cap = info.get("marketCap")
        currency = info.get("currency") or info.get("financialCurrency")
        if market_cap is not None and currency and str(currency).strip().upper() != "USD":
            try:
                from investmentops.data_layer.normalization import _convert_amount_to_usd

                market_cap = _convert_amount_to_usd(market_cap, currency)
            except Exception:
                pass
        context["market_cap"] = market_cap
        context["beta"] = info.get("beta")
        context["average_volume"] = info.get("averageVolume")
    except Exception:
        context["data_quality_error"] = "No se pudo obtener metadata de yfinance."

    try:
        from investmentops.earnings_screener import _fetch_professional_trading_metrics

        context["professional_metrics"] = _fetch_professional_trading_metrics(ticker)
    except Exception:
        context["professional_metrics"] = {}

    try:
        from investmentops.sec_edgar import analyze_filings_for_insights, recent_sec_filing_date

        filing_date = recent_sec_filing_date(ticker)
        context["sec_filing_date"] = filing_date.isoformat() if filing_date else None
        insights = analyze_filings_for_insights(ticker, limit=1)
        context["sec_filing_insights"] = insights[0] if insights else {}
    except Exception:
        context["sec_filing_date"] = None
        context["sec_filing_insights"] = {}
    return context


def render_news_trading_report(
    ticker: str,
    *,
    ai_summary: str | None = None,
    events: Sequence[dict[str, Any]] | None = None,
    technical_snapshot: dict[str, Any] | None = None,
    technical_snapshots: dict[str, dict[str, Any]] | None = None,
    news_observed_count: int | None = None,
    provider_status: dict[str, str] | None = None,
) -> str:
    """Genera un reporte informativo con empresas para investigar."""
    review_text = ai_summary.strip() if ai_summary else "Sin empresas para revisar"
    result_marker = re.search(
        r"^##\s*(?:Resultado del radar|Empresas a revisar)\s*$",
        review_text,
        re.IGNORECASE | re.MULTILINE,
    )
    if result_marker:
        review_text = review_text[result_marker.end():].strip()

    lines = [
        f"# Global News Catalyst Radar - {ticker}",
        "",
        "## Eventos noticiosos comprimidos",
    ]
    event_list = list(events or [])
    if not event_list:
        observed = news_observed_count or 0
        if observed:
            lines.append(
                f"Se recibieron {observed} noticias, pero ninguna fue positiva y reciente "
                "según los filtros actuales."
            )
        else:
            lines.append("No se recibieron noticias de los proveedores disponibles.")
    else:
        for idx, event in enumerate(event_list, start=1):
            impact = event.get("impact", "neutral")
            confidence = event.get("confidence", 0.0)
            lines.append(f"{idx}. **{event.get('title', 'Sin título')}** [{impact} | conf {float(confidence):.2f}]")
            lines.append(f"   - Fecha: {event.get('published_at', 'n/a')}")
            lines.append(f"   - Tickers afectados: {', '.join(event.get('related_tickers') or []) or 'n/a'}")
            lines.append(f"   - Score positivo: {event.get('positive_score', 0)}")
            lines.append(
                f"   - Relevancia: {event.get('relevance_score', 0)} "
                f"({event.get('material_category', 'general')})"
            )
            lines.append(f"   - Resumen: {event.get('summary', 'Sin resumen')}")
            lines.append("")

    lines.append("## Contexto técnico útil")
    if provider_status:
        lines.append(
            "- Estado de fuentes: "
            + ", ".join(f"{name}={status}" for name, status in provider_status.items())
        )
    snapshots = technical_snapshots or ({ticker: technical_snapshot} if technical_snapshot else {})
    if snapshots:
        for candidate, tech in snapshots.items():
            lines.append(f"- **{candidate}**: precio ${tech.get('current_price'):.2f}" if tech.get("current_price") is not None else f"- **{candidate}**: precio n/a")
            lines.append(f"  - RSI(14): {tech.get('rsi_14'):.1f}" if tech.get("rsi_14") is not None else "  - RSI(14): n/a")
            lines.append(f"  - EMA9/EMA21: {tech.get('ema_9'):.2f} / {tech.get('ema_21'):.2f}" if tech.get("ema_9") is not None and tech.get("ema_21") is not None else "  - EMA9/EMA21: n/a")
            lines.append(f"  - Tendencia: {tech.get('trend', 'n/a')}")
            lines.append(f"  - Volumen relativo: {tech.get('relative_volume'):.2f}" if tech.get("relative_volume") is not None else "  - Volumen relativo: n/a")
    else:
        lines.append("- Sin datos técnicos suficientes para un contexto útil.")

    if ai_summary:
        lines.append("")
        lines.append("## Empresas a revisar")
        lines.append(review_text)

    return "\n".join(lines)


def save_news_trading_report(
    report: str,
    *,
    output_dir: str | Path = "reports",
) -> Path:
    """Guarda el reporte de mercado en un nombre estable y reproducible."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    report_path = directory / "news_trading_report.md"
    report_path.write_text(report, encoding="utf-8")
    return report_path


def summarize_news_for_trading(
    ticker: str,
    *,
    days: int = 10,
    limit: int = 5,
    config: dict[str, Any] | None = None,
    compact_events: Sequence[dict[str, Any]] | None = None,
    technical_snapshots: dict[str, dict[str, Any]] | None = None,
    trade_context: dict[str, dict[str, Any]] | None = None,
    provider_status: dict[str, str] | None = None,
) -> str:
    cfg = config if config is not None else load_config()
    try:
        prompt = load_prompt("news_trading")
    except Exception:
        prompt = load_prompt("portfolio")

    custom_instruction = (
        "\n\nINSTRUCCIÓN PARA NEWS TRADING: "
        "Recibe noticias relevantes resumidas, sin ruido. Debes pensar como un trader de corto plazo. "
        "Prioriza eventos con impacto claro, rapidez de reacción y validación técnica. "
        "No conviertas cada noticia en una compra automática: analiza si el evento tiene visibilidad en el precio, si el impulso está vivo, y si el volumen o la tendencia lo apoyan. "
        "Devuelve únicamente una lista breve de empresas a revisar. Evalúa todos los tickers presentes en los eventos y en technical_snapshots: una noticia puede beneficiar a varias empresas y debes listar cada candidato con relación clara, no escoger solo uno por defecto. Incluye por ticker el catalizador en una frase, un motivo breve para investigarlo y el comando investigate. No hagas tablas, análisis técnico completo, conclusión, decisión, recomendación de compra o venta, precios, stops ni asignación de capital. Si no hay candidatos, indica 'Sin empresas para revisar'."
    )
    prompt = f"{prompt}{custom_instruction}"
    selection = resolve_agent_provider("portfolio", cfg)
    provider = build_ai_provider(selection.provider, config=cfg)

    tickers = _parse_news_tickers(ticker)
    if not tickers:
        tickers = [str(ticker).strip().upper()]

    if compact_events is None:
        news_items = _merge_news_across_tickers(tickers, config=cfg, limit=50)
        compact_events = compress_news_events(
            news_items,
            days=days,
            max_items=limit,
            positive_only=False,
            relevant_only=True,
        )
    primary_ticker = tickers[0]
    snapshots = (
        technical_snapshots
        if technical_snapshots is not None
        else {primary_ticker: _collect_technical_snapshot(primary_ticker)}
    )
    contexts = trade_context if trade_context is not None else {
        primary_ticker: {
            "ticker": primary_ticker,
            "technical": snapshots.get(primary_ticker, {}),
            "market_data_source": "yfinance",
            "professional_metrics_source": "yfinance",
            "sec_source": "SEC EDGAR",
        }
    }

    payload = {
        "ticker": ", ".join(tickers),
        "tickers": tickers,
        "analysis_window_days": days,
        "news_events": compact_events,
        "technical_snapshots": snapshots,
        "technical_snapshot": snapshots.get(primary_ticker, {}),
        "trade_context": contexts,
        "provider_status": provider_status or {},
        "instruction": "Este comando solo devuelve empresas para investigar después. Usa news_events para identificar tickers beneficiados y su relación con cada noticia. Usa cualquier contexto técnico, SEC u opciones solo como apoyo breve. Devuelve únicamente ## Empresas a revisar con una lista priorizada; no incluyas conclusión, decisión, recomendación operativa, precios, stops ni capital. Cada entrada debe incluir el comando: python -m investmentops investigate TICKER.",
    }

    try:
        response = provider.complete(prompt, data=payload)
    except Exception as exc:
        return (
            "## Empresas a revisar\n"
            f"No se pudo obtener la lista de empresas ({type(exc).__name__}): {exc}"
        )
    content = getattr(response, "content", response)
    text = str(content).strip()
    if not text:
        return "## Empresas a revisar\nSin empresas para revisar"
    return text


def screen_news_trading(
    ticker: str | None = None,
    *,
    days: int | None = None,
    limit: int = 5,
    universe_limit: int = 30,
    config: dict[str, Any] | None = None,
    auto_investigate: bool = False,
    output_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Orquesta el flujo: noticias -> filtrado -> compresión -> snapshot técnico -> IA -> reporte final."""
    cfg = config if config is not None else load_config()
    if days is None:
        days = int((cfg.get("news_trading") or {}).get("max_news_age_days", 3) or 3)
    tickers = _parse_news_tickers(ticker or "")
    news_first = not tickers
    ticker_by_url: dict[str, str] = {}
    provider_status: dict[str, str] = {}
    if news_first:
        news_items, ticker_by_url, provider_status = _fetch_market_news_first(
            config=cfg,
            limit=max(50, universe_limit * 2),
            max_age_days=days,
        )
        discovered = {
            symbol
            for symbols in ticker_by_url.values()
            for symbol in symbols.split(",")
            if symbol
        }
        tickers = sorted(discovered)[:max(1, universe_limit)]
    else:
        news_items = []
        provider_status = {"discovery": "fallback_universe"}
    if not tickers and not news_items:
        return {
            "ticker": "MARKET",
            "tickers": [],
            "days": days,
            "summary": (
                "## Empresas a revisar\n"
                "Sin empresas para revisar"
            ),
            "news": [],
            "technical_snapshot": {},
            "technical_snapshots": {},
            "relevant_count": 0,
            "news_observed_count": 0,
            "provider_status": provider_status,
        }

    if not news_first:
        ticker_news = _merge_news_across_tickers(
            tickers, config=cfg, limit=50, ticker_by_url=ticker_by_url
        )
        if news_items:
            seen_urls = {item.url for item in news_items if item.url}
            news_items.extend(item for item in ticker_news if not item.url or item.url not in seen_urls)
        else:
            news_items = ticker_news
    else:
        news_items = [
            item for item in news_items
            if any(symbol in tickers for symbol in ticker_by_url.get(item.url, "").split(","))
        ]
    compact_events = compress_news_events(
        news_items,
        days=days,
        max_items=limit,
        positive_only=False,
        relevant_only=True,
        ticker_by_url=ticker_by_url,
    )
    event_tickers = {
        ticker
        for event in compact_events
        for ticker in event.get("related_tickers", [])
    }
    trade_context = {
        candidate: _collect_extended_trade_context(candidate) for candidate in sorted(event_tickers)
    }
    # Filtro de precio mínimo: descarta penny stocks del contexto de trading.
    event_tickers = sorted(
        candidate
        for candidate in sorted(event_tickers)
        if passes_min_price(
            (trade_context.get(candidate) or {}).get("technical", {}).get("current_price"),
            cfg,
        )
    )
    trade_context = {candidate: trade_context[candidate] for candidate in event_tickers}
    technical_snapshots = {
        candidate: trade_context[candidate].get("technical", {})
        for candidate in sorted(event_tickers)
    }
    primary_ticker = tickers[0] if len(tickers) == 1 else "MARKET"
    analysis_tickers = tickers or ["MARKET"]
    summary = summarize_news_for_trading(
        ",".join(analysis_tickers),
        days=days,
        limit=limit,
        config=cfg,
        compact_events=compact_events,
        technical_snapshots=technical_snapshots,
        trade_context=trade_context,
        provider_status=provider_status,
    )

    review_tickers = sorted(event_tickers)
    investigate_report_paths: list[Path] = []
    if auto_investigate and review_tickers:
        investigate_report_paths = _auto_investigate(
            review_tickers, config=cfg, output_dir=output_dir
        )

    return {
        "ticker": ", ".join(tickers) or "MARKET",
        "tickers": tickers,
        "days": days,
        "summary": summary,
        "news": compact_events,
        "technical_snapshot": technical_snapshots.get(tickers[0], {}) if tickers else {},
        "technical_snapshots": technical_snapshots,
        "trade_context": trade_context,
        "relevant_count": len(compact_events),
        "news_observed_count": len(news_items),
        "provider_status": provider_status,
        "review_tickers": review_tickers,
        "investigate_report_paths": investigate_report_paths,
    }


def _auto_investigate(
    tickers: Sequence[str],
    *,
    config: dict[str, Any] | None,
    output_dir: str | Path | None,
) -> list[Path]:
    """Ejecuta `investigate` (reporte Markdown) para cada ticker, sin detener el flujo."""
    resolved_output_dir = (
        output_dir
        or ((config or {}).get("output") or {}).get("output_dir")
        or "reports"
    )
    paths: list[Path] = []
    for ticker in tickers:
        try:
            _, report_paths = investigate_and_generate_reports(
                ticker,
                config=config,
                output_dir=resolved_output_dir,
                formats=("markdown",),
                concise=True,
            )
            paths.extend(report_paths)
        except Exception:
            continue
    return paths
