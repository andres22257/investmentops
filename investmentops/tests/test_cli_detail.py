# investmentops/tests/test_cli_detail.py
"""Pruebas para el subcomando `detail` de la CLI
(investmentops.cli.build_parser/parse_args/dispatch/format_research_detail).

Cubre la tarea "Implementar el comando de detalle, reutilizando los
generadores de reporte existentes si aplica" (TASKS.md, Fase 7, "CLI"),
sobre la sintaxis ya fijada en `investmentops/cli/DETAIL_CLI.md`. No
prueba de nuevo `get_research_detail` en detalle (ya cubierta en
`test_data_layer_history_detail.py`): usa `save_*` para preparar el
estado de la caché y confirma que `dispatch`/`format_research_detail`
lo reflejan correctamente.
"""

from datetime import date, datetime
from pathlib import Path

import pytest

from investmentops.cli import (
    build_parser,
    dispatch,
    format_research_detail,
    parse_args,
)
from investmentops.data_layer import FinancialStatement, MarketData, News
from investmentops.data_layer.cache import (
    save_financial_statement,
    save_market_data,
    save_news,
)
from investmentops.data_layer.history import ResearchDetail


def _statement() -> FinancialStatement:
    return FinancialStatement(
        revenue=1_000_000.0,
        net_income=150_000.0,
        debt=400_000.0,
        source="fmp",
        period_end=date(2025, 12, 31),
    )


def _market_data() -> MarketData:
    return MarketData(
        price=185.5,
        market_cap=2_900_000_000_000.0,
        multiples={},
        source="fmp",
        as_of=date(2025, 12, 31),
    )


def _news_item() -> News:
    return News(
        title="Apple anuncia nuevo producto",
        summary="Resumen de la noticia...",
        source="example_news_site",
        published_at=datetime(2026, 7, 15, 9, 0, 0),
        url="https://example.test/news/1",
    )


# --- Parseo --------------------------------------------------------------


def test_parse_args_detail_returns_command_and_ticker() -> None:
    args = parse_args(["detail", "AAPL"])

    assert args.command == "detail"
    assert args.ticker == "AAPL"


def test_detail_subparser_is_registered() -> None:
    parser = build_parser()
    subparsers_action = parser._subparsers._group_actions[0]

    assert "detail" in subparsers_action.choices


def test_parse_args_detail_requires_ticker() -> None:
    with pytest.raises(SystemExit):
        parse_args(["detail"])


def test_parse_args_detail_rejects_empty_ticker() -> None:
    with pytest.raises(SystemExit):
        parse_args(["detail", "   "])


def test_parse_args_detail_does_not_normalize_ticker() -> None:
    args = parse_args(["detail", "ecopetrol.cl"])

    assert args.ticker == "ecopetrol.cl"


# --- dispatch --------------------------------------------------------------


def test_dispatch_returns_research_detail_when_cached(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_financial_statement("AAPL", _statement(), config=config)
    args = parse_args(["detail", "AAPL"])

    result = dispatch(args, config=config)

    assert isinstance(result, ResearchDetail)
    assert result.ticker == "AAPL"
    assert result.financial_statement == _statement()


def test_dispatch_returns_none_when_ticker_not_cached(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    args = parse_args(["detail", "NOPE"])

    result = dispatch(args, config=config)

    assert result is None


# --- format_research_detail --------------------------------------------------


def test_format_indicates_explicitly_when_no_detail() -> None:
    output = format_research_detail("NOPE", None)

    assert output.strip() != ""
    assert "NOPE" in output
    assert "No hay ninguna investigación previa guardada" in output


def test_format_includes_ticker_header(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_financial_statement("AAPL", _statement(), config=config)
    detail = dispatch(parse_args(["detail", "AAPL"]), config=config)

    output = format_research_detail("AAPL", detail)

    assert "Detalle de investigación: AAPL" in output


def test_format_includes_financial_statement_fields(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_financial_statement("AAPL", _statement(), config=config)
    detail = dispatch(parse_args(["detail", "AAPL"]), config=config)

    output = format_research_detail("AAPL", detail)

    assert "Estados financieros normalizados" in output
    assert "revenue: 1000000.0" in output
    assert "period_end: 2025-12-31" in output


def test_format_includes_market_data_fields(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_market_data("AAPL", _market_data(), config=config)
    detail = dispatch(parse_args(["detail", "AAPL"]), config=config)

    output = format_research_detail("AAPL", detail)

    assert "Datos de mercado" in output
    assert "price: 185.5" in output


def test_format_includes_dividend_date_for_market_data(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_market_data(
        "AAPL",
        MarketData(
            price=185.5,
            market_cap=2_900_000_000_000.0,
            multiples={},
            source="fmp",
            as_of=date(2025, 12, 31),
            dividend_date=date(2026, 1, 15),
        ),
        config=config,
    )
    detail = dispatch(parse_args(["detail", "AAPL"]), config=config)

    output = format_research_detail("AAPL", detail)

    assert "dividend_date: 2026-01-15" in output


def test_format_omits_absent_sections(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_financial_statement("AAPL", _statement(), config=config)
    detail = dispatch(parse_args(["detail", "AAPL"]), config=config)

    output = format_research_detail("AAPL", detail)

    assert "Datos de mercado" not in output
    assert "Serie histórica" not in output
    assert "Noticias" not in output
    assert "Comparables" not in output


def test_format_indicates_empty_news_list_explicitly(tmp_path: Path) -> None:
    """Una lista de noticias vacía cacheada ([]) es distinta de "nunca se
    cacheó" (sección ausente): debe mostrarse explícitamente."""
    config = {"cache": {"path": str(tmp_path)}}
    save_financial_statement("AAPL", _statement(), config=config)
    save_news("AAPL", [], config=config)
    detail = dispatch(parse_args(["detail", "AAPL"]), config=config)

    output = format_research_detail("AAPL", detail)

    assert "Noticias" in output
    assert "ninguna noticia reciente cacheada" in output


def test_format_includes_news_items_when_present(tmp_path: Path) -> None:
    config = {"cache": {"path": str(tmp_path)}}
    save_news("AAPL", [_news_item()], config=config)
    detail = dispatch(parse_args(["detail", "AAPL"]), config=config)

    output = format_research_detail("AAPL", detail)

    assert "Noticias" in output
    assert "Apple anuncia nuevo producto" in output


def test_format_does_not_use_markdown_or_html_report_syntax(tmp_path: Path) -> None:
    """Confirma que no se reutilizan los generadores de reporte
    existentes: el texto no contiene marcado Markdown/HTML."""
    config = {"cache": {"path": str(tmp_path)}}
    save_financial_statement("AAPL", _statement(), config=config)
    detail = dispatch(parse_args(["detail", "AAPL"]), config=config)

    output = format_research_detail("AAPL", detail)

    assert "##" not in output
    assert "<h1>" not in output
    assert "<!DOCTYPE" not in output