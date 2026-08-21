from unittest.mock import Mock, patch

from investmentops.ai_providers.openrouter_provider import OpenRouterAIProvider


_CONFIG = {
    "ai_providers": {
        "openrouter": {
            "api_key": "test-key",
            "model": "test-model",
            "base_url": "https://openrouter.test/api/v1",
        }
    }
}


def _response(payload: dict) -> Mock:
    response = Mock()
    response.status_code = 200
    response.json.return_value = payload
    return response


def test_openrouter_parses_text_blocks():
    provider = OpenRouterAIProvider(config=_CONFIG)
    response_payload = {
        "model": "test-model",
        "choices": [{"message": {"content": [{"type": "text", "text": "Resumen válido."}]}}],
    }

    with patch("investmentops.ai_providers.openrouter_provider.requests.post", return_value=_response(response_payload)):
        result = provider.complete("Prompt")

    assert result.content == "Resumen válido."


def test_openrouter_uses_reasoning_when_content_is_empty():
    provider = OpenRouterAIProvider(config=_CONFIG)
    response_payload = {
        "model": "test-model",
        "choices": [{"message": {"content": "", "reasoning": "Respuesta del modelo."}}],
    }

    with patch("investmentops.ai_providers.openrouter_provider.requests.post", return_value=_response(response_payload)):
        result = provider.complete("Prompt")

    assert result.content == "Respuesta del modelo."
