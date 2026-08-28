"""Integración concreta con DeepSeek usando el mismo contrato de OpenAI.

DeepSeek expone una API OpenAI-compatible en
`https://api.deepseek.com/v1`, por lo que esta implementación reutiliza
el mismo patrón HTTP de `OpenAIAIProvider` (chat completions con
`messages`), evitando duplicar lógica además de mantener el contrato de
`investmentops.ai_providers` intacto.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Mapping

import requests

from investmentops.ai_providers.contracts import AIProviderError, AIProviderResponse
from investmentops.ai_providers.selection import resolve_provider_model
from investmentops.config import load_config

DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"


class DeepSeekAIProvider:
    """Proveedor de IA compatible con la API OpenAI-compatible de DeepSeek."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        *,
        config: dict[str, Any] | None = None,
        timeout: float = 600.0,  # 10 minutos para que DeepSeek pueda demorar todo lo que quiera
    ) -> None:
        if api_key is None:
            cfg = config if config is not None else load_config()
            ai_providers_cfg = cfg.get("ai_providers", {})
            deepseek_cfg = ai_providers_cfg.get("deepseek", {})
            api_key = api_key or deepseek_cfg.get("api_key")
            base_url = base_url or deepseek_cfg.get("base_url")
            model = model or resolve_provider_model("deepseek", cfg)

        if not api_key:
            raise AIProviderError(
                "Falta la API key de DeepSeek. Configúrala en "
                "config.local.toml, sección [ai_providers.deepseek]."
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
            "content-type": "application/json",
        }
        body = {
            "model": self._model,
            "temperature": 0.0,
            "top_p": 1,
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
                f"No se pudo contactar al proveedor de IA DeepSeek: {exc}"
            ) from exc

        if response.status_code in (401, 403):
            raise AIProviderError(
                "DeepSeek rechazó la solicitud (API key inválida o sin permisos)."
            )
        if response.status_code == 429:
            raise AIProviderError(
                "DeepSeek respondió con un límite de tasa excedido (429)."
            )
        if response.status_code >= 400:
            raise AIProviderError(
                f"DeepSeek respondió con un error ({response.status_code})."
            )

        try:
            response_json = response.json()
        except ValueError as exc:
            raise AIProviderError(
                "DeepSeek devolvió una respuesta que no se pudo interpretar como JSON."
            ) from exc

        choices = response_json.get("choices")
        if not choices:
            raise AIProviderError(
                "DeepSeek devolvió una respuesta sin contenido interpretable."
            )

        message = choices[0].get("message") if isinstance(choices[0], dict) else None
        content_text = (message or {}).get("content", "")
        content_text = (content_text or "").strip()
        if not content_text:
            raise AIProviderError(
                "DeepSeek devolvió una respuesta sin texto interpretable."
            )

        return AIProviderResponse(
            content=content_text,
            provider="deepseek",
            model=response_json.get("model", self._model),
            generated_at=datetime.now(timezone.utc),
        )
