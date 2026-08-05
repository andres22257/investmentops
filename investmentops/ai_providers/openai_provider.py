# investmentops/ai_providers/openai_provider.py
"""Integración concreta con OpenAI — implementación de `AIProvider`.

Cubre la tarea "Implementar la integración concreta con OpenAI
(`OpenAIAIProvider`) en `investmentops/ai_providers/openai_provider.py`,
cumpliendo el contrato `AIProvider` ya definido, siguiendo el
procedimiento ya documentado en `investmentops/ai_providers/EXTENDING.md`"
(TASKS.md, Fase 10, "Proveedores de IA adicionales").

Sigue exactamente el mismo patrón ya usado por `AnthropicAIProvider`
(`investmentops/ai_providers/anthropic_provider.py`, Fase 1), adaptado al
formato de la API de OpenAI (`POST /v1/chat/completions`, con un arreglo
`messages` de `{role, content}` y la respuesta en
`choices[0].message.content`), en vez del formato de mensajes de
Anthropic.

Este módulo implementa el contrato `AIProvider`
(investmentops.ai_providers.contracts): recibe un prompt (texto) y datos
estructurados opcionales, invoca la API de OpenAI, y devuelve una
`AIProviderResponse` con el texto de respuesta y los metadatos de
procedencia (proveedor, modelo, fecha). No interpreta ni parsea el
contenido de la respuesta más allá de extraer el texto: esa
interpretación (ej. a `AnalysisResult`) es responsabilidad de quien
invoca esta interfaz (un agente de investmentops.analysis_engines).

Conforme a `EXTENDING.md`:
- No se modifica `investmentops/ai_providers/contracts.py` ni
  `investmentops/ai_providers/selection.py`.
- No se modifica `AnthropicAIProvider` ni ningún agente de análisis
  existente.
- Cualquier fallo (red, autenticación, límite de tasa, formato de
  respuesta inesperado) se traduce a `AIProviderError`, nunca se deja
  escapar una excepción específica de `requests` sin traducir.

Fuera de alcance de este módulo (tareas separadas y siguientes de esta
misma sección de `TASKS.md`):
- Registrar `"openai"` en `investmentops/ai_providers/factory.py`
  (`_PROVIDER_FACTORIES`): tarea separada y siguiente.
- Escribir las pruebas de este proveedor (mockeando `requests.post`,
  mismo patrón que `investmentops/tests/test_ai_providers_anthropic.py`):
  tarea separada y siguiente.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Mapping

import requests

from investmentops.ai_providers.contracts import AIProviderError, AIProviderResponse
from investmentops.ai_providers.selection import resolve_provider_model
from investmentops.config import load_config

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o"


class OpenAIAIProvider:
    """Proveedor de IA que cumple el contrato `AIProvider` usando OpenAI.

    Ver investmentops.ai_providers.contracts.AIProvider: cualquier objeto
    con un método `complete(prompt, data=None) -> AIProviderResponse`
    cumple el contrato de forma estructural (`Protocol`), sin necesidad de
    heredar de una clase base. Esta clase es una implementación concreta
    de ese contrato para OpenAI, mismo patrón ya usado por
    `AnthropicAIProvider` (Fase 1).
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
            API key de OpenAI. Si no se indica, se intenta leer desde
            `config.local.toml`, sección `[ai_providers.openai]` (ver
            CONFIGURATION.md).
        model:
            Identificador del modelo a usar (ej. ``"gpt-4o"``). Si no se
            indica, se intenta leer desde `[ai_providers.default]` en la
            configuración; si tampoco está ahí, se usa `DEFAULT_MODEL`.
            La selección de modelo por agente (`[agents]`) sigue siendo
            responsabilidad de `investmentops.ai_providers.selection`, no
            de esta clase.
        base_url:
            URL base de la API de OpenAI. Si no se indica, se intenta
            leer desde `[ai_providers.openai]`; si tampoco está ahí, se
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
            openai_cfg = ai_providers_cfg.get("openai", {})
            api_key = api_key or openai_cfg.get("api_key")
            base_url = base_url or openai_cfg.get("base_url")
            model = model or resolve_provider_model("openai", cfg)

        if not api_key:
            raise AIProviderError(
                "Falta la API key de OpenAI. Configúrala en "
                "config.local.toml, sección [ai_providers.openai] "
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
        """Invoca a OpenAI con un prompt y datos estructurados opcionales.

        Los datos estructurados (`data`), si se entregan, se serializan a
        JSON y se anexan al texto del prompt como parte del único mensaje
        de usuario enviado al modelo: la API de chat de OpenAI no tiene un
        campo separado para "datos estructurados", mismo criterio ya
        aplicado por `AnthropicAIProvider.complete`.

        Raises
        ------
        AIProviderError
            Si el prompt está vacío, los datos no se pueden serializar,
            OpenAI no responde (error de red), la API key es inválida, se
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

        url = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "content-type": "application/json",
        }
        body = {
            "model": self._model,
            "temperature": 0.0,
            "top_p": 1,
            "messages": [{"role": "user", "content": message_content}],
        }

        try:
            response = requests.post(
                url, headers=headers, json=body, timeout=self._timeout
            )
        except requests.RequestException as exc:
            raise AIProviderError(
                f"No se pudo contactar al proveedor de IA OpenAI: {exc}"
            ) from exc

        if response.status_code in (401, 403):
            raise AIProviderError(
                "OpenAI rechazó la solicitud (API key inválida o sin "
                "permisos)."
            )
        if response.status_code == 429:
            raise AIProviderError(
                "OpenAI respondió con un límite de tasa excedido (429)."
            )
        if response.status_code >= 400:
            raise AIProviderError(
                f"OpenAI respondió con un error ({response.status_code})."
            )

        try:
            response_json = response.json()
        except ValueError as exc:
            raise AIProviderError(
                "OpenAI devolvió una respuesta que no se pudo interpretar "
                "como JSON."
            ) from exc

        choices = response_json.get("choices")
        if not choices:
            raise AIProviderError(
                "OpenAI devolvió una respuesta sin contenido interpretable."
            )

        message = choices[0].get("message") if isinstance(choices[0], dict) else None
        content_text = (message or {}).get("content", "")
        content_text = (content_text or "").strip()
        if not content_text:
            raise AIProviderError(
                "OpenAI devolvió una respuesta sin texto interpretable."
            )

        return AIProviderResponse(
            content=content_text,
            provider="openai",
            model=response_json.get("model", self._model),
            generated_at=datetime.now(timezone.utc),
        )