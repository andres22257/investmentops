"""Fuerza HTTP/1.1 en las sesiones de yfinance/curl_cffi.

yfinance usa `curl_cffi` con HTTP/2 por defecto. En algunas redes, libcurl
falla con ``curl: (16)`` (``CURLE_HTTP2_ERROR``), un error transitorio del
stream HTTP/2 que interrumpe los screeners y deja en consola un mensaje
críptico como::

    Failed to perform, curl: (16) . See https://curl.se/libcurl/c/libcurl-errors.html

Forzar HTTP/1.1 elimina esa clase concreta de error sin renunciar a la
suplantación de TLS que proporciona ``curl_cffi`` (a diferencia de la
variable ``YF_DISABLE_CURL_CFFI``, que cae a ``requests`` sin impersonación
y expone al usuario a rate-limiting de Yahoo Finance).

El parche es deliberadamente defensivo: si la estructura interna de
``yfinance`` cambia, no debe romper nada, solo dejar de aplicar el ajuste.
"""

from __future__ import annotations


def configure_yfinance_http1() -> None:
    """Parchea la fábrica de sesiones de yfinance para usar HTTP/1.1."""
    try:
        import yfinance._http as _http
    except Exception:
        return

    original = _http.new_session

    def _patched():
        session = original()
        try:
            from curl_cffi.requests.session import Session as CurlSession
        except Exception:
            return session
        if isinstance(session, CurlSession):
            try:
                from curl_cffi.const import CurlHttpVersion

                session.http_version = CurlHttpVersion.V1_1
            except Exception:
                pass
        return session

    if getattr(_http, "new_session", None) is original:
        _http.new_session = _patched

    # yfinance importa `new_session` por referencia en varios módulos
    # (``from ._http import new_session``). Hay que actualizar esas
    # referencias para que usen la versión parcheada.
    import importlib

    for module_name in (
        "yfinance.base",
        "yfinance.data",
        "yfinance.multi",
        "yfinance.history",
    ):
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        if getattr(module, "new_session", None) is original:
            module.new_session = _patched
