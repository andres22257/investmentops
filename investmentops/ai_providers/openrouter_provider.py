"""Integración con OpenRouter para NVIDIA Nemotron 3 Super (free).

OpenRouter expone una API OpenAI-compatible en `https://openrouter.ai/api/v1`,
por lo que esta implementación reutiliza el mismo patrón HTTP de `OpenAIAIProvider`.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Mapping

import requests

from investmentops.ai_providers.contracts import AIProviderError, AIProviderResponse
from investmentops.ai_providers.selection import resolve_provider_model
from investmentops.config import load_config

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "nvidia/nemotron-3-super-120b-a12b:free"


class OpenRouterAIProvider:
    """Proveedor de IA compatible con la API OpenAI-compatible de OpenRouter."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        *,
        config: dict[str, Any] | None = None,
        timeout: float = 600.0,  # 10 minutos
    ) -> None:
        if api_key is None:
            cfg = config if config is not None else load_config()
            ai_providers_cfg = cfg.get("ai_providers", {})
            openrouter_cfg = ai_providers_cfg.get("openrouter", {})
            api_key = api_key or openrouter_cfg.get("api_key")
            base_url = base_url or openrouter_cfg.get("base_url")
            model = model or resolve_provider_model("openrouter", cfg)

        if not api_key:
            raise AIProviderError(
                "Falta la API key de OpenRouter. Configúrala en "
                "config.local.toml, sección [ai_providers.openrouter]."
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
                    f"Los datos proporcionados no se pudieron serializar a JSON: {exc}"
                ) from exc
            message_content = f"{prompt}\n\nDatos:\n{serialized_data}"

        url = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self._model,
            "temperature": 0.0,
            "top_p": 1,
            "max_tokens": 8192,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Eres un analista financiero que responde ÚNICAMENTE con el "
                        "resultado final solicitado, en el formato exacto pedido. No "
                        "incluyas razonamiento paso a paso, deliberaciones internas "
                        "ni repitas las instrucciones. Empieza directamente con la "
                        "decisión o el resumen final."
                    ),
                },
                {"role": "user", "content": message_content},
            ],
        }

        try:
            response = requests.post(
                url, headers=headers, json=body, timeout=self._timeout
            )
        except requests.RequestException as exc:
            raise AIProviderError(
                f"No se pudo contactar al proveedor de IA OpenRouter: {exc}"
            ) from exc

        if response.status_code in (401, 403):
            raise AIProviderError(
                "OpenRouter rechazó la solicitud (API key inválida o sin permisos)."
            )
        if response.status_code == 429:
            raise AIProviderError(
                "OpenRouter respondió con un límite de tasa excedido (429)."
            )
        if response.status_code >= 400:
            raise AIProviderError(
                f"OpenRouter respondió con un error ({response.status_code})."
            )

        try:
            response_json = response.json()
        except ValueError as exc:
            raise AIProviderError(
                "OpenRouter devolvió una respuesta que no se pudo interpretar como JSON."
            ) from exc

        # OpenRouter puede responder con HTTP 200 pero con un cuerpo de error
        # cuando el proveedor aguas arriba falla (p. ej. un modelo gratuito
        # saturado). En ese caso no hay `choices`; reportamos el mensaje real
        # en lugar de un error genérico "sin contenido interpretable".
        if isinstance(response_json, dict):
            error_payload = response_json.get("error")
            if error_payload:
                message = error_payload.get("message") if isinstance(error_payload, dict) else str(error_payload)
                code = error_payload.get("code") if isinstance(error_payload, dict) else None
                suffix = f" (code={code!r})" if code is not None else ""
                raise AIProviderError(
                    f"OpenRouter respondió con un error: {message}{suffix}"
                )

        choices = response_json.get("choices")
        if not choices:
            raise AIProviderError(
                "OpenRouter devolvió una respuesta sin contenido interpretable."
            )

        choice = choices[0] if isinstance(choices[0], dict) else {}
        message = choice.get("message") or {}
        content = message.get("content", "") if isinstance(message, dict) else ""
        if isinstance(content, list):
            content_text = "\n".join(
                str(block.get("text", ""))
                for block in content
                if isinstance(block, dict) and block.get("text")
            )
        else:
            content_text = str(content or "")

        # Some reasoning models return the useful text in `reasoning` while
        # leaving `content` empty. Preserve that response instead of turning
        # a valid HTTP response into a generic provider error.
        if not content_text.strip() and isinstance(message, dict):
            reasoning = message.get("reasoning", "")
            if isinstance(reasoning, list):
                content_text = "\n".join(
                    str(block.get("text", ""))
                    for block in reasoning
                    if isinstance(block, dict) and block.get("text")
                )
            else:
                content_text = str(reasoning or "")

        if not content_text.strip() and isinstance(message, dict):
            reasoning_details = message.get("reasoning_details", [])
            if isinstance(reasoning_details, list):
                content_text = "\n".join(
                    str(block.get("text", ""))
                    for block in reasoning_details
                    if isinstance(block, dict) and block.get("text")
                )

        if not content_text.strip():
            content_text = str(choice.get("text") or "")

        content_text = content_text.strip()
        if not content_text:
            finish_reason = choice.get("finish_reason")
            raise AIProviderError(
                "OpenRouter devolvió una respuesta sin texto interpretable"
                f" (finish_reason={finish_reason!r})."
            )

        return AIProviderResponse(
            content=content_text,
            provider="openrouter",
            model=response_json.get("model", self._model),
            generated_at=datetime.now(timezone.utc),
        )