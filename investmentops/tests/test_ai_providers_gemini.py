# investmentops/tests/test_ai_providers_gemini.py
"""Pruebas para el proveedor concreto de Gemini
(investmentops.ai_providers.gemini_provider).

Cubre la tarea "Escribir pruebas para `GeminiAIProvider` mockeando su
llamada HTTP" (TASKS.md, Fase 10, "Proveedores de IA adicionales"). Como
este cliente hace llamadas HTTP reales a la API de Gemini, todas las
pruebas simulan (mockean) `requests.post` en vez de depender de una
llamada de red real o de una API key válida. Mismo patrón exacto que
`test_ai_providers_anthropic.py`/`test_ai_providers_openai.py`, adaptado
al formato de request/response de Gemini: la API key se envía como
parámetro de consulta (`?key=...`), no como header, el prompt se envía
como `contents[].parts[].text`, y la respuesta se lee de
`candidates[0].content.parts[].text`.
"""

from unittest.mock import Mock, patch

import pytest
import requests

from investmentops.ai_providers import AIProvider, AIProviderError, AIProviderResponse
from investmentops.ai_providers.gemini_provider import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    GeminiAIProvider,
)


def _mock_response(json_data: object, status_code: int = 200) -> Mock:
    response = Mock()
    response.status_code = status_code
    response.json.return_value = json_data
    return response


def _success_payload(text: str = "La empresa muestra una liquidez estable.") -> dict:
    return {
        "modelVersion": "gemini-pro",
        "candidates": [{"content": {"parts": [{"text": text}], "role": "model"}}],
    }


def test_provider_satisfies_ai_provider_protocol() -> None:
    provider = GeminiAIProvider(api_key="fake-key")

    assert isinstance(provider, AIProvider)


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_returns_ai_provider_response_for_valid_prompt(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response(_success_payload())

    provider = GeminiAIProvider(api_key="fake-key")
    result = provider.complete("interpreta estos ratios", data={"current_ratio": 1.5})

    assert isinstance(result, AIProviderResponse)
    assert result.content == "La empresa muestra una liquidez estable."
    assert result.provider == "gemini"
    assert result.model == "gemini-pro"
    assert mock_post.call_count == 1


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_sends_api_key_as_query_param_and_prompt_with_data(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response(_success_payload())

    provider = GeminiAIProvider(api_key="my-secret-key", model="gemini-pro")
    provider.complete("interpreta estos ratios", data={"current_ratio": 1.5})

    call = mock_post.call_args
    assert call.kwargs["params"] == {"key": "my-secret-key"}
    assert "x-api-key" not in call.kwargs.get("headers", {})
    assert "Authorization" not in call.kwargs.get("headers", {})
    body = call.kwargs["json"]
    message_content = body["contents"][0]["parts"][0]["text"]
    assert "interpreta estos ratios" in message_content
    assert "current_ratio" in message_content


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_sends_model_in_url(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response(_success_payload())

    provider = GeminiAIProvider(api_key="fake-key", model="gemini-1.5-pro")
    provider.complete("cualquier prompt")

    url = mock_post.call_args.args[0] if mock_post.call_args.args else mock_post.call_args.kwargs.get("url")
    assert url == f"{DEFAULT_BASE_URL}/models/gemini-1.5-pro:generateContent"


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_accepts_data_as_optional(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response(_success_payload())

    provider = GeminiAIProvider(api_key="fake-key")
    result = provider.complete("prompt sin datos adicionales")

    body = mock_post.call_args.kwargs["json"]
    assert body["contents"][0]["parts"][0]["text"] == "prompt sin datos adicionales"
    assert result.content == "La empresa muestra una liquidez estable."


def test_complete_rejects_empty_prompt() -> None:
    provider = GeminiAIProvider(api_key="fake-key")

    with pytest.raises(AIProviderError, match="no puede estar vacío"):
        provider.complete("   ")


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_raises_on_network_failure(mock_post: Mock) -> None:
    mock_post.side_effect = requests.ConnectionError("boom")

    provider = GeminiAIProvider(api_key="fake-key")

    with pytest.raises(AIProviderError, match="No se pudo contactar"):
        provider.complete("cualquier prompt")


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_raises_on_unauthorized(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response({}, status_code=401)

    provider = GeminiAIProvider(api_key="bad-key")

    with pytest.raises(AIProviderError, match="rechazó"):
        provider.complete("cualquier prompt")


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_raises_on_rate_limit(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response({}, status_code=429)

    provider = GeminiAIProvider(api_key="fake-key")

    with pytest.raises(AIProviderError, match="límite de tasa"):
        provider.complete("cualquier prompt")


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_raises_on_server_error(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response({}, status_code=500)

    provider = GeminiAIProvider(api_key="fake-key")

    with pytest.raises(AIProviderError, match="error \\(500\\)"):
        provider.complete("cualquier prompt")


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_raises_on_invalid_json(mock_post: Mock) -> None:
    bad_response = Mock()
    bad_response.status_code = 200
    bad_response.json.side_effect = ValueError("not json")
    mock_post.return_value = bad_response

    provider = GeminiAIProvider(api_key="fake-key")

    with pytest.raises(AIProviderError, match="no se pudo"):
        provider.complete("cualquier prompt")


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_raises_when_candidates_is_missing(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response({"modelVersion": "gemini-pro", "candidates": []})

    provider = GeminiAIProvider(api_key="fake-key")

    with pytest.raises(AIProviderError, match="sin contenido"):
        provider.complete("cualquier prompt")


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_raises_when_content_parts_missing(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response(
        {"modelVersion": "gemini-pro", "candidates": [{"content": {"parts": []}}]}
    )

    provider = GeminiAIProvider(api_key="fake-key")

    with pytest.raises(AIProviderError, match="sin texto"):
        provider.complete("cualquier prompt")


@patch("investmentops.ai_providers.gemini_provider.requests.post")
def test_complete_raises_when_text_is_whitespace_only(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response(
        {
            "modelVersion": "gemini-pro",
            "candidates": [{"content": {"parts": [{"text": "   "}]}}],
        }
    )

    provider = GeminiAIProvider(api_key="fake-key")

    with pytest.raises(AIProviderError, match="sin texto"):
        provider.complete("cualquier prompt")


def test_constructor_raises_without_api_key() -> None:
    with pytest.raises(AIProviderError, match="Falta la API key"):
        GeminiAIProvider(config={"ai_providers": {"gemini": {}}})


def test_constructor_reads_api_key_base_url_and_model_from_config() -> None:
    config = {
        "ai_providers": {
            "gemini": {
                "api_key": "from-config",
                "base_url": "https://example.test/v1beta",
            },
            "default": {"provider": "gemini", "model": "gemini-1.5-flash"},
        }
    }

    provider = GeminiAIProvider(config=config)

    assert provider._api_key == "from-config"
    assert provider._base_url == "https://example.test/v1beta"
    assert provider._model == "gemini-1.5-flash"


def test_constructor_uses_defaults_when_not_configured() -> None:
    provider = GeminiAIProvider(
        config={"ai_providers": {"gemini": {"api_key": "k"}}}
    )

    assert provider._base_url == DEFAULT_BASE_URL
    assert provider._model == DEFAULT_MODEL