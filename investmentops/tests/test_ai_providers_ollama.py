# investmentops/tests/test_ai_providers_ollama.py
"""Pruebas para el proveedor concreto de Ollama
(investmentops.ai_providers.ollama_provider).

Cubre la tarea "Escribir pruebas para `OllamaAIProvider` mockeando su
llamada HTTP" (TASKS.md, Fase 10, "Proveedores de IA adicionales"). Como
este cliente hace llamadas HTTP a un servicio local de Ollama, todas las
pruebas simulan (mockean) `requests.post` en vez de depender de que el
servicio esté realmente corriendo en la máquina que ejecuta la suite.
Mismo patrón exacto que `test_ai_providers_anthropic.py`/
`test_ai_providers_openai.py`/`test_ai_providers_gemini.py`, adaptado al
formato de request/response de Ollama:

- El endpoint es `{base_url}/api/chat` (no un servicio en la nube).
- El cuerpo lleva `model`, `messages` y `stream: False` (respuesta
  completa de una sola vez, no incremental).
- La respuesta se lee de `message.content`.
- `api_key` es **opcional**: a diferencia de Anthropic/OpenAI/Gemini, un
  Ollama local normalmente no requiere autenticación, así que construir
  el proveedor sin credencial no debe ser un error.
"""

from unittest.mock import Mock, patch

import pytest
import requests

from investmentops.ai_providers import AIProvider, AIProviderError, AIProviderResponse
from investmentops.ai_providers.ollama_provider import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    OllamaAIProvider,
)


def _mock_response(json_data: object, status_code: int = 200) -> Mock:
    response = Mock()
    response.status_code = status_code
    response.json.return_value = json_data
    return response


def _success_payload(
    text: str = "La empresa muestra una liquidez estable.",
) -> dict:
    return {
        "model": "llama3",
        "message": {"role": "assistant", "content": text},
        "done": True,
    }


def _provider(**kwargs: object) -> OllamaAIProvider:
    """Construye el proveedor sin tocar `config.local.toml` en disco."""
    kwargs.setdefault("config", {})
    return OllamaAIProvider(**kwargs)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Contrato y construcción
# ---------------------------------------------------------------------------


def test_provider_satisfies_ai_provider_protocol() -> None:
    assert isinstance(_provider(), AIProvider)


def test_provider_can_be_built_without_api_key() -> None:
    """Regresión: Ollama corre localmente; la credencial es opcional.

    Los demás proveedores levantan `AIProviderError` si falta la API key;
    aquí eso sería incorrecto y dejaría inutilizable el proveedor local.
    """
    provider = _provider()

    assert provider._model == DEFAULT_MODEL
    assert provider._base_url == DEFAULT_BASE_URL


def test_provider_reads_base_url_and_model_from_config() -> None:
    provider = _provider(
        config={
            "ai_providers": {
                "ollama": {"base_url": "http://192.168.1.50:11434/"},
                "default": {"provider": "ollama", "model": "qwen2.5:14b"},
            }
        }
    )

    # La barra final se normaliza para no generar URLs con '//'.
    assert provider._base_url == "http://192.168.1.50:11434"
    assert provider._model == "qwen2.5:14b"


def test_explicit_arguments_take_precedence_over_config() -> None:
    provider = _provider(
        model="llama3.2",
        base_url="http://localhost:9999",
        config={
            "ai_providers": {
                "ollama": {"base_url": "http://ignorado:11434"},
                "default": {"model": "ignorado"},
            }
        },
    )

    assert provider._model == "llama3.2"
    assert provider._base_url == "http://localhost:9999"


def test_model_comes_from_ollama_section_not_from_another_provider() -> None:
    """Al mezclar Ollama y Gemini, cada uno debe usar su propio modelo.

    Antes se leía siempre `[ai_providers.default].model`, así que con
    Gemini como proveedor predeterminado Ollama recibía un identificador
    de modelo de Gemini y fallaba con "modelo no encontrado".
    """
    provider = _provider(
        config={
            "ai_providers": {
                "ollama": {"model": "llama3.2"},
                "default": {"provider": "gemini", "model": "gemini-flash-latest"},
            }
        }
    )

    assert provider._model == "llama3.2"


def test_model_falls_back_to_default_when_ollama_has_no_model() -> None:
    """Sin modelo propio no se hereda el de otro proveedor."""
    provider = _provider(
        config={
            "ai_providers": {
                "default": {"provider": "gemini", "model": "gemini-flash-latest"},
            }
        }
    )

    assert provider._model == DEFAULT_MODEL


def test_default_timeout_is_unbounded_for_local_llm_calls() -> None:
    """Ollama corre localmente y, por defecto, no debe cerrar la llamada por tiempo."""
    assert _provider()._timeout is None


# ---------------------------------------------------------------------------
# Camino feliz
# ---------------------------------------------------------------------------


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_returns_ai_provider_response_for_valid_prompt(
    mock_post: Mock,
) -> None:
    mock_post.return_value = _mock_response(_success_payload())

    result = _provider().complete(
        "interpreta estos ratios", data={"current_ratio": 1.5}
    )

    assert isinstance(result, AIProviderResponse)
    assert result.content == "La empresa muestra una liquidez estable."
    assert result.provider == "ollama"
    assert result.model == "llama3"
    assert mock_post.call_count == 1


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_posts_to_chat_endpoint_with_expected_body(
    mock_post: Mock,
) -> None:
    mock_post.return_value = _mock_response(_success_payload())

    _provider(model="llama3.2", base_url="http://localhost:11434").complete(
        "interpreta estos ratios"
    )

    args, kwargs = mock_post.call_args
    assert args[0] == "http://localhost:11434/api/chat"
    body = kwargs["json"]
    assert body["model"] == "llama3.2"
    # `stream: False` es obligatorio: el resto del proyecto asume una
    # respuesta JSON completa, no un flujo de fragmentos NDJSON.
    assert body["stream"] is False
    assert body["messages"] == [
        {"role": "user", "content": "interpreta estos ratios"}
    ]
    assert kwargs["timeout"] is None


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_appends_serialized_data_to_prompt(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response(_success_payload())

    _provider().complete("interpreta estos ratios", data={"current_ratio": 1.5})

    content = mock_post.call_args.kwargs["json"]["messages"][0]["content"]
    assert content.startswith("interpreta estos ratios")
    assert "Datos:" in content
    assert '"current_ratio": 1.5' in content


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_omits_authorization_header_without_api_key(
    mock_post: Mock,
) -> None:
    mock_post.return_value = _mock_response(_success_payload())

    _provider().complete("interpreta estos ratios")

    headers = mock_post.call_args.kwargs["headers"]
    assert headers["content-type"] == "application/json"
    assert "Authorization" not in headers


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_sends_authorization_header_when_api_key_configured(
    mock_post: Mock,
) -> None:
    """Ollama detrás de un proxy autenticado sí puede requerir credencial."""
    mock_post.return_value = _mock_response(_success_payload())

    _provider(config={"ai_providers": {"ollama": {"api_key": "secreto"}}}).complete(
        "interpreta estos ratios"
    )

    assert mock_post.call_args.kwargs["headers"]["Authorization"] == "Bearer secreto"


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_falls_back_to_configured_model_when_response_omits_it(
    mock_post: Mock,
) -> None:
    payload = _success_payload()
    del payload["model"]
    mock_post.return_value = _mock_response(payload)

    result = _provider(model="llama3.2").complete("interpreta estos ratios")

    assert result.model == "llama3.2"


# ---------------------------------------------------------------------------
# Errores: nunca devolver contenido vacío o inventado
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("prompt", ["", "   ", "\n\t"])
def test_complete_rejects_empty_prompt(prompt: str) -> None:
    with pytest.raises(AIProviderError, match="prompt no puede estar vacío"):
        _provider().complete(prompt)


def test_complete_rejects_non_serializable_data() -> None:
    # Se usa una clave de tipo tupla porque `complete` serializa con
    # `default=str`: eso hace serializable casi cualquier *valor*, pero no
    # aplica a las *claves*, que deben ser str/int/float/bool/None.
    with pytest.raises(AIProviderError, match="no se pudieron serializar"):
        _provider().complete("interpreta esto", data={("a", "b"): 1})


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_raises_when_service_is_unreachable(mock_post: Mock) -> None:
    """El caso más probable en local: el servicio de Ollama no está corriendo."""
    mock_post.side_effect = requests.ConnectionError("connection refused")

    with pytest.raises(AIProviderError) as exc_info:
        _provider().complete("interpreta estos ratios")

    message = str(exc_info.value)
    assert "No se pudo contactar" in message
    assert DEFAULT_BASE_URL in message
    # El mensaje debe ser accionable, no solo describir el fallo.
    assert "ollama serve" in message


@patch("investmentops.ai_providers.ollama_provider.requests.post")
@pytest.mark.parametrize("status_code", [401, 403])
def test_complete_raises_on_invalid_credentials(
    mock_post: Mock, status_code: int
) -> None:
    mock_post.return_value = _mock_response({}, status_code=status_code)

    with pytest.raises(AIProviderError, match="credencial inválida"):
        _provider().complete("interpreta estos ratios")


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_raises_on_rate_limit(mock_post: Mock) -> None:
    mock_post.return_value = _mock_response({}, status_code=429)

    with pytest.raises(AIProviderError, match="límite de tasa"):
        _provider().complete("interpreta estos ratios")


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_surfaces_missing_model_detail(mock_post: Mock) -> None:
    """El motivo real que devuelve Ollama debe llegar a quien invoca.

    Un 404 con `{"error": "model ... not found"}` es el fallo más común al
    empezar: sin propagar ese detalle el error es opaco.
    """
    mock_post.return_value = _mock_response(
        {"error": "model 'llama3' not found, try pulling it first"},
        status_code=404,
    )

    with pytest.raises(AIProviderError) as exc_info:
        _provider(model="llama3").complete("interpreta estos ratios")

    message = str(exc_info.value)
    assert "404" in message
    assert "model 'llama3' not found" in message
    assert "ollama pull llama3" in message


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_raises_on_http_error_without_parseable_body(
    mock_post: Mock,
) -> None:
    """Sin detalle en el cuerpo no se inventa un motivo, solo se omite."""
    response = Mock()
    response.status_code = 500
    response.json.side_effect = ValueError("no json")
    mock_post.return_value = response

    with pytest.raises(AIProviderError) as exc_info:
        _provider().complete("interpreta estos ratios")

    message = str(exc_info.value)
    assert "500" in message
    assert "Detalle del servicio" not in message


@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_raises_when_response_is_not_json(mock_post: Mock) -> None:
    response = Mock()
    response.status_code = 200
    response.json.side_effect = ValueError("no json")
    mock_post.return_value = response

    with pytest.raises(AIProviderError, match="no se pudo interpretar"):
        _provider().complete("interpreta estos ratios")


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"message": None},
        {"message": {}},
        {"message": {"content": ""}},
        {"message": {"content": "   "}},
    ],
)
@patch("investmentops.ai_providers.ollama_provider.requests.post")
def test_complete_raises_when_response_has_no_text(
    mock_post: Mock, payload: dict
) -> None:
    mock_post.return_value = _mock_response(payload)

    with pytest.raises(AIProviderError, match="sin texto interpretable"):
        _provider().complete("interpreta estos ratios")
