import pytest

from investmentops.ai_providers.contracts import AIProvider, AIProviderError
from investmentops.ai_providers.factory import build_ai_provider
from investmentops.ai_providers.deepseek_provider import DeepSeekAIProvider


def test_build_ai_provider_returns_deepseek_instance_for_deepseek() -> None:
    provider = build_ai_provider(
        "deepseek",
        config={"ai_providers": {"deepseek": {"api_key": "fake-key"}}},
    )

    assert isinstance(provider, DeepSeekAIProvider)
    assert isinstance(provider, AIProvider)


def test_build_ai_provider_propagates_construction_errors_for_deepseek() -> None:
    with pytest.raises(AIProviderError, match="Falta la API key"):
        build_ai_provider("deepseek", config={"ai_providers": {"deepseek": {}}})


def test_build_ai_provider_error_message_lists_deepseek_as_supported() -> None:
    with pytest.raises(AIProviderError, match="deepseek"):
        build_ai_provider("cohere", config={})
