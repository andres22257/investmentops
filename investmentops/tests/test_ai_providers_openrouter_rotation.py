"""Pruebas de rotación de API keys de OpenRouter.

Cubre la Fase 1 del plan (rotación ante cuota/rate-limit, reintentos
limitados y redacción de secretos). No llama a ninguna API real: parchea
`requests.post` con respuestas falsas.
"""

from unittest.mock import Mock, patch

import pytest

from investmentops.ai_providers import AIProviderError
from investmentops.ai_providers.openrouter_provider import OpenRouterAIProvider


def _provider(api_keys, **kwargs):
    kwargs.setdefault("base_url", "https://openrouter.test/api/v1")
    kwargs.setdefault("model", "test-model")
    kwargs.setdefault("config", {})
    return OpenRouterAIProvider(api_keys=api_keys, **kwargs)


def _response(status_code, payload=None):
    response = Mock()
    response.status_code = status_code
    response.json.return_value = payload if payload is not None else {}
    return response


def _ok_payload():
    return {"model": "test-model", "choices": [{"message": {"content": "ok"}}]}


def _auth_headers(calls):
    return [call[1]["Authorization"] for call in calls]


def test_rotates_on_rate_limit_then_succeeds():
    provider = _provider(["key-1", "key-2"])
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(headers["Authorization"])
        if len(calls) == 1:
            return _response(429)
        return _response(200, _ok_payload())

    with patch(
        "investmentops.ai_providers.openrouter_provider.requests.post",
        side_effect=fake_post,
    ):
        result = provider.complete("Prompt")

    assert result.content == "ok"
    assert calls == ["Bearer key-1", "Bearer key-2"]


def test_rotates_on_quota_then_succeeds():
    provider = _provider(["key-1", "key-2"])
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(headers["Authorization"])
        if len(calls) == 1:
            return _response(402)
        return _response(200, _ok_payload())

    with patch(
        "investmentops.ai_providers.openrouter_provider.requests.post",
        side_effect=fake_post,
    ):
        result = provider.complete("Prompt")

    assert result.content == "ok"
    assert calls == ["Bearer key-1", "Bearer key-2"]


def test_does_not_rotate_on_auth():
    provider = _provider(["key-1", "key-2"])
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(headers["Authorization"])
        return _response(401)

    with patch(
        "investmentops.ai_providers.openrouter_provider.requests.post",
        side_effect=fake_post,
    ):
        with pytest.raises(AIProviderError) as excinfo:
            provider.complete("Prompt")

    assert calls == ["Bearer key-1"]
    assert excinfo.value.kind == "auth"


def test_does_not_rotate_on_permanent():
    provider = _provider(["key-1", "key-2"])
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(headers["Authorization"])
        return _response(200, {"choices": []})

    with patch(
        "investmentops.ai_providers.openrouter_provider.requests.post",
        side_effect=fake_post,
    ):
        with pytest.raises(AIProviderError) as excinfo:
            provider.complete("Prompt")

    assert calls == ["Bearer key-1"]
    assert excinfo.value.kind == "permanent"


def test_http_404_shows_provider_reason_without_trying_other_keys():
    provider = _provider(["key-1", "key-2"])
    response = _response(
        404,
        {"error": {"message": "No endpoints found for key-1", "code": 404}},
    )

    with patch(
        "investmentops.ai_providers.openrouter_provider.requests.post",
        return_value=response,
    ) as post:
        with pytest.raises(AIProviderError) as excinfo:
            provider.complete("Prompt")

    assert "No endpoints found for" in str(excinfo.value)
    assert "key-1" not in str(excinfo.value)
    assert post.call_count == 1
    assert excinfo.value.kind == "permanent"


def test_all_keys_exhausted_raises_without_leaking_secret():
    provider = _provider(["secret-key-1", "secret-key-2"])
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(headers["Authorization"])
        return _response(402)

    with patch(
        "investmentops.ai_providers.openrouter_provider.requests.post",
        side_effect=fake_post,
    ):
        with pytest.raises(AIProviderError) as excinfo:
            provider.complete("Prompt")

    message = str(excinfo.value)
    assert "secret-key-1" not in message
    assert "secret-key-2" not in message
    assert excinfo.value.kind == "quota"
    assert len(calls) == 2


def test_retries_transient_error_on_same_key():
    provider = _provider(["key-1"], max_retries=2)
    calls = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append(headers["Authorization"])
        if len(calls) <= 2:
            return _response(500)
        return _response(200, _ok_payload())

    with patch(
        "investmentops.ai_providers.openrouter_provider.requests.post",
        side_effect=fake_post,
    ):
        result = provider.complete("Prompt")

    assert result.content == "ok"
    assert calls == ["Bearer key-1"] * 3


def test_resolves_keys_from_env(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    for i in range(1, 6):
        monkeypatch.delenv(f"OPENROUTER_API_KEY_{i}", raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY_1", "env-key-1")
    monkeypatch.setenv("OPENROUTER_API_KEY_2", "env-key-2")

    provider = OpenRouterAIProvider(
        config={}, base_url="https://openrouter.test/api/v1", model="test-model"
    )

    assert provider._api_keys == ["env-key-1", "env-key-2"]
