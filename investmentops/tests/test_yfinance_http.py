"""Pruebas del parche que fuerza HTTP/1.1 en yfinance/curl_cffi."""

from __future__ import annotations

import pytest

from investmentops.data_providers.yfinance_http import configure_yfinance_http1


def test_configure_yfinance_http1_forces_http11():
    curl_cffi = pytest.importorskip("curl_cffi")

    configure_yfinance_http1()

    import yfinance._http as _http

    session = _http.new_session()
    assert isinstance(session, curl_cffi.requests.Session)
    assert session.http_version == curl_cffi.const.CurlHttpVersion.V1_1


def test_configure_yfinance_http1_is_idempotent():
    pytest.importorskip("curl_cffi")

    configure_yfinance_http1()
    configure_yfinance_http1()

    import yfinance._http as _http

    assert callable(_http.new_session)
