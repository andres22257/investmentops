"""Modelo y carga de la cartera local del usuario.

Este módulo separa la cartera real del universo de seguimiento:
- `tickers_potential.txt` sigue siendo una lista de empresas a tener en
  cuenta o revisar.
- `portfolio.toml` guarda la cartera real: efectivo, perfil de riesgo y
  posiciones con cantidad y costo promedio.

El archivo es opcional. Si no existe, la carga devuelve una cartera
vacía, para que la CLI siga funcionando sin configuración adicional.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from statistics import mean, stdev
from typing import Any

from investmentops.config import ConfigError, load_config

DEFAULT_PORTFOLIO_PATH = "portfolio.toml"


def calculate_per_z_score(
    current_pe: float | None,
    historical_pe: list[float] | None,
) -> float | None:
    """Calcula el Z-Score del PER actual vs histórico de 10 años.

    Un Z-Score > 2.0 indica sobrevaloración extrema (más de 2 desviaciones estándar
    por encima de la media histórica).

    Args:
        current_pe: PER actual de la acción
        historical_pe: Lista de PERs históricos (idealmente 10 años)

    Returns:
        Z-Score o None si no hay suficientes datos
    """
    if current_pe is None or not historical_pe or len(historical_pe) < 3:
        return None

    try:
        hist_mean = mean(historical_pe)
        hist_std = stdev(historical_pe) if len(historical_pe) > 1 else 0.0

        if hist_std == 0:
            return None

        z_score = (current_pe - hist_mean) / hist_std
        return z_score
    except Exception:
        return None


def calculate_erp_inverse(
    pe: float | None,
    risk_free_rate: float = 0.04,  # 4% como default (10-year Treasury)
) -> float | None:
    """Calcula la prima de riesgo de la acción (ERP inversa).

    ERP = Earnings Yield - Risk Free Rate
    Earnings Yield = 1 / PE

    Si ERP es cercano a 0 o negativo, la acción ofrece poco o nada sobre
    un bono libre de riesgo (señal de sobrevaloración).

    Args:
        pe: PER actual de la acción
        risk_free_rate: Tasa libre de riesgo (default 4%)

    Returns:
        ERP inversa o None si no hay datos
    """
    if pe is None or pe <= 0:
        return None

    try:
        earnings_yield = 1.0 / pe
        erp = earnings_yield - risk_free_rate
        return erp
    except Exception:
        return None


def calculate_ev_ebitda_vs_sector(
    current_ev_ebitda: float | None,
    sector_avg_ev_ebitda: float | None,
) -> float | None:
    """Calcula la diferencia entre EV/EBITDA actual y promedio del sector.

    Si el múltiplo actual es significativamente mayor que el sector (>20%),
    puede indicar sobrevaloración.

    Args:
        current_ev_ebitda: EV/EBITDA actual de la empresa
        sector_avg_ev_ebitda: Promedio EV/EBITDA del sector

    Returns:
        Diferencia porcentual o None si no hay datos
    """
    if current_ev_ebitda is None or sector_avg_ev_ebitda is None:
        return None

    if sector_avg_ev_ebitda <= 0:
        return None

    try:
        diff_pct = (current_ev_ebitda - sector_avg_ev_ebitda) / sector_avg_ev_ebitda
        return diff_pct
    except Exception:
        return None


def calculate_price_margin_divergence(
    price_change_pct: float | None,
    margin_change_pct: float | None,
) -> float | None:
    """Calcula la divergencia entre cambio de precio y cambio de margen.

    Si el precio sube significativamente mientras el margen operativo cae,
    es una señal de peligro (desconexión precio/fundamental).

    Args:
        price_change_pct: Cambio porcentual del precio (últimos 2-3 trimestres)
        margin_change_pct: Cambio porcentual del margen operativo (últimos 2-3 trimestres)

    Returns:
        Divergencia (price_change - margin_change) o None si no hay datos
    """
    if price_change_pct is None or margin_change_pct is None:
        return None

    try:
        divergence = price_change_pct - margin_change_pct
        return divergence
    except Exception:
        return None


def calculate_roic_vs_wacc(
    roic: float | None,
    wacc: float | None,
) -> float | None:
    """Calcula la diferencia entre ROIC y WACC.

    Si ROIC < WACC, la empresa está destruyendo valor (invierte a un costo
    mayor que su retorno). Es una señal fundamental negativa.

    Args:
        roic: Return on Invested Capital
        wacc: Weighted Average Cost of Capital

    Returns:
        Diferencia (ROIC - WACC) o None si no hay datos
    """
    if roic is None or wacc is None:
        return None

    try:
        spread = roic - wacc
        return spread
    except Exception:
        return None


@dataclass(frozen=True)
class PortfolioPosition:
    """Posición individual dentro de la cartera del usuario."""

    ticker: str
    shares: float
    average_cost: float | None = None
    # Métricas de sobrevaloración/venta
    per_z_score: float | None = None  # Z-Score del PER Histórico (desviaciones estándar de la media de 10 años)
    erp_inverse: float | None = None  # Prima de Riesgo de la Acción (1/PER - tasa libre de riesgo)
    ev_ebitda_vs_sector: float | None = None  # EV/EBITDA actual vs promedio sector
    price_margin_divergence: float | None = None  # Divergencia Precio vs Margen Operativo
    roic_vs_wacc: float | None = None  # ROIC vs WACC (si ROIC < WACC = destruyendo valor)
    rsi_weekly: float | None = None  # RSI semanal
    rsi_monthly: float | None = None  # RSI mensual
    ema_breakdown: bool | None = None  # Ruptura de EMA de 21 o 50 días


@dataclass(frozen=True)
class PortfolioProfile:
    """Cartera local del usuario, incluyendo efectivo y posiciones."""

    cash: float
    risk_profile: str
    positions: Sequence[PortfolioPosition]
    max_position_pct: float | None = None
    cash_buffer: float = 0.0


def _resolve_portfolio_path(
    portfolio_path: str | Path | None, config: dict[str, Any] | None
) -> Path:
    if portfolio_path is not None:
        return Path(portfolio_path)

    if config is not None:
        cfg = config
    else:
        try:
            cfg = load_config()
        except ConfigError:
            cfg = {}

    configured_path = cfg.get("portfolio", {}).get("path")
    return Path(configured_path or DEFAULT_PORTFOLIO_PATH)


def _empty_profile() -> PortfolioProfile:
    return PortfolioProfile(cash=0.0, risk_profile="balanced", positions=())


def _parse_toml_portfolio(data: dict[str, Any]) -> PortfolioProfile:
    portfolio_section = data.get("portfolio") or {}
    raw_positions = portfolio_section.get("positions") or []

    positions: list[PortfolioPosition] = []
    for entry in raw_positions:
        ticker = str(entry.get("ticker") or "").strip().upper()
        if not ticker:
            continue
        shares = entry.get("shares", 0.0)
        average_cost = entry.get("average_cost")
        positions.append(
            PortfolioPosition(
                ticker=ticker,
                shares=float(shares),
                average_cost=float(average_cost) if average_cost is not None else None,
            )
        )

    cash = float(portfolio_section.get("cash", 0.0) or 0.0)
    risk_profile = str(portfolio_section.get("risk_profile", "balanced") or "balanced")
    max_position_pct = portfolio_section.get("max_position_pct")
    cash_buffer = float(portfolio_section.get("cash_buffer", 0.0) or 0.0)

    return PortfolioProfile(
        cash=cash,
        risk_profile=risk_profile,
        positions=tuple(positions),
        max_position_pct=float(max_position_pct) if max_position_pct is not None else None,
        cash_buffer=cash_buffer,
    )


def _parse_text_portfolio(lines: Sequence[str]) -> PortfolioProfile:
    positions: list[PortfolioPosition] = []
    for line in lines:
        ticker = line.strip().upper()
        if not ticker:
            continue
        positions.append(PortfolioPosition(ticker=ticker, shares=1.0, average_cost=None))
    return PortfolioProfile(cash=0.0, risk_profile="balanced", positions=tuple(positions))


def load_portfolio_profile(
    portfolio_path: str | None = None,
    *,
    config: dict[str, Any] | None = None,
) -> PortfolioProfile:
    """Carga la cartera local del usuario desde TOML o texto plano.

    Si el archivo no existe, devuelve una cartera vacía. Si el archivo
    termina en `.toml` y contiene una sección `[portfolio]`, se interpreta
    como cartera estructurada. Si no, se acepta como texto plano con un
    ticker por línea, útil como compatibilidad hacia atrás.
    """
    file_path = _resolve_portfolio_path(portfolio_path, config)
    if not file_path.is_file():
        return _empty_profile()

    try:
        if file_path.suffix.lower() == ".toml":
            with file_path.open("rb") as portfolio_file:
                data = tomllib.load(portfolio_file)
            if "portfolio" in data:
                return _parse_toml_portfolio(data)

        lines = file_path.read_text(encoding="utf-8").splitlines()
        return _parse_text_portfolio(lines)
    except (OSError, tomllib.TOMLDecodeError, ValueError) as exc:
        raise RuntimeError(f"No se pudo leer la cartera '{file_path}': {exc}") from exc