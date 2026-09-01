"""Pruebas de la conversión de moneda en el earnings/momentum screener."""

from __future__ import annotations

import pandas as pd
import pytest

from investmentops.earnings_screener import (
    _convert_history_to_usd,
    _convert_price_to_usd,
)


def test_convert_price_to_usd_keeps_usd() -> None:
    assert _convert_price_to_usd(100.0, "USD") == 100.0
    assert _convert_price_to_usd(100.0, None) == 100.0


def test_convert_price_to_usd_keeps_none() -> None:
    assert _convert_price_to_usd(None, "INR") is None


def test_convert_price_to_usd_converts_foreign(monkeypatch) -> None:
    monkeypatch.setattr(
        "investmentops.data_layer.normalization._fetch_fx_rate",
        lambda source, target="USD": 83.0,
    )
    assert _convert_price_to_usd(100.0, "INR") == pytest.approx(8300.0)


def test_convert_history_to_usd_converts_ohlc(monkeypatch) -> None:
    monkeypatch.setattr(
        "investmentops.data_layer.normalization._fetch_fx_rate",
        lambda source, target="USD": 83.0,
    )
    frame = pd.DataFrame({"Open": [1.0], "High": [2.0], "Low": [0.5], "Close": [1.5]})
    converted = _convert_history_to_usd(frame, "INR")
    assert converted["Close"].iloc[0] == pytest.approx(124.5)
    assert converted["Open"].iloc[0] == pytest.approx(83.0)


def test_convert_history_to_usd_keeps_usd_frame_untouched() -> None:
    frame = pd.DataFrame({"Close": [10.0]})
    assert _convert_history_to_usd(frame, "USD") is frame
