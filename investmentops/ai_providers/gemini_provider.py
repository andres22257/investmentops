# investmentops/ai_providers/gemini_provider.py
"""Integración concreta con Gemini — implementación de `AIProvider`.

Cubre la tarea "Implementar la integración concreta con Gemini
(`GeminiAIProvider`) en `investmentops/ai_providers/gemini_provider.py`,
mismo criterio que OpenAI" (TASKS.md, Fase 10, "Proveedores de IA
adicionales").

Sigue exactamente el mismo patrón ya usado por `AnthropicAIProvider`
(`investmentops/ai_providers/anthropic_provider.py`, Fase 1) y por
`OpenAIAIProvider` (`investmentops/ai_providers/openai_provider.py`,
Fase 10), adaptado al formato de la API de Gemini
(`POST /v1beta/models/{model}:generateContent`, con un arreglo
`contents` de `{parts: [{text}]}`, y la respuesta en
`candidates[0].content.parts[].text`), en vez del formato de mensajes de
Anthropic/OpenAI. A diferencia de ambos, Gemini no autentica con un
header (`x-api-key`/`Authorization`): la API key se envía como parámetro
de consulta (`?key=...`) en la URL.

Este módulo implementa el contrato `AIProvider`
(investmentops.ai_providers.contracts): recibe un prompt (texto) y datos
estructurados opcionales, invoca la API de Gemini, y devuelve una
`AIProviderResponse` con el texto de respuesta y los metadatos de
procedencia (proveedor, modelo, fecha). No interpreta ni parsea el
contenido de la respuesta más allá de extraer el texto: esa
interpretación (ej. a `AnalysisResult`) es responsabilidad de quien
invoca esta interfaz (un agente de investmentops.analysis_engines).

Conforme a `EXTENDING.md`:
- No se modifica `investmentops/ai_providers/contracts.py` ni
  `investmentops/ai_providers/selection.py`.
- No se modifica `AnthropicAIProvider`, `OpenAIAIProvider` ni ningún
  agente de análisis existente.
- Cualquier fallo (red, autenticación, límite de tasa, formato de
  respuesta inesperado) se traduce a `AIProviderError`, nunca se deja
  escapar una excepción específica de `requests` sin traducir.

Fuera de alcance de este módulo (tareas separadas y siguientes de esta
misma sección de `TASKS.md`):
- Registrar `"gemini"` en `investmentops/ai_providers/factory.py`
  (`_PROVIDER_FACTORIES`): tarea separada y siguiente.
- Escribir las pruebas de este proveedor (mockeando `requests.post`,
  mismo patrón que `investmentops/tests/test_ai_providers_anthropic.py`/
  `test_ai_providers_openai.py`): tarea separada y siguiente.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Mapping

import requests

from investmentops.ai_providers.contracts import AIProviderError, AIProviderResponse
from investmentops.config import load_config

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_MODEL = "gemini-pro"


class GeminiAIProvider:
    """Proveedor de IA que cumple el contrato `AIProvider` usando Gemini.

    Ver investmentops.ai_providers.contracts.AIProvider: cualquier objeto
    con un método `complete(prompt, data=None) -> AIProviderResponse`
    cumple el contrato de forma estructural (`Protocol`), sin necesidad de
    heredar de una clase base. Esta clase es una implementación concreta
    de ese contrato para Gemini, mismo patrón ya usado por
    `AnthropicAIProvider`/`OpenAIAIProvider`.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        *,
        config: dict[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> None:
        """Crea el proveedor, resolviendo credenciales desde argumentos o config.

        Parameters
        ----------
        api_key:
            API key de Gemini. Si no se indica, se intenta leer desde
            `config.local.toml`, sección `[ai_providers.gemini]` (ver
            CONFIGURATION.md).
        model:
            Identificador del modelo a usar (ej. ``"gemini-pro"``). Si no
            se indica, se intenta leer desde `[ai_providers.default]` en
            la configuración; si tampoco está ahí, se usa
            `DEFAULT_MODEL`. La selección de modelo por agente
            (`[agents]`) sigue siendo responsabilidad de
            `investmentops.ai_providers.selection`, no de esta clase.
        base_url:
            URL base de la API de Gemini. Si no se indica, se intenta
            leer desde `[ai_providers.gemini]`; si tampoco está ahí, se
            usa `DEFAULT_BASE_URL`.
        config:
            Diccionario de configuración ya cargado (como el que devuelve
            `investmentops.config.load_config`). Útil para pruebas, para
            no depender de un `config.local.toml` real en disco. Si no se
            indica y falta algún dato, se llama a `load_config()`.
        timeout:
            Tiempo máximo (segundos) de espera por solicitud HTTP.
        """
        if api_key is None:
            cfg = config if config is not None else load_config()
            ai_providers_cfg = cfg.get("ai_providers", {})
            gemini_cfg = ai_providers_cfg.get("gemini", {})
            default_cfg = ai_providers_cfg.get("default", {})
            api_key = api_key or gemini_cfg.get("api_key")
            base_url = base_url or gemini_cfg.get("base_url")
            model = model or default_cfg.get("model")

        if not api_key:
            raise AIProviderError(
                "Falta la API key de Gemini. Configúrala en "
                "config.local.toml, sección [ai_providers.gemini] "
                "(ver CONFIGURATION.md)."
            )

        self._api_key = api_key
        self._base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._model = model or DEFAULT_MODEL
        self._timeout = timeout

    def complete(
        self,
        prompt: str,
        data: Mapping[str, Any] | None = None,
    ) -> AIProviderResponse:
        """Invoca a Gemini con un prompt y datos estructurados opcionales.

        Los datos estructurados (`data`), si se entregan, se serializan a
        JSON y se anexan al texto del prompt como parte del único bloque
        de texto enviado al modelo: la API de Gemini no tiene un campo
        separado para "datos estructurados", mismo criterio ya aplicado
        por `AnthropicAIProvider.complete`/`OpenAIAIProvider.complete`.

        Raises
        ------
        AIProviderError
            Si el prompt está vacío, los datos no se pueden serializar,
            Gemini no responde (error de red), la API key es inválida, se
            excede el límite de tasa, o la respuesta no se puede
            interpretar. Nunca devuelve una respuesta vacía o inventada
            como si fuera válida.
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

        url = f"{self._base_url}/models/{self._model}:generateContent"
        params = {"key": self._api_key}
        headers = {"content-type": "application/json"}
        body = {
            "contents": [{"parts": [{"text": message_content}]}],
        }

        try:
            response = requests.post(
                url,
                params=params,
                headers=headers,
                json=body,
                timeout=self._timeout,
            )
        except requests.RequestException as exc:
            raise AIProviderError(
                f"No se pudo contactar al proveedor de IA Gemini: {exc}"
            ) from exc

        if response.status_code in (401, 403):
            raise AIProviderError(
                "Gemini rechazó la solicitud (API key inválida o sin "
                "permisos)."
            )
        if response.status_code == 429:
            raise AIProviderError(
                "Gemini respondió con un límite de tasa excedido (429)."
            )
        if response.status_code >= 400:
            raise AIProviderError(
                f"Gemini respondió con un error ({response.status_code})."
            )

        try:
            response_json = response.json()
        except ValueError as exc:
            raise AIProviderError(
                "Gemini devolvió una respuesta que no se pudo interpretar "
                "como JSON."
            ) from exc

        candidates = response_json.get("candidates")
        if not candidates:
            raise AIProviderError(
                "Gemini devolvió una respuesta sin contenido interpretable."
            )

        content = candidates[0].get("content") if isinstance(candidates[0], dict) else None
        parts = (content or {}).get("parts") or []
        text_parts = [
            part.get("text", "")
            for part in parts
            if isinstance(part, dict)
        ]
        content_text = "".join(text_parts).strip()
        if not content_text:
            raise AIProviderError(
                "Gemini devolvió una respuesta sin texto interpretable."
            )

        return AIProviderResponse(
            content=content_text,
            provider="gemini",
            model=response_json.get("modelVersion", self._model),
            generated_at=datetime.now(timezone.utc),
        )