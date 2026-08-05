# investmentops/ai_providers/ollama_provider.py
"""Integración concreta con Ollama — implementación de `AIProvider`.

Cubre la tarea "Implementar la integración concreta con Ollama
(`OllamaAIProvider`) en `investmentops/ai_providers/ollama_provider.py`,
considerando que corre localmente y normalmente no requiere `api_key`"
(TASKS.md, Fase 10, "Proveedores de IA adicionales").

Sigue exactamente el mismo patrón ya usado por `AnthropicAIProvider`
(`investmentops/ai_providers/anthropic_provider.py`, Fase 1),
`OpenAIAIProvider` y `GeminiAIProvider` (Fase 10), adaptado al formato de
la API local de Ollama (`POST /api/chat`, con un arreglo `messages` de
`{role, content}` y la respuesta en `message.content`, sin streaming —
`"stream": false`), en vez del formato de mensajes de Anthropic/OpenAI o
del formato `contents`/`parts` de Gemini.

Este módulo implementa el contrato `AIProvider`
(investmentops.ai_providers.contracts): recibe un prompt (texto) y datos
estructurados opcionales, invoca la API local de Ollama, y devuelve una
`AIProviderResponse` con el texto de respuesta y los metadatos de
procedencia (proveedor, modelo, fecha). No interpreta ni parsea el
contenido de la respuesta más allá de extraer el texto: esa
interpretación (ej. a `AnalysisResult`) es responsabilidad de quien
invoca esta interfaz (un agente de investmentops.analysis_engines).

## Diferencia clave frente a Anthropic/OpenAI/Gemini: sin `api_key` obligatoria

Ollama corre como un servicio local (`http://localhost:11434` por
defecto, ya anticipado en `config.example.toml`, sección
`[ai_providers.ollama]`) y normalmente no requiere autenticación: no hay
ninguna API key que enviar en la solicitud. Por eso, a diferencia de
`AnthropicAIProvider.__init__`/`OpenAIAIProvider.__init__`/
`GeminiAIProvider.__init__` (que levantan `AIProviderError` si falta
`api_key`), `OllamaAIProvider.__init__` **no exige** `api_key`: se lee de
la configuración si está presente (por si un despliegue de Ollama
concreto la requiere, ej. detrás de un proxy con autenticación), pero su
ausencia no es un error de construcción. Si se indica, se envía como
header `Authorization: Bearer <api_key>` (convención más común para
proxies compatibles con la API de Ollama); si no se indica, la solicitud
se envía sin ningún header de autenticación.

Conforme a `EXTENDING.md`:
- No se modifica `investmentops/ai_providers/contracts.py` ni
  `investmentops/ai_providers/selection.py`.
- No se modifica `AnthropicAIProvider`, `OpenAIAIProvider`,
  `GeminiAIProvider` ni ningún agente de análisis existente.
- Cualquier fallo (red, formato de respuesta inesperado) se traduce a
  `AIProviderError`, nunca se deja escapar una excepción específica de
  `requests` sin traducir. Ollama no tiene el concepto de "límite de
  tasa" (429) ni de "autenticación rechazada" (401/403) de la misma forma
  que un proveedor alojado en la nube -corre localmente-, pero esta
  implementación igual traduce cualquier código de error HTTP ≥400 que
  pudiera devolver (ej. si el modelo solicitado no está descargado
  localmente) a `AIProviderError`, sin asumir que Ollama nunca falla.

Fuera de alcance de este módulo (tareas separadas y siguientes de esta
misma sección de `TASKS.md`):
- Registrar `"ollama"` en `investmentops/ai_providers/factory.py`
  (`_PROVIDER_FACTORIES`): tarea separada y siguiente.
- Escribir las pruebas de este proveedor (mockeando `requests.post`,
  mismo patrón que `investmentops/tests/test_ai_providers_anthropic.py`/
  `test_ai_providers_openai.py`/`test_ai_providers_gemini.py`): tarea
  separada y siguiente.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Mapping

import requests

from investmentops.ai_providers.contracts import AIProviderError, AIProviderResponse
from investmentops.ai_providers.selection import resolve_provider_model
from investmentops.config import load_config

DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_MODEL = "llama3"


def _extract_error_detail(response: Any) -> str | None:
    """Devuelve el mensaje de error que Ollama incluye en el cuerpo, si existe.

    Ollama responde a los errores con un JSON del estilo
    ``{"error": "model 'llama3' not found, try pulling it first"}``. Ese
    texto es la única fuente confiable del motivo real del fallo, así que
    se propaga tal cual al `AIProviderError`. Si el cuerpo no es JSON, no
    es un diccionario o no trae `error`, se devuelve `None` en vez de
    inventar un motivo (mismo criterio de "nunca inventar valores" del
    resto del proyecto, ver ARCHITECTURE.md).
    """
    try:
        payload = response.json()
    except ValueError:
        return None

    if not isinstance(payload, Mapping):
        return None

    detail = payload.get("error")
    if not isinstance(detail, str):
        return None

    detail = detail.strip()
    return detail or None


class OllamaAIProvider:
    """Proveedor de IA que cumple el contrato `AIProvider` usando Ollama.

    Ver investmentops.ai_providers.contracts.AIProvider: cualquier objeto
    con un método `complete(prompt, data=None) -> AIProviderResponse`
    cumple el contrato de forma estructural (`Protocol`), sin necesidad de
    heredar de una clase base. Esta clase es una implementación concreta
    de ese contrato para Ollama, mismo patrón ya usado por
    `AnthropicAIProvider`/`OpenAIAIProvider`/`GeminiAIProvider`, con la
    diferencia de que `api_key` es opcional (ver docstring del módulo).
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        *,
        config: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> None:
        """Crea el proveedor, resolviendo configuración desde argumentos o config.

        Parameters
        ----------
        api_key:
            Credencial opcional de Ollama (normalmente no se necesita, ya
            que corre localmente). Si no se indica, se intenta leer desde
            `config.local.toml`, sección `[ai_providers.ollama]`; si
            tampoco está ahí, se deja sin credencial (a diferencia de
            Anthropic/OpenAI/Gemini, esto **no** es un error).
        model:
            Identificador del modelo local a usar (ej. ``"llama3"``). Si
            no se indica, se intenta leer desde `[ai_providers.default]`
            en la configuración; si tampoco está ahí, se usa
            `DEFAULT_MODEL`. La selección de modelo por agente
            (`[agents]`) sigue siendo responsabilidad de
            `investmentops.ai_providers.selection`, no de esta clase.
        base_url:
            URL base del servicio local de Ollama. Si no se indica, se
            intenta leer desde `[ai_providers.ollama]`; si tampoco está
            ahí, se usa `DEFAULT_BASE_URL` (``"http://localhost:11434"``,
            mismo valor ya anticipado en `config.example.toml`).
        config:
            Diccionario de configuración ya cargado (como el que devuelve
            `investmentops.config.load_config`). Útil para pruebas, para
            no depender de un `config.local.toml` real en disco. Si no se
            indica y falta algún dato, se llama a `load_config()`.
        timeout:
            Tiempo máximo (segundos) de espera por solicitud HTTP. Si se
            indica ``None`` (valor por defecto), no hay límite de espera
            y la petición esperará indefinidamente. Si se desea limitar
            el tiempo, pasar un número en segundos.
        """
        if api_key is None or model is None or base_url is None:
            cfg = config if config is not None else load_config()
            ai_providers_cfg = cfg.get("ai_providers", {})
            ollama_cfg = ai_providers_cfg.get("ollama", {})
            api_key = api_key or ollama_cfg.get("api_key")
            base_url = base_url or ollama_cfg.get("base_url")
            model = model or resolve_provider_model("ollama", cfg)

        # A diferencia de Anthropic/OpenAI/Gemini, no se levanta
        # AIProviderError si falta api_key: Ollama corre localmente y
        # normalmente no requiere autenticación (ver docstring del
        # módulo).
        self._api_key = api_key
        self._base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._model = model or DEFAULT_MODEL
        self._timeout = timeout

    def complete(
        self,
        prompt: str,
        data: Mapping[str, Any] | None = None,
    ) -> AIProviderResponse:
        """Invoca a Ollama con un prompt y datos estructurados opcionales.

        Los datos estructurados (`data`), si se entregan, se serializan a
        JSON y se anexan al texto del prompt como parte del único mensaje
        de usuario enviado al modelo: la API de chat de Ollama no tiene un
        campo separado para "datos estructurados", mismo criterio ya
        aplicado por `AnthropicAIProvider.complete`/
        `OpenAIAIProvider.complete`/`GeminiAIProvider.complete`.

        Raises
        ------
        AIProviderError
            Si el prompt está vacío, los datos no se pueden serializar,
            Ollama no responde (error de red -ej. el servicio local no
            está corriendo-), o la respuesta no se puede interpretar.
            Nunca devuelve una respuesta vacía o inventada como si fuera
            válida.
        """
        if not prompt or not prompt.strip():
            raise AIProviderError("El prompt no puede estar vacío.")

        message_content = prompt
        if data:
            try:
                serialized_data = json.dumps(
                    data, ensure_ascii=False, indent=2, default=str
                )
            except TypeError as exc:
                raise AIProviderError(
                    f"Los datos proporcionados no se pudieron serializar a "
                    f"JSON: {exc}"
                ) from exc
            message_content = f"{prompt}\n\nDatos:\n{serialized_data}"

        url = f"{self._base_url}/api/chat"
        headers: dict[str, str] = {"content-type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        body = {
            "model": self._model,
            "temperature": 0.0,
            "top_p": 1,
            "messages": [{"role": "user", "content": message_content}],
            "stream": False,
        }

        try:
            response = requests.post(
                url, headers=headers, json=body, timeout=self._timeout
            )
        except requests.RequestException as exc:
            raise AIProviderError(
                f"No se pudo contactar al proveedor de IA Ollama en "
                f"'{self._base_url}': {exc}. Confirma que el servicio local "
                "está corriendo (ej. 'ollama serve') y que "
                "[ai_providers.ollama].base_url en config.local.toml apunta "
                "a la dirección correcta (ver CONFIGURATION.md)."
            ) from exc

        if response.status_code in (401, 403):
            raise AIProviderError(
                "Ollama rechazó la solicitud (credencial inválida o sin "
                "permisos)."
            )
        if response.status_code == 429:
            raise AIProviderError(
                "Ollama respondió con un límite de tasa excedido (429)."
            )
        if response.status_code >= 400:
            # Ollama devuelve el motivo real en el campo `error` del cuerpo
            # (ej. "model 'llama3' not found, try pulling it first").
            # Propagarlo convierte un error opaco en uno accionable, sin
            # inventar información: si el cuerpo no es JSON o no trae
            # `error`, se omite el detalle.
            detail = _extract_error_detail(response)
            detail_suffix = f" Detalle del servicio: {detail}." if detail else ""
            raise AIProviderError(
                f"Ollama respondió con un error ({response.status_code})."
                f"{detail_suffix} Confirma que el modelo solicitado "
                f"('{self._model}') está descargado localmente "
                f"(ej. 'ollama pull {self._model}')."
            )

        try:
            response_json = response.json()
        except ValueError as exc:
            raise AIProviderError(
                "Ollama devolvió una respuesta que no se pudo interpretar "
                "como JSON."
            ) from exc

        message = response_json.get("message")
        content_text = (message or {}).get("content", "")
        content_text = (content_text or "").strip()
        if not content_text:
            raise AIProviderError(
                "Ollama devolvió una respuesta sin texto interpretable."
            )

        return AIProviderResponse(
            content=content_text,
            provider="ollama",
            model=response_json.get("model", self._model),
            generated_at=datetime.now(timezone.utc),
        )