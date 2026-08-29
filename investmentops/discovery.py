"""Módulo de descubrimiento/escaneo de tickers con scoring y backtest.

Prototipo: señales simples basadas en precios/volumen y, si están
disponibles, en crecimiento de ingresos desde el proveedor de
fundamentales. Incluye un backtest muy simple (compra al inicio y venta
al final, return %) para validar señales históricamente.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite
from typing import Any, Dict, Iterable, List, Optional, Sequence

import statistics

from investmentops.core.orchestrator import load_config
from investmentops.screening import passes_min_price

try:
    import yfinance as yf
except Exception:  # pragma: no cover - ambientes sin yfinance
    yf = None


@dataclass
class DiscoveryEntry:
    ticker: str
    score: float
    metrics: Dict[str, Any]
    backtest_return: Optional[float] = None
    volatility: Optional[float] = None  # NEW: Volatilidad histórica anualizada
    sector: Optional[str] = None  # NEW: Sector de la empresa
    beta: Optional[float] = None  # NEW: Beta del ticker


def _safe_last_close(series) -> Optional[float]:
    if series is None or series.empty:
        return None
    try:
        return float(series['Close'].iloc[-1])
    except Exception:
        return None


def _safe_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            result = float(value)
        except (TypeError, ValueError):
            return None
        return result if isfinite(result) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            result = float(text)
        except ValueError:
            return None
        return result if isfinite(result) else None
    if hasattr(value, "to_dict"):
        try:
            return _safe_float(value.to_dict())
        except Exception:
            return None
    return None


def _fetch_price_history(ticker: str, *, days: int) -> Optional[Any]:
    if yf is None:
        return None
    try:
        asset = yf.Ticker(ticker)
        start = (datetime.now(UTC) - timedelta(days=days)).date()
        df = asset.history(start=start)
        return df
    except Exception:
        return None


def _momentum(df, days: int) -> Optional[float]:
    if df is None or df.empty:
        return None
    try:
        if len(df) < days + 1:
            return None
        recent = df['Close'].iloc[-1]
        past = df['Close'].iloc[-(days + 1)]
        if past == 0:
            return None
        return (float(recent) / float(past)) - 1.0
    except Exception:
        return None


def _volume_spike(df) -> Optional[float]:
    if df is None or df.empty:
        return None
    try:
        vol = df['Volume'].dropna()
        if len(vol) < 10:
            return None
        recent_avg = float(vol.tail(5).mean())
        long_avg = float(vol.tail(30).median())
        if long_avg == 0:
            return None
        return recent_avg / long_avg
    except Exception:
        return None


def score_ticker(ticker: str, *, config=None) -> DiscoveryEntry:
    cfg = config if config is not None else load_config()

    metrics: Dict[str, Any] = {}

    # Price history lookbacks desde yfinance
    df_180 = _fetch_price_history(ticker, days=180)
    df_60 = _fetch_price_history(ticker, days=60)

    m7 = _momentum(df_60, 7)
    m30 = _momentum(df_60, 30)
    m90 = _momentum(df_180, 90)
    vs = _volume_spike(df_60)

    # NEW: Calculate volatility from price history
    volatility = None
    if df_180 is not None and not df_180.empty:
        try:
            returns = df_180['Close'].pct_change().dropna()
            if len(returns) > 10:
                volatility = returns.std() * (252 ** 0.5)  # Annualized volatility
        except Exception:
            pass

    # NEW: Get sector and beta from yfinance
    sector = None
    beta = None
    if yf is not None:
        try:
            ticker_obj = yf.Ticker(ticker)
            info = ticker_obj.info
            sector = info.get('sector')
            beta = info.get('beta')
        except Exception:
            pass

    # Normaliza métricas inválidas para que el ranking no termine con `nan`.
    for name, value in [('momentum_7d', m7), ('momentum_30d', m30), ('momentum_90d', m90), ('volume_spike', vs)]:
        if value is None or not isfinite(float(value)):
            metrics[name] = None
        else:
            metrics[name] = float(value)

    current_price = _safe_last_close(df_60)
    target_mean_price = None
    recommendation_key = None
    metrics['current_price'] = current_price
    metrics['target_mean_price'] = target_mean_price
    metrics['recommendation_key'] = recommendation_key
    metrics['revenue_growth_annual'] = None

    # combine with weights (tunable)
    score_components = []
    if metrics['momentum_30d'] is not None:
        score_components.append(('m30', metrics['momentum_30d'], 0.45))
    if metrics['momentum_90d'] is not None:
        score_components.append(('m90', metrics['momentum_90d'], 0.35))
    if metrics['volume_spike'] is not None:
        score_components.append(('vol_spike', (metrics['volume_spike'] - 1.0), 0.2))

    score = 0.0
    weight_sum = 0.0
    for name, val, w in score_components:
        if not isfinite(float(val)):
            continue
        score += float(val) * w
        weight_sum += w
    if weight_sum > 0:
        score = score / weight_sum
    else:
        score = 0.0

    return DiscoveryEntry(ticker=ticker, score=score, metrics=metrics, 
                        volatility=volatility, sector=sector, beta=beta)


def backtest_portfolio(tickers: Iterable[str], *, days: int = 90) -> Dict[str, float]:
    """Simple backtest: buy at start, sell at end, return % per ticker."""
    end = datetime.now(UTC).date()
    start = end - timedelta(days=days)
    results: Dict[str, float] = {}
    if yf is None:
        return results
    for t in tickers:
        try:
            asset = yf.Ticker(t)
            df = asset.history(start=start)
            if df is None or df.empty:
                continue
            first = float(df['Close'].iloc[0])
            last = float(df['Close'].iloc[-1])
            if first == 0:
                continue
            results[t] = (last / first) - 1.0
        except Exception:
            continue
    return results


def realistic_backtest(
    tickers: Iterable[str],
    *,
    days: int = 180,
    rebalance_days: int = 30,
    slippage: float = 0.001,
    initial_cash: float = 10000.0,
) -> Dict[str, Any]:
    """Simula un portafolio equally-weighted con rebalance periódico.

    Devuelve métricas agregadas y retornos por ticker.
    """
    if yf is None:
        return {}
    end = datetime.now(UTC).date()
    start = end - timedelta(days=days)

    # descargar históricos diarios en bloque
    tickers_list = list(tickers)
    try:
        data = yf.download(tickers_list, start=start, group_by='ticker', threads=False)
    except Exception:
        data = None

    # prices[ticker] -> series of close
    prices: Dict[str, Any] = {}
    for t in tickers_list:
        try:
            if len(tickers_list) == 1:
                df = data
            else:
                df = data.get(t)
            if df is None or df.empty:
                continue
            prices[t] = df['Close']
        except Exception:
            continue

    # align dates
    all_dates = sorted({d.date() for s in prices.values() for d in s.index})
    if not all_dates:
        return {}

    cash = initial_cash
    holdings: Dict[str, int] = {t: 0 for t in tickers_list}
    portfolio_values: List[float] = []
    last_rebalance = all_dates[0]

    for current_date in all_dates:
        # rebalance on schedule (first day and every rebalance_days)
        do_rebalance = (current_date == last_rebalance) or (
            (current_date - last_rebalance).days >= rebalance_days
        )

        # compute current prices
        current_prices: Dict[str, float] = {}
        for t, series in prices.items():
            # find last available price on or before current_date
            try:
                # pandas Timestamp comparison
                p = series.loc[: str(current_date)].iloc[-1]
            except Exception:
                p = None
            if p is None:
                continue
            price = float(p)
            if not isfinite(price) or price <= 0:
                continue
            current_prices[t] = price

        total_value = cash + sum(current_prices.get(t, 0.0) * q for t, q in holdings.items())

        if do_rebalance and current_prices:
            # target equal weight
            target_value = total_value / max(1, len(current_prices))
            # sell/buy to reach target considering slippage
            for t in current_prices:
                price = current_prices[t]
                if not isfinite(price) or price <= 0:
                    continue
                desired_shares = int((target_value / price))
                current_shares = holdings.get(t, 0)
                delta = desired_shares - current_shares
                if delta == 0:
                    continue
                trade_cost = abs(delta) * price * (1.0 + slippage)
                # buy
                if delta > 0:
                    if cash >= trade_cost:
                        cash -= trade_cost
                        holdings[t] = current_shares + delta
                else:
                    # sell
                    cash += abs(delta) * price * (1.0 - slippage)
                    holdings[t] = desired_shares

            last_rebalance = current_date
            total_value = cash + sum(current_prices.get(t, 0.0) * q for t, q in holdings.items())

        portfolio_values.append(total_value)

    if not portfolio_values:
        return {}

    total_return = (portfolio_values[-1] / portfolio_values[0]) - 1.0 if portfolio_values[0] > 0 else 0.0

    # daily returns
    daily_returns: List[float] = []
    for i in range(1, len(portfolio_values)):
        prev = portfolio_values[i - 1]
        cur = portfolio_values[i]
        if prev == 0:
            daily_returns.append(0.0)
        else:
            daily_returns.append((cur / prev) - 1.0)

    daily_returns = [r for r in daily_returns if isfinite(r)]

    # annualize
    days_per_year = 252.0
    avg_daily = statistics.mean(daily_returns) if daily_returns else 0.0
    vol_daily = statistics.pstdev(daily_returns) if len(daily_returns) > 1 else 0.0
    annualized_vol = vol_daily * (days_per_year ** 0.5)
    # CAGR
    years = (len(portfolio_values) / 252.0) if len(portfolio_values) > 0 else (days / 252.0)
    cagr = (portfolio_values[-1] / portfolio_values[0]) ** (1.0 / years) - 1.0 if years > 0 and portfolio_values[0] > 0 else 0.0

    # max drawdown
    peak = portfolio_values[0]
    max_dd = 0.0
    for v in portfolio_values:
        if v > peak:
            peak = v
        dd = (peak - v) / peak if peak > 0 else 0.0
        if dd > max_dd:
            max_dd = dd

    # per-ticker simple return from first to last available price
    per_ticker_return: Dict[str, float] = {}
    for t, series in prices.items():
        try:
            first = float(series.iloc[0])
            last = float(series.iloc[-1])
            if first > 0:
                per_ticker_return[t] = (last / first) - 1.0
        except Exception:
            continue

    return {
        "total_return": total_return,
        "cagr": cagr,
        "annualized_vol": annualized_vol,
        "max_drawdown": max_dd,
        "per_ticker_return": per_ticker_return,
    }


def summarize_with_ollama(entries: List[DiscoveryEntry], *, config: dict | None = None) -> Optional[str]:
    """If Ollama is configured, generate a short summary of the top picks."""
    try:
        from investmentops.ai_providers.factory import build_ai_provider
    except Exception:
        return None

    cfg = config if config is not None else load_config()
    try:
        ai = build_ai_provider("ollama", config=cfg)
    except Exception:
        return None

    prompt_lines = [
        "Resume brevemente estos top picks y sus métricas (2-3 frases por ticker):",
    ]
    for e in entries:
        prompt_lines.append(f"{e.ticker}: score={e.score:.3f}, metrics={e.metrics}")

    prompt = "\n".join(prompt_lines)
    try:
        resp = ai.complete(prompt)
        return resp.content
    except Exception:
        return None


def discover(
    tickers: Iterable[str],
    *,
    provider=None,
    config=None,
    top_n: int | None = 10,
    backtest_days: Optional[int] = None,
) -> List[DiscoveryEntry]:
    cfg = config if config is not None else load_config()

    """Escanea tickers y devuelve los candidatos ordenados.

    Si `top_n` es `None`, devuelve el universo completo evaluado.
    Si se indica un número, retorna solo los mejores `top_n`.
    """

    entries: List[DiscoveryEntry] = []
    for t in tickers:
        try:
            entry = score_ticker(t, config=cfg)
            if entry.score is None or not isfinite(float(entry.score)):
                continue
            # Filtro de precio mínimo: descarta penny stocks antes de rankear.
            if not passes_min_price((entry.metrics or {}).get("current_price"), cfg):
                continue
            entries.append(entry)
        except Exception:
            continue

    entries.sort(key=lambda e: e.score, reverse=True)
    selected = entries if top_n is None else entries[:top_n]

    if backtest_days and selected:
        bt = realistic_backtest([e.ticker for e in selected], days=backtest_days)
        for e in selected:
            if bt:
                e.backtest_return = bt.get('per_ticker_return', {}).get(e.ticker)
                e.metrics['backtest_total_return'] = bt.get('total_return')
                e.metrics['backtest_cagr'] = bt.get('cagr')
                e.metrics['backtest_max_drawdown'] = bt.get('max_drawdown')

    return selected
