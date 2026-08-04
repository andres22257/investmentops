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

from investmentops.config import ConfigError, load_config

DEFAULT_PORTFOLIO_PATH = "portfolio.toml"


@dataclass(frozen=True)
class PortfolioPosition:
    """Posición individual dentro de la cartera del usuario."""

    ticker: str
    shares: float
    average_cost: float | None = None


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
    portfolio_path: str | Path | None = None,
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